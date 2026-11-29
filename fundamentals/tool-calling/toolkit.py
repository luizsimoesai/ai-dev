"""Shared pieces: the models, the tool, its validation, the tool calling loop and the saved results.

The statement is fictional: statement.csv, 199 transactions from 2026-08-01 to
2026-10-31 (the same file as fundamentals/cost-and-latency/statement-3m.csv).
Amounts are negative for money out.

The tool uses the native tool calling format of the Chat Completions API:
the request carries `tools`, the model replies with `tool_calls`, and the code
validates the arguments, runs the function and sends the result back as a
message with role "tool" and the matching `tool_call_id`.
"""

import csv
import json
import os
import time
from datetime import date
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

HERE = Path(__file__).parent
MODELS = ["anthropic/claude-haiku-5.5", "openai/gpt-6-luna"]
REASONING = False  # set explicitly, never the provider default
MAX_STEPS = 3      # LLM calls per question, at most

TRANSACTIONS = list(csv.DictReader(open(HERE / "statement.csv")))
FIRST_DAY = min(t["date"] for t in TRANSACTIONS)
LAST_DAY = max(t["date"] for t in TRANSACTIONS)
CATEGORIES = sorted({t["category"] for t in TRANSACTIONS})

SYSTEM = ("You answer questions about the user's bank statement. Amounts are in US dollars. "
          "Use the tools for every number; never add up amounts yourself. Answer in one or two sentences.")

TOOLS = [{
    "type": "function",
    "function": {
        "name": "sum_transactions",
        "description": ("Add up the bank statement transactions of one category between two dates, inclusive. "
                        "Returns the total (negative means money spent) and the number of transactions."),
        "parameters": {
            "type": "object",
            "properties": {
                "category": {"type": "string", "enum": CATEGORIES},
                "start_date": {"type": "string", "description": "First day, YYYY-MM-DD."},
                "end_date": {"type": "string", "description": "Last day, YYYY-MM-DD."},
            },
            "required": ["category", "start_date", "end_date"],
            "additionalProperties": False,
        },
    },
}]


def sum_transactions(category: str, start_date: str, end_date: str) -> dict:
    """The tool itself: read-only, it changes nothing."""
    rows = [t for t in TRANSACTIONS if t["category"] == category and start_date <= t["date"] <= end_date]
    return {"total": round(sum(float(t["amount"]) for t in rows), 2), "count": len(rows)}


def validate(arguments: str) -> tuple[dict | None, str | None]:
    """Check what the model asked for before running anything. Returns (args, None) or (None, error)."""
    try:
        args = json.loads(arguments)                       # arguments arrive as a string
    except json.JSONDecodeError:
        return None, "arguments are not valid JSON"
    if not isinstance(args, dict) or set(args) != {"category", "start_date", "end_date"}:
        return None, "expected exactly: category, start_date, end_date"
    if args["category"] not in CATEGORIES:
        return None, f"unknown category {args['category']!r}; use one of: {', '.join(CATEGORIES)}"
    for key in ("start_date", "end_date"):
        try:
            date.fromisoformat(args[key])
        except (TypeError, ValueError):
            return None, f"{key} must be a date in YYYY-MM-DD format"
    if args["start_date"] > args["end_date"]:
        return None, "start_date is after end_date"
    if args["end_date"] < FIRST_DAY or args["start_date"] > LAST_DAY:   # a business rule the schema can't hold
        return None, (f"no data from {args['start_date']} to {args['end_date']}: "
                      f"the statement covers {FIRST_DAY} to {LAST_DAY}")
    return args, None


def run_tool_call(tool_call: dict) -> tuple[str, str | None]:
    """Validate, then run. Returns the content of the tool message and the error, if any."""
    if tool_call["function"]["name"] != "sum_transactions":
        error = f"unknown tool {tool_call['function']['name']!r}"
    else:
        args, error = validate(tool_call["function"]["arguments"])
    if error:
        return json.dumps({"error": error}), error   # the error goes back to the model, it doesn't crash the app
    return json.dumps(sum_transactions(**args)), None


def client() -> OpenAI:
    load_dotenv(HERE / ".env")  # a key already in the environment wins
    return OpenAI(base_url="https://openrouter.ai/api/v1", api_key=os.environ["OPENROUTER_API_KEY"])


class Results:
    """Saves every call to results/<name>.json and replays saved calls, so a stopped run resumes."""

    def __init__(self, name: str):
        self.path = HERE / "results" / f"{name}.json"
        self.path.parent.mkdir(exist_ok=True)
        self.data = (json.loads(self.path.read_text()) if self.path.exists()
                     else {"date": date.today().isoformat(), "reasoning": REASONING, "calls": []})
        self.api = None

    def ask(self, model: str, step: str, messages: list) -> dict:
        """The saved call for (model, step), or a new call to the model, saved right away."""
        saved = next((c for c in self.data["calls"] if (c["model"], c["step"]) == (model, step)), None)
        if saved:
            return saved
        self.api = self.api or client()
        start = time.perf_counter()
        resp = self.api.chat.completions.create(
            model=model, max_tokens=500, messages=messages,
            tools=TOOLS,                                     # sent again in every call of the loop
            extra_body={"reasoning": {"enabled": REASONING}, "provider": {"require_parameters": True}})
        seconds = time.perf_counter() - start
        msg, choice = resp.choices[0].message, resp.choices[0]
        call = {"id": resp.id, "model": model, "provider": resp.model_extra.get("provider"), "step": step,
                "finish_reason": choice.finish_reason, "content": msg.content,
                "tool_calls": [{"id": tc.id, "type": "function",
                                "function": {"name": tc.function.name, "arguments": tc.function.arguments}}
                               for tc in (msg.tool_calls or [])],
                "input_tokens": resp.usage.prompt_tokens, "output_tokens": resp.usage.completion_tokens,
                "cost": resp.usage.model_extra["cost"], "seconds": round(seconds, 2),
                "date": date.today().isoformat()}
        self.data["calls"].append(call)
        self.path.write_text(json.dumps(self.data, indent=2))  # save after every call
        return call

    def summary(self, model: str, prefix: str) -> str:
        calls = [c for c in self.data["calls"] if c["model"] == model and c["step"].startswith(prefix)]
        return (f"{len(calls)} LLM call{'' if len(calls) == 1 else 's'}, US$ {sum(c['cost'] for c in calls):.5f}, "
                f"{sum(c['seconds'] for c in calls):.1f} s")


def ask_with_tools(results: Results, model: str, label: str, question: str) -> list[dict]:
    """The tool calling loop: call, run what the model asked for, send it back, until it answers.

    Returns one record per LLM call: the call, and for each tool call the tool message and the error."""
    messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": question}]
    trace = []
    for step in range(1, MAX_STEPS + 1):
        call = results.ask(model, f"{label}-{step}", messages)
        record = {"call": call, "tools": []}
        trace.append(record)
        if not call["tool_calls"]:
            return trace                                    # a plain answer: the loop ends
        messages.append({"role": "assistant", "content": call["content"], "tool_calls": call["tool_calls"]})
        for tool_call in call["tool_calls"]:                # one tool message per tool call, same id
            content, error = run_tool_call(tool_call)
            tool_message = {"role": "tool", "tool_call_id": tool_call["id"], "content": content}
            messages.append(tool_message)
            record["tools"].append({"tool_call": tool_call, "message": tool_message, "error": error})
    return trace                                            # stopped at MAX_STEPS without an answer


def answer_of(trace: list[dict]) -> str | None:
    last = trace[-1]["call"]
    return None if last["tool_calls"] else (last["content"] or "").strip()
