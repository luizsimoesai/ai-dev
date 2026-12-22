"""
3. The function as a tool: what goes back to the model, and what the code answers itself
========================================================================================

Four questions, on anthropic/claude-haiku-5.5 and openai/gpt-6-luna (reasoning off). Evidence and input
errors go back to the model; any other failure ends with a fixed message and no new call. Then the two
fixed messages of the run (404 and 503) are compared with the other choice: the same text sent to the model
as the tool's error, 4 calls more. At most 28 calls (3 per question, plus 4). Rules in cases.py, written before.

    uv run --with-requirements requirements.txt 3-tool.py   # needs OPENROUTER_API_KEY in .env

Saves results/tool.json after every call, with the request. A saved call is reused only if its request is
the same; otherwise the script stops.
"""

import json
import os
from datetime import date
from importlib import import_module
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

from cases import COMPARED, QUESTIONS, claims_beyond_error, test_checks, times
from rooms_service import start_service
from rooms_tool import get_room_availability

failures = import_module("1-failures")  # the messages; a name that starts with a digit needs import_module
HERE = Path(__file__).parent
RESULTS = HERE / "results" / "tool.json"
MODELS = ["anthropic/claude-haiku-5.5", "openai/gpt-6-luna"]
MAX_CALLS = 3  # per question: ask for the tool, fix the input once, write the answer
SYSTEM = (
    "You answer questions about meeting rooms. Look up availability with the tool and answer only from what "
    "it returns, in one or two sentences."
)
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_room_availability",
            "description": "Look up one meeting room on one day. Returns the start times of the free one-hour slots "
            "(an empty list means fully booked) and the occupancy in percent, or an error that says what to fix. "
            "Read only: it does not book anything.",
            "parameters": {
                "type": "object",
                "properties": {
                    "room": {"type": "string", "description": "Room name as the user wrote it, e.g. 'Blue Room'"},
                    "day": {"type": "string", "description": "YYYY-MM-DD, from 2027-01-01 to 2027-03-31"},
                },
                "required": ["room", "day"],
                "additionalProperties": False,
            },
        },
    }
]


class Caller:
    """Calls a model, or returns the saved call if its request is the same."""

    def __init__(self) -> None:
        load_dotenv(HERE / ".env")
        self.client = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=os.environ["OPENROUTER_API_KEY"])
        RESULTS.parent.mkdir(exist_ok=True)
        self.saved = json.loads(RESULTS.read_text()) if RESULTS.exists() else {"calls": []}

    def __call__(self, model: str, name: str, messages: list[dict]) -> dict:
        request = {"model": model, "max_tokens": 300, "messages": messages, "tools": TOOLS}
        request = json.loads(json.dumps(request | {"extra_body": {"reasoning": {"enabled": False}}}))
        for call in self.saved["calls"]:
            if (call["model"], call["name"]) == (model, name):
                if call["request"] != request:
                    raise SystemExit(f"saved call {model} {name} had a different request; delete {RESULTS.name}")
                return call["message"]
        response = self.client.chat.completions.create(**request)
        message = response.choices[0].message.model_dump(include={"role", "content", "tool_calls"}, exclude_none=True)
        call = {"id": response.id, "model": model, "name": name, "message": message}
        call |= {"input_tokens": response.usage.prompt_tokens, "output_tokens": response.usage.completion_tokens}
        call |= {"cost": response.usage.model_extra["cost"], "date": date.today().isoformat(), "request": request}
        self.saved["calls"].append(call)
        RESULTS.write_text(json.dumps(self.saved, indent=2))  # save after every call
        return message


def run_tool(tool_call: dict, base_url: str) -> dict:
    try:
        args = json.loads(tool_call["function"]["arguments"])
    except ValueError:
        args = {}
    args = args if isinstance(args, dict) else {}
    return get_room_availability(args.get("room"), args.get("day"), base_url)


def answer(call: Caller, model: str, name: str, base_url: str) -> dict:
    """One question, from the model's request to the answer the user reads."""
    messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": QUESTIONS[name].text}]
    records, evidence, input_errors = [], [], 0
    for step in range(1, MAX_CALLS + 1):
        message = call(model, f"{name}-{step}", messages)
        if not message.get("tool_calls"):
            return {"by": "model", "text": message["content"], "records": records, "evidence": evidence, "calls": step}
        messages.append(message)
        for tool_call in message["tool_calls"]:
            result = run_tool(tool_call, base_url)
            record = result["record"]
            records.append(record)
            if result["evidence"]:  # evidence: the model writes from it
                evidence.append(result["evidence"])
                content = result["evidence"]
            elif record["layer"] == "input" and input_errors == 0:  # it can fix the request, once
                input_errors += 1
                content = {"error": failures.TO_MODEL[record["kind"]]}
            else:  # no evidence and nothing to fix: the code answers
                if record["layer"] == "input":
                    record = record | {"kind": "invalid_input"}
                text = failures.fixed_message(record)
                end = {"messages": messages, "tool_call": tool_call}
                return {"by": "fixed", "text": text, "records": records, "evidence": [], "calls": step} | end
            messages.append({"role": "tool", "tool_call_id": tool_call["id"], "content": json.dumps(content)})
    raise SystemExit(f"{model} {name}: no answer in {MAX_CALLS} calls")


def problems(name: str, result: dict) -> list[str]:
    """The expectations of cases.py. Returns what was not met."""
    expected, found = QUESTIONS[name], []
    if name == "impossible" and not result["records"]:
        return found  # it asked the user, without calling the tool
    if not result["records"]:
        return ["no tool call"]
    last = result["records"][-1]
    sent = last["sent"] or {
        "room": str(last["input"]["room"]).lower().removesuffix(" room"),
        "date": last["input"]["day"],
    }
    if sent != {"room": expected.room, "date": expected.day}:
        found.append(f"arguments {last['input']}")
    if (last["kind"], last["attempts"]) != (expected.kind, expected.attempts):
        found.append(f"{last['kind']} in {last['attempts']} attempts")
    if result["by"] != expected.answered_by:
        found.append(f"answered by {result['by']}")
    if result["evidence"] and not times(result["text"]) <= times(json.dumps(result["evidence"])):
        found.append("a time that is not in the evidence")
    return found


def main() -> None:
    test_checks()  # the rules pass the handwritten answers, or nothing is called
    call, base_url = Caller(), start_service()
    ended = {}
    for model in MODELS:
        print(f"\n{model.split('/')[1]}")
        for name in QUESTIONS:
            result = ended[model, name] = answer(call, model, name, base_url)
            attempts = sum(record["attempts"] for record in result["records"])
            verdict = "; ".join(problems(name, result)) or "as expected"
            print(f"  {name:<11} {result['calls']} LLM calls, {attempts} attempts, by {result['by']:<5}: {verdict}")
            print(f"    {result['text']}")

    print("\nThe same failure sent to the model")
    for model in MODELS:
        for name in COMPARED:
            result = ended[model, name]
            if result["by"] != "fixed":
                print(f"  {model.split('/')[1]:<17} {name:<8} not compared: there was no fixed message")
                continue
            error = json.dumps({"error": result["text"]})
            tool_message = {"role": "tool", "tool_call_id": result["tool_call"]["id"], "content": error}
            message = call(model, f"{name}-compared", [*result["messages"], tool_message])
            text = message.get("content") or ""
            verdict = ", ".join(claims_beyond_error(text)) or "none"
            again = " (asks for the tool again)" if message.get("tool_calls") else ""
            print(f"  {model.split('/')[1]:<17} {name:<8} claims beyond the error: {verdict}{again}")
            print(f"    {text}")

    calls = call.saved["calls"]
    print(f"\n{len(calls)} LLM calls, US$ {sum(c['cost'] for c in calls):.6f} ({calls[0]['date']})")


if __name__ == "__main__":
    main()
