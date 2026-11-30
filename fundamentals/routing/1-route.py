"""Routing: one LLM call picks a route from a closed list; your code checks it and sends the question down that path."""

import json
import os

from dotenv import load_dotenv
from openai import OpenAI

from statement import CATEGORIES, MONTHS, TRANSACTIONS  # the fictional bank statement (data only)

load_dotenv()
client = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=os.environ["OPENROUTER_API_KEY"])
MODEL = "anthropic/claude-haiku-5.5"
NO_REASONING = {"reasoning": {"enabled": False}}  # set explicitly, never the provider default

# 1. The router: a closed list of routes, with an escape route (unclear) for what fits none of them
ROUTES = ["spending", "month_summary", "out_of_scope", "unclear"]
router_prompt = (
    f"Classify the user's question about their bank statement, which covers {MONTHS[0]} to {MONTHS[-1]}. "
    "Routes: spending = the total spent in one category in one month; month_summary = a summary of one month; "
    "out_of_scope = an action (paying, moving money) or anything not about the statement; "
    "unclear = about the statement, but fits no other route or misses the category or the month. "
    "Fill category and month (YYYY-MM) only when the route needs them; otherwise use empty strings."
)
schema = {
    "type": "object",
    "properties": {
        "route": {"type": "string", "enum": ROUTES},
        "category": {"type": "string", "enum": [*CATEGORIES, ""]},
        "month": {"type": "string"},
    },
    "required": ["route", "category", "month"],
    "additionalProperties": False,
}


def route(question: str) -> dict:
    response = client.chat.completions.create(
        model=MODEL,
        messages=[{"role": "system", "content": router_prompt}, {"role": "user", "content": question}],
        response_format={"type": "json_schema", "json_schema": {"name": "route", "strict": True, "schema": schema}},
        extra_body={**NO_REASONING, "provider": {"require_parameters": True}},  # only providers that honor the schema
    )
    return json.loads(response.choices[0].message.content)


# 2. The paths: plain code for a total, a specialized prompt for a summary, fixed replies for the rest
NOT_SPENDING = {"income", "transfers"}  # the app's rule: money in, or moved to your own accounts, isn't spending


def spent(month: str) -> dict:  # what was spent in the month, by category, in dollars, under the app's rule
    totals = {}
    for t in TRANSACTIONS:
        if t["date"][:7] == month and t["category"] not in NOT_SPENDING:
            totals[t["category"]] = round(totals.get(t["category"], 0) - float(t["amount"]), 2)
    return totals


def spending(category: str, month: str) -> str:
    if category in NOT_SPENDING:
        return f"By the app's rule, {category} isn't spending."
    return f"You spent {spent(month).get(category, 0):.2f} dollars on {category} in {month}."


def month_summary(month: str) -> str:
    by_category = spent(month)
    numbers = {"month": month, "total_spent": round(sum(by_category.values()), 2), "by_category": by_category}
    summary_prompt = (
        "Write a 2-sentence summary of a month of spending from these numbers, in US dollars. "
        "Use the numbers as given, including the total; compute nothing."
    )
    response = client.chat.completions.create(
        model=MODEL,
        messages=[{"role": "system", "content": summary_prompt}, {"role": "user", "content": json.dumps(numbers)}],
        extra_body=NO_REASONING,
    )
    return response.choices[0].message.content


OUT_OF_SCOPE = "I can only read your statement: I can't move money, and I can't help with other topics."
UNCLEAR = (
    "I didn't understand. Ask for the spending in one category and month, "
    f"or a summary of one month, from {MONTHS[0]} to {MONTHS[-1]}."
)

# 3. Each question: the router picks, the code checks the choice, and the chosen path answers alone
for question in [
    "How much did I spend on groceries in September 2026?",
    "Give me a short summary of my August 2026.",
    "Can you move 200 dollars to my savings account?",
]:
    choice = route(question)
    print(f"\n{question}\n  router: {choice}")
    if choice["route"] == "spending" and choice["category"] in CATEGORIES and choice["month"] in MONTHS:
        print("  ->", spending(choice["category"], choice["month"]))
    elif choice["route"] == "month_summary" and choice["month"] in MONTHS:
        print("  ->", month_summary(choice["month"]))
    elif choice["route"] == "out_of_scope":
        print("  ->", OUT_OF_SCOPE)
    else:  # unclear, or a choice that failed the check
        print("  ->", UNCLEAR)
