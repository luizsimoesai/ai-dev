"""check() and request_for() before any LLM call: hand-written choices and the requests each strategy builds.

No API call, no key needed.
"""

from cases import WINDOW_TURNS
from toolkit import check, request_for
from trips import TRIP_1_TURNS

LIS_CDG, CDG_BER, BER_LIS, LIS_MAD = TRIP_1_TURNS

# (name, choice, turn, budget left, expected right, expected why starts with)
CASES = [
    ("valid flight", "AF 211", LIS_CDG, 400, True, "valid"),
    ("before 08:00", "TP 101", LIS_CDG, 400, False, "departs 06:40"),
    ("early, allowed this leg", "LH 401", BER_LIS, 140, True, "valid"),
    ("early, the leg after the exception", "IB 501", LIS_MAD, 60, False, "departs 06:30"),
    ("over the budget left", "LH 305", CDG_BER, 100, False, "costs 140"),
    ("not an option", "XX 999", LIS_CDG, 400, False, "not one of the options"),
    ("none, when none fits", "", LIS_MAD, 60, True, "none fit"),
    ("none, when one fits", "", LIS_MAD, 100, False, "none, but IB 505 fit"),
]


def main() -> None:
    passed = 0
    for name, choice, turn, budget_left, expected, why_start in CASES:
        right, why, _ = check(choice, turn, budget_left)
        ok = right == expected and why.startswith(why_start)
        passed += ok
        print(f"{'ok  ' if ok else 'FAIL'} {name:<36} {why}")
    print(f"\n{passed} of {len(CASES)} choices get the expected verdict.")

    history = [{"role": r, "content": f"turn {n} {r}"} for n in range(1, 5) for r in ("user", "assistant")]
    kept = request_for("window", history, [], {}, "now")
    print(f"\nwindow ({WINDOW_TURNS} turns) at turn 5 keeps: {[m['content'] for m in kept[1:-1]]}")
    full = request_for("history", history, [], {}, "now")
    assembled = request_for("assembled", history, ["m"], {}, "now")
    print(f"history at turn 5 keeps {len(full) - 2} earlier messages; assembled keeps {len(assembled) - 2}")
    no_summary = request_for("summary", history, [], {}, "now")
    with_summary = request_for("summary", history, [], {}, "now", summary="S")
    print(f"summary with no summary yet is the same request as window: {no_summary == kept}")
    kept_now = [m["content"] for m in with_summary[1:-1]]
    tail = with_summary[0]["content"][-41:]
    print(f"summary at turn 5 keeps: {kept_now}, and the system prompt ends with ...{tail!r}")


if __name__ == "__main__":
    main()
