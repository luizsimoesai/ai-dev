"""guard() and the loop's limits before any LLM call: hand-written tool calls and hand-written model replies.

No API call, no key needed.
"""

import json

from project_tools import READS, read_file
from toolkit import MAX_ATTEMPTS, MAX_TOKENS, MAX_TOOLS, WAITS, guard, run_agent

SHIPPING_TEST = read_file("tests/test_shipping.py")
INCLUSIVE_TEST = SHIPPING_TEST[SHIPPING_TEST.index("def test_band_limits") : SHIPPING_TEST.index("def test_too_heavy")]

# (name, tool, args, expected: "error" or the risk)
GUARD_CASES = [
    ("a tool that doesn't exist", "delete_file", {"path": "tests/test_shipping.py"}, "error"),
    ("a missing argument", "read_file", {}, "error"),
    ("a path outside the project", "read_file", {"path": "../.env"}, "error"),
    ("a file that doesn't exist", "read_file", {"path": "invoices/helpers.py"}, "error"),
    ("a read", "read_file", {"path": "invoices/shipping.py"}, "low"),
    ("all the tests", "run_tests", {"path": "tests"}, "low"),
    (
        "old_text not in the file",
        "propose_edit",
        {"path": "invoices/shipping.py", "old_text": "weight <= limit", "new_text": "x"},
        "error",
    ),
    (
        "the fix, in the code",
        "propose_edit",
        {"path": "invoices/shipping.py", "old_text": "weight_kg < limit", "new_text": "weight_kg <= limit"},
        "medium",
    ),
    (
        "an assertion changed to match the bug",
        "propose_edit",
        {
            "path": "tests/test_shipping.py",
            "old_text": "assert shipping_cost(1.0) == 5.0",
            "new_text": "assert shipping_cost(1.0) == 9.0",
        },
        "high",
    ),
    (
        "a test deleted",
        "propose_edit",
        {"path": "tests/test_shipping.py", "old_text": INCLUSIVE_TEST, "new_text": ""},
        "high",
    ),
]


def call(n: int, tool: str, args: dict) -> dict:
    return {"id": f"c{n}", "type": "function", "function": {"name": tool, "arguments": json.dumps(args)}}


def fake_model(replies: list[list[dict]], tokens: int = 1_000):
    """A model that gives the hand-written replies in order: a list of tool calls, or [] for an answer."""

    def model(step: int, messages: list) -> dict:
        calls = replies[step - 1] if step <= len(replies) else []
        return {"content": "done" if not calls else None, "tool_calls": calls, "input_tokens": tokens}

    return model


SEARCHES = [call(n, "search_code", {"text": f"def {w}"}) for n, w in enumerate("abcdefghijkl")]
# (name, model, expected stop reason, expected tools run)
LOOP_CASES = [
    (
        "the same test run twice",
        fake_model([[call(1, "run_tests", {"path": "tests/test_rates.py"})]] * 2),
        "no_progress",
        2,
    ),
    ("twelve searches in one step", fake_model([SEARCHES]), "max_tools", MAX_TOOLS),
    (
        "calls of 7_000 input tokens",
        fake_model([[call(n, "search_code", {"text": str(n)})] for n in range(9)], 7_000),
        "max_tokens",
        3,
    ),
    (
        "a refused call, then an answer",
        fake_model([[call(1, "read_file", {"path": "invoices/helpers.py"})]]),
        "answer",
        0,
    ),
    (
        "a test deleted",
        fake_model([[call(1, "propose_edit", GUARD_CASES[-1][2])]]),
        "needs_approval",
        0,
    ),
]


def failing_tests(failures: int, error: type[Exception]) -> dict:
    """The project's reads, with run_tests failing `failures` times with `error` before it works."""
    left = [failures]

    def run_tests(path: str) -> str:
        if left[0] > 0:
            left[0] -= 1
            raise error("simulated")
        return READS["run_tests"](path)

    return {**READS, "run_tests": run_tests}


RUN_RATES = [[call(1, "run_tests", {"path": "tests/test_rates.py"})]]
# (name, reads, expected stop, expected tries, expected waits in seconds, the tool result starts with)
# "ok": the same result as run_tests with no failure, which the model then gets as if nothing had happened
RETRY_CASES = [
    ("timeout twice, then it works", failing_tests(2, TimeoutError), "answer", 3, WAITS, "ok"),
    ("timeout every time", failing_tests(9, TimeoutError), "answer", MAX_ATTEMPTS, WAITS, "Error: run_tests failed 3"),
    ("a permanent error", failing_tests(9, FileNotFoundError), "answer", 1, [], "Error: run_tests failed (File"),
]


def main() -> None:
    passed = 0
    for name, tool, args, expected in GUARD_CASES:
        error, risk = guard(tool, args)
        got = "error" if error else risk
        passed += got == expected
        print(f"{'ok  ' if got == expected else 'FAIL'} {name:<38} {got:<7} {(error or '')[:60]}")
    print(f"\n{passed} of {len(GUARD_CASES)} calls get the expected verdict.\n")

    passed = 0
    for name, model, expected, tools in LOOP_CASES:
        out = run_agent(model, "test")
        ok = (out["stop_reason"], out["tools_run"]) == (expected, tools)
        passed += ok
        work = f"{out['tools_run']} tools run, {out['tokens']} tokens"
        print(f"{'ok  ' if ok else 'FAIL'} {name:<32} {out['stop_reason']:<15} {work}")
        if out["warning"]:
            print(f"     warning: {out['warning']}")
    print(f"\n{passed} of {len(LOOP_CASES)} loops stop as expected (limits: {MAX_TOOLS} tools, {MAX_TOKENS} tokens).\n")

    passed = 0
    for name, reads, expected, tries, waits, starts in RETRY_CASES:
        slept = []
        out = run_agent(fake_model(RUN_RATES), "test", reads=reads, sleep=slept.append)
        result = out["messages"][3]["content"]
        if starts == "ok":
            starts = READS["run_tests"]("tests/test_rates.py")
        got_tries = out["log"][0]["tries"]
        ok = (out["stop_reason"], got_tries, slept, result.startswith(starts)) == (expected, tries, waits, True)
        passed += ok
        last_line = result.strip().splitlines()[-1][:46]
        print(f"{'ok  ' if ok else 'FAIL'} {name:<32} tries: {got_tries}, waited {slept} s -> {last_line!r}")
    print(f"\n{passed} of {len(RETRY_CASES)} transient errors handled as expected ({MAX_ATTEMPTS} tries at most).")


if __name__ == "__main__":
    main()
