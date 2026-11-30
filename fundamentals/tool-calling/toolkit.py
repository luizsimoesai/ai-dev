"""Shared pieces: the statement data, the saved results, and the lesson as functions for scripts 3 and 4.

The statement is fictional: statement.csv, 199 transactions from 2026-08-01 to
2026-10-31 (the same file as fundamentals/cost-and-latency/statement-3m.csv).
Amounts are negative for money out.

1-anatomy.py holds the lesson in a straight line, and 2-two-models.py runs it
as a loop on two models. Here the same pieces become functions that
3-parallel.py and 4-validation.py reuse, with the full validation of the
arguments added (validate). Results is infrastructure only: it saves each call
and replays it, and it stops if a saved call was made with a different request.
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
MAX_STEPS = 3  # LLM calls per question, at most

TRANSACTIONS = list(csv.DictReader(open(HERE / "statement.csv")))
FIRST_DAY = min(t["date"] for t in TRANSACTIONS)
LAST_DAY = max(t["date"] for t in TRANSACTIONS)
CATEGORIES = sorted({t["category"] for t in TRANSACTIONS})

SYSTEM = (
    "You answer questions about the user's bank statement. Amounts are in US dollars. "
    "Use the tools for every number; never add up amounts yourself. Answer in one or two sentences."
)

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "sum_transactions",
            "description": (
                "Add up the bank statement transactions of one category between two dates, inclusive. "
                "Returns the total (negative means money spent) and the number of transactions."
            ),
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
    }
]


def sum_transactions(category: str, start_date: str, end_date: str) -> dict:
    """The tool itself: read-only, it changes nothing."""
    rows = [t for t in TRANSACTIONS if t["category"] == category and start_date <= t["date"] <= end_date]
    return {"total": round(sum(float(t["amount"]) for t in rows), 2), "count": len(rows)}


def validate(arguments: str) -> tuple[dict | None, str | None]:
    """Check what the model asked for before running anything. Returns (args, None) or (None, error)."""
    try:
        args = json.loads(arguments)  # arguments arrive as a string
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
    if args["end_date"] < FIRST_DAY or args["start_date"] > LAST_DAY:  # a business rule the schema can't hold
        return None, (
            f"no data from {args['start_date']} to {args['end_date']}: the statement covers {FIRST_DAY} to {LAST_DAY}"
        )
    return args, None


def run_tool_call(tool_call: dict) -> tuple[str, str | None]:
    """Validate, then run. Returns the content of the tool message and the error, if any."""
    if tool_call["function"]["name"] != "sum_transactions":
        error = f"unknown tool {tool_call['function']['name']!r}"
    else:
        args, error = validate(tool_call["function"]["arguments"])
    if error:
        return json.dumps({"error": error}), error  # the error goes back to the model, it doesn't crash the app
    return json.dumps(sum_transactions(**args)), None


def client() -> OpenAI:
    load_dotenv(HERE / ".env")  # a key already in the environment wins
    return OpenAI(base_url="https://openrouter.ai/api/v1", api_key=os.environ["OPENROUTER_API_KEY"])


class Results:
    """Infrastructure: saves every call to results/<name>.json and replays saved calls, so a stopped run resumes.

    Each saved call keeps its request. A saved call is replayed only if the request is the same,
    so a change to the prompt, the tools or a parameter can't reuse an old answer by mistake.
    """

    def __init__(self, name: str):
        self.path = HERE / "results" / f"{name}.json"
        self.path.parent.mkdir(exist_ok=True)
        self.data = (
            json.loads(self.path.read_text())
            if self.path.exists()
            else {"date": date.today().isoformat(), "reasoning": REASONING, "calls": []}
        )
        self.start = 0.0

    def saved_call(self, step: str, request: dict) -> dict | None:
        """The saved call for (model, step), checked against the request; None if there is none yet."""
        saved = next((c for c in self.data["calls"] if (c["model"], c["step"]) == (request["model"], step)), None)
        if saved and saved.get("request") != json.loads(json.dumps(request)):
            raise SystemExit(
                f"saved call {request['model']} {step} was made with a different request; "
                f"delete {self.path.name} to call the model again"
            )
        self.start = time.perf_counter()  # when there is no saved call, the time until save_call
        return saved

    def save_call(self, step: str, request: dict, resp) -> dict:
        """Turns the API response into a plain dict (with tokens, cost and seconds) and saves it right away."""
        msg, choice = resp.choices[0].message, resp.choices[0]
        call = {
            "id": resp.id,
            "model": request["model"],
            "provider": resp.model_extra.get("provider"),
            "step": step,
            "finish_reason": choice.finish_reason,
            "content": msg.content,
            "tool_calls": [
                {
                    "id": tc.id,
                    "type": "function",
                    "function": {"name": tc.function.name, "arguments": tc.function.arguments},
                }
                for tc in (msg.tool_calls or [])
            ],
            "input_tokens": resp.usage.prompt_tokens,
            "output_tokens": resp.usage.completion_tokens,
            "cost": resp.usage.model_extra["cost"],
            "seconds": round(time.perf_counter() - self.start, 2),
            "date": date.today().isoformat(),
            "request": json.loads(json.dumps(request)),
        }
        self.data["calls"].append(call)
        self.path.write_text(json.dumps(self.data, indent=2))  # save after every call
        return call

    def summary(self, model: str, prefix: str) -> str:
        calls = [c for c in self.data["calls"] if c["model"] == model and c["step"].startswith(prefix)]
        return (
            f"{len(calls)} LLM call{'' if len(calls) == 1 else 's'}, US$ {sum(c['cost'] for c in calls):.5f}, "
            f"{sum(c['seconds'] for c in calls):.1f} s"
        )


def ask(results: Results, model: str, step: str, messages: list) -> dict:
    """One call with the tools: the saved one, or a new call to the model, saved right away."""
    request = {
        "model": model,
        "max_tokens": 500,
        "messages": messages,
        "tools": TOOLS,  # tools in every call
        "extra_body": {"reasoning": {"enabled": REASONING}, "provider": {"require_parameters": True}},
    }
    call = results.saved_call(step, request)
    if call is None:
        call = results.save_call(step, request, client().chat.completions.create(**request))
    return call


def ask_with_tools(results: Results, model: str, label: str, question: str) -> list[dict]:
    """The tool calling loop: call, run what the model asked for, send it back, until it answers.

    Returns one record per LLM call: the call, and for each tool call the tool message and the error."""
    messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": question}]
    trace = []
    for step in range(1, MAX_STEPS + 1):
        call = ask(results, model, f"{label}-{step}", messages)
        record = {"call": call, "tools": []}
        trace.append(record)
        if not call["tool_calls"]:
            return trace  # a plain answer: the loop ends
        messages.append({"role": "assistant", "content": call["content"], "tool_calls": call["tool_calls"]})
        for tool_call in call["tool_calls"]:  # one tool message per tool call, same id
            content, error = run_tool_call(tool_call)
            tool_message = {"role": "tool", "tool_call_id": tool_call["id"], "content": content}
            messages.append(tool_message)
            record["tools"].append({"tool_call": tool_call, "message": tool_message, "error": error})
    return trace  # stopped at MAX_STEPS without an answer


def answer_of(trace: list[dict]) -> str | None:
    last = trace[-1]["call"]
    return None if last["tool_calls"] else (last["content"] or "").strip()
