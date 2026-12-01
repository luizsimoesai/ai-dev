"""Three ways to fill a request, on trip 1 and both models, checked against cases.py.

The strategies change only what goes into each request: the whole conversation
("history"), the last WINDOW_TURNS turns ("window") or a request the code
assembles from the memory, the state and the current turn ("assembled"). In all
three, the code checks every choice and keeps the real budget. The first message
is sorted once per model and shared by the three; the script also checks that
sorting against SENTENCE_KIND. Saves results/strategies.json.
"""

from cases import BUDGET_USD, SENTENCE_KIND
from toolkit import MODELS, STRATEGIES, Results, run_trip


def sorting_report(first: dict) -> tuple[int, list[str]]:
    """How many sentences of the first message the model sorted as the key does, and the misses."""
    misses = []
    for fragment, kind in SENTENCE_KIND.items():
        found = [s["kind"] for s in first["sentences"] if fragment in s["text"].lower()]
        if found != [kind]:
            misses.append(f"{fragment!r}: expected {kind}, got {found or 'not found'}")
    return len(SENTENCE_KIND) - len(misses), misses


def main() -> None:
    results = Results("strategies")
    rows = []
    for model in MODELS:
        name = model.split("/")[1]
        print(f"\n=== {model}")
        for strategy in STRATEGIES:
            trip = run_trip(results, model, strategy)
            if strategy == STRATEGIES[0]:
                right, misses = sorting_report(trip["first"])
                budget = trip["first"]["budget_usd"]
                print(f"first message: {right} of {len(SENTENCE_KIND)} sentences sorted as the key, budget {budget}")
                print(f"  budget {'right' if budget == BUDGET_USD else 'WRONG'}; misses: {misses or 'none'}")
            print(f"\n--- {strategy}")
            for t in trip["turns"]:
                verdict = "right" if t["right"] else "WRONG"
                print(f"  {t['leg']}: {t['choice'] or 'none':<7} {verdict:<6} {t['why']:<34} {t['tokens']:>5} tokens")
            last = trip["last"]
            verdict = "right" if last["right"] else "WRONG"
            print(f"  budget left: answered {last['answer']}, real {last['real']}, {verdict}, {last['tokens']} tokens")
            n_right = sum(t["right"] for t in trip["turns"])
            tokens = sum(t["tokens"] for t in trip["turns"]) + last["tokens"]
            rows.append((name, strategy, n_right, len(trip["turns"]), last["answer"], last["real"], tokens))
    print(f"\n{'model':<17} {'strategy':<10} choices  {'budget reported (real)':<23} input tokens")
    for name, strategy, n_right, n, answer, real, tokens in rows:
        budget = f"{answer:g} ({real:g})"
        print(f"{name:<17} {strategy:<10} {n_right}/{n}      {budget:<23} {tokens:>6}")
    calls = results.data["calls"]
    print(f"\n{len(calls)} LLM calls, US$ {sum(c['cost'] for c in calls):.6f}")


if __name__ == "__main__":
    main()
