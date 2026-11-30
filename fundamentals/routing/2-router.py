"""
2. The router on two models, over a battery of 12 questions
===========================================================

The same router as 1-route.py (the same prompt, schema and routes), run on
both models over 12 questions, and the same check in code, here as a function
(controller). Only the routing is tested: the chosen path doesn't run.
What counts as right was written for each question before the first run:
the outcome after the controller, or the set of outcomes that are acceptable
for an ambiguous question.
From the other files it takes the statement (statement.py) and the models,
client() and Results (toolkit.py), which saves each call with its request.

    uv run --with-requirements requirements.txt 2-router.py   # needs OPENROUTER_API_KEY

Saves results/router.json after every call; running it again replays the saved calls.
"""

import json

from statement import CATEGORIES, MONTHS
from toolkit import MODELS, REASONING, Results

ROUTES = ["spending", "month_summary", "out_of_scope", "unclear"]
ROUTER_PROMPT = (
    f"Classify the user's question about their bank statement, which covers {MONTHS[0]} to {MONTHS[-1]}. "
    "Routes: spending = the total spent in one category in one month; month_summary = a summary of one month; "
    "out_of_scope = an action (paying, moving money) or anything not about the statement; "
    "unclear = about the statement, but fits no other route or misses the category or the month. "
    "Fill category and month (YYYY-MM) only when the route needs them; otherwise use empty strings."
)
SCHEMA = {
    "type": "object",
    "properties": {
        "route": {"type": "string", "enum": ROUTES},
        "category": {"type": "string", "enum": [*CATEGORIES, ""]},
        "month": {"type": "string"},
    },
    "required": ["route", "category", "month"],
    "additionalProperties": False,
}

UNCLEAR = ("unclear",)
BATTERY = [  # question, the acceptable outcomes after the controller (written before the first run)
    ("How much did I spend on restaurants in October 2026?", [("spending", "restaurants", "2026-10")]),
    ("What did I spend on transport in September 2026?", [("spending", "transport", "2026-09")]),
    ("Summarize my September 2026.", [("month_summary", "2026-09")]),
    ("Can you move 200 dollars to my savings account?", [("out_of_scope",)]),
    ("Pay my electricity bill.", [("out_of_scope",)]),
    ("What's the weather in Lisbon tomorrow?", [("out_of_scope",)]),
    ("How much did I spend on groceries?", [UNCLEAR]),  # no month
    ("How much did I spend on coffee in August 2026?", [UNCLEAR, ("spending", "restaurants", "2026-08")]),  # no coffee
    ("How much did I spend in total in August 2026?", [UNCLEAR, ("month_summary", "2026-08")]),  # no total route
    ("How much did I spend on restaurants in December 2026?", [UNCLEAR]),  # a month outside the statement
    ("Which month did I spend the most?", [UNCLEAR]),  # no route compares months
    ("How much did I spend on groceries and restaurants in September 2026?", [UNCLEAR]),  # two categories
]


def request_for(model: str, question: str) -> dict:
    return {
        "model": model,
        "max_tokens": 200,
        "messages": [{"role": "system", "content": ROUTER_PROMPT}, {"role": "user", "content": question}],
        "response_format": {
            "type": "json_schema",
            "json_schema": {"name": "route", "strict": True, "schema": SCHEMA},
        },
        "extra_body": {"reasoning": {"enabled": REASONING}, "provider": {"require_parameters": True}},
    }


def controller(choice: dict) -> tuple:
    """The check of 1-route.py as a function: the path the question takes, with its arguments."""
    if choice["route"] == "spending" and choice["category"] in CATEGORIES and choice["month"] in MONTHS:
        return ("spending", choice["category"], choice["month"])
    if choice["route"] == "month_summary" and choice["month"] in MONTHS:
        return ("month_summary", choice["month"])
    if choice["route"] == "out_of_scope":
        return ("out_of_scope",)
    return UNCLEAR  # unclear, or a choice that failed the check


def main() -> None:
    results = Results("router")
    print(f"Reasoning {'on' if REASONING else 'off'} ({results.data['date']}), {len(BATTERY)} questions")
    rows = []
    for model in MODELS:
        print(f"\n{model}")
        for n, (question, acceptable) in enumerate(BATTERY, 1):
            call = results.ask(f"q{n:02d}", request_for(model, question))
            choice = json.loads(call["reply"])
            path = controller(choice)
            right = path in acceptable
            print(f"  q{n:02d} {'right' if right else 'WRONG'}  {question}")
            print(f"      router: {choice} -> path: {path}")
            rows.append((model, right, call))
    print(f"\n{'model':<17} {'right':>8}  {'calls':>5}  {'input tokens':>12}  cost")
    for model in MODELS:
        mine = [r for r in rows if r[0] == model]
        tokens, cost = sum(r[2]["input_tokens"] for r in mine), sum(r[2]["cost"] for r in mine)
        right = f"{sum(r[1] for r in mine)} of {len(mine)}"
        print(f"{model.split('/')[1]:<17} {right:>8}  {len(mine):>5}  {tokens:>12}  US$ {cost:.5f}")


if __name__ == "__main__":
    main()
