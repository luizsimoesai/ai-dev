"""
3. The loop on six tickets and two models
=========================================

The lesson's loop (the same prompts, schemas, code check and stopping rule,
from toolkit.py) on every ticket in tickets.py, on both models; each model
reviews its own replies. For every round, the code's verdict and the
evaluator's verdict on all six criteria are kept, which gives:
- how many rounds each ticket took, and the ones that stopped at the limit;
- the first reply against the last: the code check, and the decision against
  EXPECTED, the answer key written before any run;
- agreement by criterion: how often the evaluator passed what the code failed
  on each of the code's four criteria, and the other way around, and how many
  replies had an error of fact (wrong_facts: a date or an amount that isn't in
  the order record), as opposed to a format or an omission;
- for the tickets stopped at the limit, the calls spent after the round in
  which the reply was already right but for the line of the next step.

    uv run --with-requirements requirements.txt 3-loop.py   # needs OPENROUTER_API_KEY

Saves results/loop.json after every call; running it again replays the saved calls.
"""

import json

from tickets import EXPECTED, POLICY, TICKETS
from toolkit import (
    CODE_CRITERIA,
    CRITERIA,
    MAX_ROUNDS,
    MODELS,
    REASONING,
    REPLY,
    REVIEW_PROMPT,
    VERDICT,
    WRITE_PROMPT,
    Results,
    case_for,
    code_check,
    request_for,
    wrong_facts,
)


def run(results: Results, model: str, name: str) -> list[dict]:
    """The lesson's loop on one ticket: one entry per round, with both verdicts and the calls."""
    record, case = TICKETS[name]["record"], case_for(TICKETS[name], POLICY)
    messages, rounds = [{"role": "user", "content": case}], []
    for n in range(1, MAX_ROUNDS + 1):
        write = results.ask(f"{name}-r{n}-write", request_for(model, WRITE_PROMPT, messages, "reply", REPLY))
        draft = json.loads(write["reply"])
        problems = code_check(draft["reply"], record)
        shown = f"{case}\n\nDecision: {draft['decision']}\nReply:\n{draft['reply']}"
        review_request = request_for(
            model, REVIEW_PROMPT, [{"role": "user", "content": shown}], "review", {c: VERDICT for c in CRITERIA}
        )
        review_call = results.ask(f"{name}-r{n}-review", review_request)
        review = json.loads(review_call["reply"])
        rounds.append({"draft": draft, "code": set(problems), "review": review, "calls": [write, review_call]})
        problems |= {c: review[c]["feedback"] for c in ("tone", "policy") if not review[c]["pass"]}
        if not problems:
            break
        revise = f"Revise the reply. Fix these problems: {json.dumps(problems)}"
        messages = [*messages, {"role": "assistant", "content": json.dumps(draft)}, {"role": "user", "content": revise}]
    return rounds


def passed(r: dict) -> bool:
    return not r["code"] and all(r["review"][c]["pass"] for c in ("tone", "policy"))


def right_but_the_line(r: dict, name: str) -> bool:
    """Right for a reader: the expected decision, tone and policy passed, and the code failing at most the next
    step, with "Next step:" written at the end of the last paragraph instead of on a line of its own."""
    return (
        r["draft"]["decision"] == EXPECTED[name]
        and r["code"] <= {"next_step"}
        and "Next step:" in r["draft"]["reply"]
        and all(r["review"][c]["pass"] for c in ("tone", "policy"))
    )


def main() -> None:
    results = Results("loop")
    print(f"Reasoning {'on' if REASONING else 'off'} ({results.data['date']}), {len(TICKETS)} tickets")
    table = []
    for model in MODELS:
        print(f"\n{model}")
        rows = {name: run(results, model, name) for name in TICKETS}
        agreement = {c: [0, 0, 0] for c in CODE_CRITERIA}  # code failed, evaluator passed those, evaluator failed alone
        facts = after_right = after_right_cost = stopped_calls = 0
        for name, rounds in rows.items():
            first, last = rounds[0], rounds[-1]
            outcome = f"passed in round {len(rounds)}" if passed(last) else f"STOPPED after {len(rounds)} rounds"
            print(f"  {name}: {outcome}; expected {EXPECTED[name]}")
            for n, r in enumerate(rounds, 1):
                failed = [c for c in CRITERIA if not r["review"][c]["pass"]]
                print(
                    f"    round {n}: {r['draft']['decision']}; code failed {sorted(r['code']) or 'nothing'}; "
                    f"evaluator failed {failed or 'nothing'}"
                )
                facts += bool(wrong_facts(r["draft"]["reply"], TICKETS[name]["record"]))
                for c in CODE_CRITERIA:
                    code_failed, eval_passed = c in r["code"], r["review"][c]["pass"]
                    agreement[c][0] += code_failed
                    agreement[c][1] += code_failed and eval_passed
                    agreement[c][2] += not code_failed and not eval_passed
            if not passed(last):  # stopped at the limit: the calls after the first round that was already right
                stopped_calls += sum(len(r["calls"]) for r in rounds)
                k = next((i for i, r in enumerate(rounds) if right_but_the_line(r, name)), len(rounds))
                later = [c for r in rounds[k + 1 :] for c in r["calls"]]
                after_right += len(later)
                after_right_cost += sum(c["cost"] for c in later)
                if k < len(rounds):
                    print(f"    already right, but for the line of the next step, in round {k + 1}")
            if len(rounds) > 1:
                print(f"    first reply: {first['draft']['reply']!r}")
            print(f"    last reply:  {last['draft']['reply']!r}")
        calls = [c for rounds in rows.values() for r in rounds for c in r["calls"]]
        table.append(
            {
                "model": model.split("/")[1],
                "passed": sum(passed(r[-1]) for r in rows.values()),
                "rounds": sum(len(r) for r in rows.values()),
                "code_first": sum(not r[0]["code"] for r in rows.values()),
                "code_last": sum(not r[-1]["code"] for r in rows.values()),
                "decision_first": sum(r[0]["draft"]["decision"] == EXPECTED[n] for n, r in rows.items()),
                "decision_last": sum(r[-1]["draft"]["decision"] == EXPECTED[n] for n, r in rows.items()),
                "agreement": agreement,
                "facts": facts,
                "after_right": f"{after_right} of {stopped_calls}",
                "after_right_cost": after_right_cost,
                "calls": len(calls),
                "tokens": sum(c["input_tokens"] for c in calls),
                "cost": sum(c["cost"] for c in calls),
            }
        )
    n = len(TICKETS)
    print(f"\nOut of {n} tickets")
    print(f"{'model':<17} {'passed':>6} {'rounds':>6} {'code ok 1st/last':>16} {'decision 1st/last':>17}")
    for t in table:
        print(
            f"{t['model']:<17} {t['passed']:>6} {t['rounds']:>6} {t['code_first']:>7} / {t['code_last']:<6} "
            f"{t['decision_first']:>8} / {t['decision_last']:<6}"
        )
    print("\nThe code's four criteria, in every round: code failed / evaluator passed those / evaluator failed alone")
    print(f"{'model':<17} " + " ".join(f"{c:>12}" for c in CODE_CRITERIA) + f" {'wrong facts':>12}")
    for t in table:
        cells = " ".join(f"{' / '.join(map(str, t['agreement'][c])):>12}" for c in CODE_CRITERIA)
        print(f"{t['model']:<17} {cells} {t['facts']:>12}")
    print("\nTickets stopped at the limit: calls after the reply was already right, but for the line of the next step")
    for t in table:
        print(f"{t['model']:<17} {t['after_right']:>9} calls  US$ {t['after_right_cost']:.5f}")
    print(f"\n{'model':<17} {'calls':>5} {'input tokens':>12}  cost")
    for t in table:
        print(f"{t['model']:<17} {t['calls']:>5} {t['tokens']:>12}  US$ {t['cost']:.5f}")


if __name__ == "__main__":
    main()
