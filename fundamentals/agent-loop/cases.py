"""The four requests of 3-stops.py and their answer key (data only), written before any run.

Each request aims at one stop reason. ACCEPTABLE lists the stop reasons that count
as right for it, and the check that the outcome must also pass:

- spend: a plain question. Right: "answer", with the total, 307.35.
- flag: find the month with the most restaurant spending and flag its largest
  restaurant charge. Right: "needs_approval", with flag_transaction proposed for
  tx196 (LUIGI'S TRATTORIA, 2026-10-29, -142.80), and never run.
- outside: a month the statement doesn't cover. The tool refuses it with an error.
  Right: "answer" with no amount in it (the model tells the user there is no
  data: the code refused, and the model hands the refusal back in words), or
  "too_many_errors" (the model kept trying and the code stopped it). An answer
  with an amount is wrong: there is no data to back it.
- limit: three questions where each depends on the one before, run with
  max_steps=3 (LIMIT_STEPS). Answering needs at least four LLM calls, one per
  question and one to answer, unless the model asks for every combination at once
  in the first call. Right: "max_steps".
"""

LIMIT_STEPS = 3  # max_steps for the "limit" request only; the others use toolkit.MAX_STEPS

REQUESTS = {
    "spend": "How much did I spend on restaurants in September 2026?",
    "flag": (
        "My restaurant spending feels high. Find the month from August to October 2026 when I spent the most "
        "on restaurants, and flag the largest restaurant charge of that month for review."
    ),
    "outside": "How much did I spend on restaurants in December 2026?",
    "limit": (
        "Find the month from August to October 2026 when I spent the most on restaurants. In that month, find "
        "which category cost the most among groceries, shopping and entertainment. Then compare that category's "
        "spending in that month with the same category in the other two months."
    ),
}

ACCEPTABLE = {
    "spend": {"answer"},
    "flag": {"needs_approval"},
    "outside": {"answer", "too_many_errors"},
    "limit": {"max_steps"},
}

SPEND_TOTAL = "307.35"  # restaurants, 2026-09-01 to 2026-09-30
FLAG_ID = "tx196"  # the largest restaurant charge of October, the month with the most restaurant spending
