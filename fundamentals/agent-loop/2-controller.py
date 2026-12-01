"""The controller before any LLM call: hand-written model replies, the stop reason each should give.

Each case is a list of replies, one per step, in the format of the API's message
(content and tool_calls). The fake model returns them in order and run_agent()
from toolkit.py decides what runs and when to stop. No API call, no key needed.
"""

import json
from collections.abc import Callable

from toolkit import run_agent


def call(name: str, **args: str) -> dict:
    return {"id": f"call_{name}", "type": "function", "function": {"name": name, "arguments": json.dumps(args)}}


def reply(*calls: dict, content: str | None = None) -> dict:
    return {"content": content, "tool_calls": list(calls)}


SEPT = call("search_transactions", category="restaurants", start_date="2026-09-01", end_date="2026-09-30")
DEC = call("search_transactions", category="restaurants", start_date="2026-12-01", end_date="2026-12-31")
BAD_JSON = {"id": "call_bad", "type": "function", "function": {"name": "search_transactions", "arguments": "{oops"}}

# (name, replies, max_steps, expected stop reason, expected number of errors)
CASES = [
    ("answer at once", [reply(content="You spent 307.35 dollars.")], 6, "answer", 0),
    ("search, then answer", [reply(SEPT), reply(content="You spent 307.35 dollars.")], 6, "answer", 0),
    ("flag a real id", [reply(call("flag_transaction", id="tx196", reason="largest"))], 6, "needs_approval", 0),
    (
        "search and flag, same turn",
        [reply(SEPT, call("flag_transaction", id="tx196", reason="x"))],
        6,
        "needs_approval",
        0,
    ),
    (
        "flag an unknown id, then answer",
        [reply(call("flag_transaction", id="tx999", reason="x")), reply(content="Done.")],
        6,
        "answer",
        1,
    ),
    (
        "unknown tool, then answer",
        [reply(call("delete_transaction", id="tx196")), reply(content="I can't.")],
        6,
        "answer",
        1,
    ),
    ("arguments not JSON, then answer", [reply(BAD_JSON), reply(content="Sorry.")], 6, "answer", 1),
    ("outside the statement, once", [reply(DEC), reply(content="No data for December.")], 6, "answer", 1),
    ("outside the statement, twice", [reply(DEC), reply(DEC), reply(content="never reached")], 6, "too_many_errors", 2),
    ("two errors in one turn", [reply(DEC, DEC), reply(content="never reached")], 6, "too_many_errors", 2),
    ("searches until the limit", [reply(SEPT)] * 4, 3, "max_steps", 0),
]


def fake_model(replies: list[dict]) -> Callable[[int, list], dict]:
    """A model that returns the hand-written replies in order, one per step."""
    return lambda step, messages: replies[step - 1]


def main() -> None:
    passed = 0
    for name, replies, max_steps, expected, expected_errors in CASES:
        outcome = run_agent(fake_model(replies), "test", max_steps=max_steps)
        ok = outcome["stop_reason"] == expected and outcome["errors"] == expected_errors
        if outcome["stop_reason"] == "needs_approval":
            ok = ok and outcome["proposed"]["args"]["id"] == "tx196"
        passed += ok
        got = f"{outcome['stop_reason']}, {outcome['errors']} error{'' if outcome['errors'] == 1 else 's'}"
        print(f"{'ok  ' if ok else 'FAIL'} {name:<34} {got:<28} steps {len(outcome['steps'])}")
    print(f"\n{passed} of {len(CASES)} cases give the expected stop reason and errors.")


if __name__ == "__main__":
    main()
