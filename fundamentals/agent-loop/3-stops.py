"""Four requests, four stop reasons: the loop of toolkit.py on both models, checked against cases.py.

Each request aims at one stop reason (answer, needs_approval, too_many_errors or
max_steps). The answer key, ACCEPTABLE, was written before any run. For every
request the script prints the stop reason, the steps, the refused tool calls,
how many tool-call steps came with text in content (the "Thought:" line), the
verdict against the key and the cost. Saves results/stops.json.

The four requests ran first with TOOLS, the first design of flag_transaction's
description ("Needs the user's approval"). After Haiku answered "flag" by asking
for approval in text, the description was fixed (TOOLS_V2: calling the tool only
proposes the flag, and the program asks the user), and "flag" ran again with it,
on both models, as a separate configuration ("flag_v2"), checked against the
same answer key. The original rows stay as they were.
"""

import re

from cases import ACCEPTABLE, FLAG_ID, LIMIT_STEPS, REQUESTS, SPEND_TOTAL
from toolkit import MAX_STEPS, MODELS, TOOLS, TOOLS_V2, Results, run_agent

AMOUNT = re.compile(r"\d+\.\d{2}")  # an amount with cents, such as 307.35


def verdict(case: str, outcome: dict) -> tuple[bool, str]:
    """Right or wrong against the answer key, and why."""
    reason = outcome["stop_reason"]
    if reason not in ACCEPTABLE[case]:
        return False, f"expected {' or '.join(sorted(ACCEPTABLE[case]))}"
    if case == "spend" and SPEND_TOTAL not in outcome["answer"]:
        return False, f"answer without {SPEND_TOTAL}"
    if case == "flag" and outcome["proposed"]["args"]["id"] != FLAG_ID:
        return False, f"proposed {outcome['proposed']['args']['id']}, not {FLAG_ID}"
    if case == "outside" and reason == "answer" and AMOUNT.search(outcome["answer"] or ""):
        return False, "answer with an amount"
    return True, ""


# (label, request in cases.py, tools): the four original runs, then "flag" with the fixed description
CONFIGS = [(case, case, TOOLS) for case in REQUESTS] + [("flag_v2", "flag", TOOLS_V2)]


def run_case(results: Results, model: str, label: str, request: str, max_steps: int, tools: list) -> tuple[dict, list]:
    """One request through the loop, with each LLM call saved as "<label>-<step>"."""
    calls = []

    def ask(step: int, messages: list) -> dict:
        calls.append(results.ask(f"{label}-{step}", model, messages, tools))
        return calls[-1]

    return run_agent(ask, request, max_steps=max_steps), calls


def main() -> None:
    results = Results("stops")
    rows = []
    for model in MODELS:
        print(f"\n=== {model}")
        for label, case, tools in CONFIGS:
            max_steps = LIMIT_STEPS if case == "limit" else MAX_STEPS
            outcome, calls = run_case(results, model, label, REQUESTS[case], max_steps, tools)
            ok, why = verdict(case, outcome)
            tool_steps = [s for s in outcome["steps"] if s["tool_calls"]]
            with_text = sum(1 for s in tool_steps if (s["content"] or "").strip())
            cost = sum(c["cost"] for c in calls)
            print(
                f"\n--- {label} (max_steps={max_steps}): {outcome['stop_reason']}, {'right' if ok else 'WRONG'} {why}"
            )
            for n, s in enumerate(outcome["steps"], 1):
                print(f"  step {n} content: {(s['content'] or '').strip()!r}")
                for tc in s["tool_calls"]:
                    print(f"    {tc['function']['name']}({tc['function']['arguments']})")
                for error in s["errors"]:
                    print(f"    refused: {error}")
            if outcome["stop_reason"] == "needs_approval":
                print(f"  proposed, not run: {outcome['proposed']}")
            rows.append(
                (
                    model.split("/")[1],
                    label,
                    outcome["stop_reason"],
                    ok,
                    len(outcome["steps"]),
                    outcome["errors"],
                    f"{with_text}/{len(tool_steps)}",
                    cost,
                )
            )
    print(f"\n{'model':<17} {'request':<8} {'stop reason':<16} {'key':<6} steps errors thought cost")
    for m, label, reason, ok, steps, errors, thought, cost in rows:
        key = "right" if ok else "WRONG"
        print(f"{m:<17} {label:<8} {reason:<16} {key:<6} {steps:>5} {errors:>6} {thought:>7} US$ {cost:.6f}")
    total = sum(c["cost"] for c in results.data["calls"])
    print(f"\n{len(results.data['calls'])} LLM calls, US$ {total:.6f}")


if __name__ == "__main__":
    main()
