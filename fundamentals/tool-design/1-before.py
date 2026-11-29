"""
1. The travel assistant with the tools before the design
========================================================

The flight API wrapped as it is, as two tools: list_routes() and
get_flights(route_id). The model gets route IDs and airport codes, every
flight of a route, departures written as 20261212T0720, fares in cents, and
"ERR_404" for an unknown route. This file holds the whole version: the system
prompt, the tool definitions and what each tool sends back.
From the other files it takes the schedule (flights.py), the three requests
and their criteria (criteria.py), and the tool calling loop of the note on tool
calling, with the saved results and the report (toolkit.py).
2-after.py asks the same requests with the tools after the design.

    uv run --with-requirements requirements.txt 1-before.py   # needs OPENROUTER_API_KEY in .env

Saves results/before-after.json after every call; running it again replays the saved calls.
"""

import json

from criteria import REQUESTS, grade
from flights import FLIGHTS, ROUTES
from toolkit import MAX_STEPS, MODELS, REASONING, Results, ask_with_tools, print_table, report

SYSTEM = (
    "You are a travel assistant. You search flights with the tools; you never book. "
    "Prices are in US dollars. Only mention flights that the tools returned. "
    "Answer in two or three sentences."
)

BEFORE_TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "list_routes",
            "description": "List routes.",
            "parameters": {"type": "object", "properties": {}, "additionalProperties": False},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_flights",
            "description": "Get flights for a route.",
            "parameters": {
                "type": "object",
                "properties": {"route_id": {"type": "string"}},
                "required": ["route_id"],
                "additionalProperties": False,
            },
        },
    },
]


def list_routes() -> list[dict]:
    return [{"route_id": r, "o": o, "d": d} for r, o, d, _ in ROUTES]


def get_flights(route_id: str) -> list[dict] | str:
    rows = [f for f in FLIGHTS if f["route"] == route_id]
    if not rows:
        return "ERR_404"
    return [
        {
            "fid": f["number"],
            "dep": f["date"].replace("-", "") + "T" + f["departs"].replace(":", ""),
            "fare_cents": f["price_usd"] * 100,
        }
        for f in rows
    ]


def run_before(name: str, args: dict) -> str:
    if name == "list_routes":
        return json.dumps(list_routes())
    if name == "get_flights":
        return json.dumps(get_flights(str(args.get("route_id", ""))))
    return "ERR_400"


def main() -> None:
    results = Results("before-after")  # the same file for 1-before.py and 2-after.py
    print(f"Reasoning {'on' if REASONING else 'off'} ({results.data['date']}), at most {MAX_STEPS} calls per request")
    rows = []
    for model in MODELS:
        print(f"\n{model} | before")
        for rid, request, check in REQUESTS:
            run = ask_with_tools(results, model, f"before-{rid}", SYSTEM, request, BEFORE_TOOLS, run_before)
            right, why = grade(check, run["answer"], MAX_STEPS)
            rows.append(report(model, "before", rid, request, run, right, why))
    print_table(rows)


if __name__ == "__main__":
    main()
