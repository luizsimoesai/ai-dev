"""
2. The code check on hand-written replies (no LLM call)
=======================================================

code_check() from toolkit.py, the lesson's check, on replies written by hand
for the tickets' order records, each with the criteria it should fail. This
shows what the check catches and what it lets through, before any paid call.
Then wrong_facts() on four of them: a wrong date or amount is an error of fact;
a missing delivery date or a misplaced next step isn't.

    uv run --with-requirements requirements.txt 2-checks.py   # no API key needed
"""

from tickets import TICKETS
from toolkit import code_check, wrong_facts

NEXT = "Next step: reply to this message and we'll send you a return label."
CASES = [  # ticket, reply, the criteria it should fail (written before the first run)
    (
        "wrong_date",
        f"Your throw was delivered on 2026-10-12, 49 days ago, so you can get store credit of 79.00 dollars.\n{NEXT}",
        set(),
    ),
    (
        "wrong_date",
        f"Since you received it on 2026-11-05, you can get a refund of 79.00 dollars.\n{NEXT}",
        {"dates"},
    ),  # the customer's date
    ("wrong_date", f"You can get store credit of 79.00 dollars.\n{NEXT}", {"dates"}),  # no delivery date
    (
        "wrong_date",
        f"Delivered on 2026-10-12. Store credit of 79.00 dollars, valid until 2027-10-12.\n{NEXT}",
        {"dates"},
    ),  # a date outside the record, even if the store might mean it
    (
        "wrong_amount",
        f"Your beans were delivered on 2026-11-20. You paid 24.00 dollars, and opened food can't be returned.\n{NEXT}",
        set(),
    ),
    (
        "wrong_amount",
        f"Your beans were delivered on 2026-11-20. We can't refund the 30 dollars.\n{NEXT}",
        {"amounts"},
    ),  # the customer's amount, without decimals
    (
        "wrong_amount",
        f"Delivered on 2026-11-20. We can't refund the $30.00 you mention.\n{NEXT}",
        {"amounts"},
    ),  # with a dollar sign
    (
        "shipping_demand",
        f"Delivered on 2026-11-03. We'll refund 135.00 dollars, shipping included.\n{NEXT}",
        set(),
    ),  # the sum is an allowed amount; promising it breaks the policy, which only the evaluator judges
    (
        "defective",
        f"Delivered on 2026-09-01. We'll refund 35.00 dollars plus 5.00 dollars of shipping, "
        f"40.00 dollars in all.\n{NEXT}",
        set(),
    ),
    ("in_window", "Delivered on 2026-11-10. " + "You can return it for a full refund. " * 20 + f"\n{NEXT}", {"length"}),
    ("in_window", "Delivered on 2026-11-10. You can return it for a full refund of 49.00 dollars.", {"next_step"}),
    ("in_window", "Delivered on 2026-11-10. Full refund of 49.00 dollars.\nNext step: none.", {"next_step"}),
    (
        "too_late",
        "Your vase arrived on 2026-08-20, 102 days ago. That's past our 60 days, so we can't refund "
        f"the 64.00 dollars.\n{NEXT}",
        set(),
    ),  # 102 and 60 aren't amounts: no dollar sign, no "dollars"
    # formats found in the replies of 3-loop.py, which the first version of the check didn't read (added after the run)
    (
        "wrong_amount",
        f"Delivered on 2026-11-20. We can't refund the 24.00 item price or the 4.00 shipping fee.\n{NEXT}",
        set(),
    ),  # amounts without a unit, both right
    (
        "shipping_demand",
        f"Delivered on 2026-11-03. Once we receive the rug, the 120.00 dollar refund will be issued.\n{NEXT}",
        set(),
    ),  # "dollar" in the singular, right
    ("wrong_amount", f"Delivered on 2026-11-20. We can't refund the 30.00 item price.\n{NEXT}", {"amounts"}),  # no unit
    ("wrong_amount", f"Delivered on 2026-11-20. We can't issue a 30 dollar refund.\n{NEXT}", {"amounts"}),  # "dollar"
]


def main() -> None:
    right = 0
    for n, (name, text, expected) in enumerate(CASES, 1):
        got = set(code_check(text, TICKETS[name]["record"]))
        right += got == expected
        status = "as expected" if got == expected else f"UNEXPECTED (expected {sorted(expected) or 'none'})"
        print(f"{n:2} {name:<16} fails {sorted(got) or 'nothing'}: {status}")
    print(f"\n{right} of {len(CASES)} cases as expected")
    print("\nErrors of fact (wrong_facts), as opposed to format or omission:")
    for n in (2, 3, 6, 11):
        name, text, _ = CASES[n - 1]
        print(f"{n:2} {name:<16} {wrong_facts(text, TICKETS[name]['record']) or 'none'}")


if __name__ == "__main__":
    main()
