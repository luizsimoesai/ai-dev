"""
3. The travel assistant with the tools after the design
=======================================================

One tool designed for the model: search_flights(origin_city,
destination_city, date, max_price_usd). City names (a city with two airports
is searched in both), up to 5 flights filtered by the budget, prices in
dollars, and errors that say what to do. This file holds the whole version:
the system prompt (the same as in 2-before.py), the tool definition and what
the tool sends back. 1-search-flights.py, the lesson, has a lean version of
this tool, with one model and one request.
From the other files it takes the schedule (flights.py), the three requests
and their criteria (criteria.py), and the tool calling loop of the note on tool
calling, with the saved results and the report (toolkit.py).

    uv run --with-requirements requirements.txt 3-after.py   # needs OPENROUTER_API_KEY

Saves results/before-after.json after every call; running it again replays the saved calls.
"""

import json

from criteria import REQUESTS, grade
from flights import AIRLINES, CITIES, FIRST_DAY, FLIGHTS, LAST_DAY
from toolkit import MAX_STEPS, MODELS, REASONING, Results, ask_with_tools, print_table, report

SYSTEM = (
    "You are a travel assistant. You search flights with the tools; you never book. "
    "Prices are in US dollars. Only mention flights that the tools returned. "
    "Answer in two or three sentences."
)

AFTER_TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "search_flights",
            "description": (
                "Search one-way flights between two cities on one date. Read-only: it never books. "
                "Use city names, such as Paris; a city with more than one airport is searched in all of them. "
                "Returns up to 5 flights sorted by price, each with flight number, airline, airports, departure time "
                "and price in US dollars. If max_price_usd is set, only flights at or under it are returned, "
                "and the reply says what the cheapest flight costs when none fits."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "origin_city": {"type": "string", "description": "City name, for example Lisbon."},
                    "destination_city": {"type": "string", "description": "City name, for example Paris."},
                    "date": {"type": "string", "description": "Departure date, YYYY-MM-DD."},
                    "max_price_usd": {"type": "integer", "description": "Optional budget per ticket, in US dollars."},
                },
                "required": ["origin_city", "destination_city", "date"],
                "additionalProperties": False,
            },
        },
    }
]


def search_flights(origin_city: str, destination_city: str, date: str, max_price_usd: int | None = None) -> dict:
    served = ", ".join(sorted(CITIES))
    for city in (origin_city, destination_city):
        if city not in CITIES:
            return {"error": f"{city} is not served. Cities served: {served}."}
    if len(date) != 10 or not (FIRST_DAY.isoformat() <= date <= LAST_DAY.isoformat()):
        return {"error": f"No schedule for {date}: flights are scheduled from {FIRST_DAY} to {LAST_DAY}."}
    on_day = [
        f
        for f in FLIGHTS
        if f["date"] == date and f["from"] in CITIES[origin_city] and f["to"] in CITIES[destination_city]
    ]
    if not on_day:
        return {"flights": [], "note": f"No flights from {origin_city} to {destination_city} on {date}."}
    fits = [f for f in on_day if max_price_usd is None or f["price_usd"] <= max_price_usd]
    shown = [
        {
            "flight": f["number"],
            "airline": AIRLINES[f["airline"]],
            "from": f["from"],
            "to": f["to"],
            "departs": f"{f['date']} {f['departs']}",
            "price_usd": f["price_usd"],
        }
        for f in sorted(fits, key=lambda f: f["price_usd"])[:5]
    ]
    reply = {"flights": shown}
    if not fits:
        reply["note"] = (
            f"No flight at or under {max_price_usd} dollars on {date}; "
            f"the cheapest costs {min(f['price_usd'] for f in on_day)} dollars."
        )
    return reply


def run_after(name: str, args: dict) -> str:
    if name != "search_flights":
        return json.dumps({"error": f"Unknown tool {name}. The only tool is search_flights."})
    try:
        return json.dumps(search_flights(**args))
    except TypeError:
        return json.dumps({"error": "Expected origin_city, destination_city, date and, optionally, max_price_usd."})


def main() -> None:
    results = Results("before-after")  # the same file for 2-before.py and 3-after.py
    print(f"Reasoning {'on' if REASONING else 'off'} ({results.data['date']}), at most {MAX_STEPS} calls per request")
    rows = []
    for model in MODELS:
        print(f"\n{model} | after")
        for rid, request, check in REQUESTS:
            run = ask_with_tools(results, model, f"after-{rid}", SYSTEM, request, AFTER_TOOLS, run_after)
            right, why = grade(check, run["answer"], MAX_STEPS)
            rows.append(report(model, "after", rid, request, run, right, why))
    print_table(rows)


if __name__ == "__main__":
    main()
