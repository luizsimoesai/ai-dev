"""Shared pieces for 2-controller.py and 3-stops.py: the lesson's loop as a function, with what it lacked.

1-loop.py holds the lesson in a straight line. Here the same prompt and loop
become run_agent(), the tools come in two versions (TOOLS, the first design of
flag_transaction's description, and TOOLS_V2, the one in 1-loop.py), and two
things are added: control() checks every tool
call before anything runs (a wrong call goes back to the model as an error),
and a limit of errors (MAX_ERRORS) stops the loop with "too_many_errors".
run_agent() takes the model as a function, so 2-controller.py can feed it
hand-written replies with no API call. Results is infrastructure only: it saves
each call with its request and replays it only if the request is the same.
"""

import json
import os
import time
from collections.abc import Callable
from datetime import date
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

from statement import CATEGORIES, FIRST_DAY, LAST_DAY, TRANSACTIONS

HERE = Path(__file__).parent
MODELS = ["anthropic/claude-haiku-5.5", "openai/gpt-6-luna"]
REASONING = False  # set explicitly, never the provider default
MAX_STEPS = 6  # LLM calls per request, at most
MAX_ERRORS = 2  # refused tool calls per request, at most

SYSTEM = (
    "You answer questions about the user's bank statement (US dollars, negative is money out). "
    "Use the tools for every number. Before each tool call, write one line starting with 'Thought:' saying why."
)


def tool(name: str, description: str, properties: dict) -> dict:
    parameters = {"type": "object", "properties": properties, "required": list(properties)}
    return {"type": "function", "function": {"name": name, "description": description, "parameters": parameters}}


DAY = {"type": "string", "description": "YYYY-MM-DD"}
SEARCH_TOOL = tool(
    "search_transactions",
    "Total, count and largest charge of one category between two dates, inclusive.",
    {"category": {"type": "string", "enum": CATEGORIES}, "start_date": DAY, "end_date": DAY},
)
FLAG_PROPERTIES = {"id": {"type": "string"}, "reason": {"type": "string"}}
# v1, the first design: Haiku read "Needs the user's approval" as its own job and asked for approval in text.
# The original runs of 3-stops.py were made with it, so it stays as it was.
TOOLS = [
    SEARCH_TOOL,
    tool("flag_transaction", "Flag one transaction for review, by its id. Needs the user's approval.", FLAG_PROPERTIES),
]
# v2, the description of 1-loop.py since 2026-12-01: calling the tool proposes the flag, and the program asks.
TOOLS_V2 = [
    SEARCH_TOOL,
    tool(
        "flag_transaction",
        "Propose flagging one transaction for review, by its id. Calling it only proposes the flag: "
        "the program then asks the user to approve it.",
        FLAG_PROPERTIES,
    ),
]
IDS = {t["id"] for t in TRANSACTIONS}


def search_transactions(category: str, start_date: str, end_date: str) -> dict:
    """The read tool, the same as in 1-loop.py."""
    rows = [t for t in TRANSACTIONS if t["category"] == category and start_date <= t["date"] <= end_date]
    largest = min(rows, key=lambda t: float(t["amount"]), default=None)
    return {"total": round(sum(float(t["amount"]) for t in rows), 2), "count": len(rows), "largest": largest}


def check_search(args: dict) -> str | None:
    """The error for a search the code won't run, or None."""
    if set(args) != {"category", "start_date", "end_date"}:
        return "expected exactly: category, start_date, end_date"
    if args["category"] not in CATEGORIES:
        return f"unknown category {args['category']!r}; use one of: {', '.join(CATEGORIES)}"
    for key in ("start_date", "end_date"):
        try:
            date.fromisoformat(args[key])
        except (TypeError, ValueError):
            return f"{key} must be a date in YYYY-MM-DD format"
    if args["end_date"] < FIRST_DAY or args["start_date"] > LAST_DAY:
        return (
            f"no data from {args['start_date']} to {args['end_date']}: the statement covers {FIRST_DAY} to {LAST_DAY}"
        )
    return None


def control(call: dict) -> tuple[str | None, str | None, dict | None]:
    """The controller's decision on one tool call: (tool message content, error, proposed write).

    A valid search runs. A valid flag is only proposed: it never runs here. Anything else is an error."""
    name = call["function"]["name"]
    try:
        args = json.loads(call["function"]["arguments"])
    except json.JSONDecodeError:
        args = None
    if not isinstance(args, dict):
        error = "arguments are not a JSON object"
    elif name == "search_transactions":
        error = check_search(args)  # the fields, the category, the dates and the statement's range
        if error is None:
            return json.dumps(search_transactions(**args)), None, None  # a valid read runs
    elif name == "flag_transaction":
        error = None if args.get("id") in IDS else f"unknown transaction id {args.get('id')!r}"
        if error is None:
            return None, None, {"tool": name, "args": args}  # a valid write is only proposed
    else:
        error = f"unknown tool {name!r}"
    return json.dumps({"error": error}), error, None  # anything else goes back to the model as an error


def run_agent(
    model: Callable[[int, list], dict], request: str, max_steps: int = MAX_STEPS, max_errors: int = MAX_ERRORS
) -> dict:
    """The loop of 1-loop.py, with control() and the limit of errors. model(step, messages) returns
    {"content": ..., "tool_calls": [...]}. Returns the stop reason and what happened at each step."""
    messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": request}]
    steps, errors = [], 0
    for step in range(1, max_steps + 1):
        reply = model(step, messages)
        record = {"content": reply["content"], "tool_calls": reply["tool_calls"], "errors": []}
        steps.append(record)
        if not reply["tool_calls"]:
            return {"stop_reason": "answer", "answer": reply["content"], "steps": steps, "errors": errors}
        messages.append({"role": "assistant", "content": reply["content"], "tool_calls": reply["tool_calls"]})
        proposed = None
        for call in reply["tool_calls"]:
            content, error, proposal = control(call)
            if proposal:
                proposed = proposal
                continue
            if error:
                errors += 1
                record["errors"].append(error)
            messages.append({"role": "tool", "tool_call_id": call["id"], "content": content})
        if proposed:
            return {"stop_reason": "needs_approval", "proposed": proposed, "steps": steps, "errors": errors}
        if errors >= max_errors:
            return {"stop_reason": "too_many_errors", "steps": steps, "errors": errors}
    return {"stop_reason": "max_steps", "steps": steps, "errors": errors}


def client() -> OpenAI:
    load_dotenv(HERE / ".env")  # a key already in the environment wins
    return OpenAI(base_url="https://openrouter.ai/api/v1", api_key=os.environ["OPENROUTER_API_KEY"])


class Results:
    """Saves every call to results/<name>.json and replays saved calls, so a stopped run resumes.

    Each saved call keeps a copy of its request. A saved call is replayed only if the request is the same,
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

    def ask(self, step: str, model: str, messages: list, tools: list = TOOLS) -> dict:
        """The saved call for (model, step) if its request is the same, or a new call, saved right away."""
        request = {
            "model": model,
            "max_tokens": 800,
            "messages": messages,
            "tools": tools,  # tools in every call
            "extra_body": {"reasoning": {"enabled": REASONING}, "provider": {"require_parameters": True}},
        }
        request = json.loads(json.dumps(request))  # a copy
        saved = next((c for c in self.data["calls"] if (c["model"], c["step"]) == (model, step)), None)
        if saved is not None:
            if saved.get("request") != request:
                raise SystemExit(
                    f"saved call {model} {step} was made with a different request; "
                    f"delete {self.path.name} to call the model again"
                )
            return saved
        start = time.perf_counter()
        resp = client().chat.completions.create(**request)
        msg = resp.choices[0].message
        call = {
            "id": resp.id,
            "model": model,
            "provider": resp.model_extra.get("provider"),
            "step": step,
            "finish_reason": resp.choices[0].finish_reason,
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
            "seconds": round(time.perf_counter() - start, 2),
            "date": date.today().isoformat(),
            "request": request,
        }
        self.data["calls"].append(call)
        self.path.write_text(json.dumps(self.data, indent=2))  # save after every call
        return call
