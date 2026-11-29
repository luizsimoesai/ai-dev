"""The fictional flight schedule and the two versions of the tools: before and after the design.

Five cities, two of them with two airports (Paris: CDG and ORY; Rome: FCO and
CIA), and 10 one-way routes between airports, from 2026-12-01 to 2026-12-21.
Flight numbers, airlines and prices (US dollars) are made up; a fixed seed
makes the schedule the same on every run. Three facts are set on purpose,
because the three requests depend on them:
- Lisbon to Paris on 2026-12-12: one flight at 150 dollars or less (138), and
  it flies to Orly (ORY), not Charles de Gaulle (CDG): the morning flight of
  route R02;
- Madrid to Berlin: no flight on 2026-12-14 (a Monday; the route skips Mondays);
- Oslo: not served.

Both versions are read-only: they search and never book.
"""

import json
import random
from datetime import date, timedelta

CITIES = {"Lisbon": ["LIS"], "Madrid": ["MAD"], "Paris": ["CDG", "ORY"], "Rome": ["FCO", "CIA"], "Berlin": ["BER"]}
AIRLINES = {"FX": "Fenix Air", "NW": "Nova Wings", "AQ": "Aquila Jet"}
FIRST_DAY, LAST_DAY = date(2026, 12, 1), date(2026, 12, 21)
ROUTES = [("R01", "LIS", "CDG", "FX"), ("R02", "LIS", "ORY", "NW"), ("R03", "LIS", "FCO", "AQ"),
          ("R04", "MAD", "CDG", "FX"), ("R05", "MAD", "BER", "NW"), ("R06", "MAD", "FCO", "AQ"),
          ("R07", "CDG", "BER", "FX"), ("R08", "ORY", "FCO", "NW"), ("R09", "BER", "FCO", "AQ"),
          ("R10", "CIA", "LIS", "FX")]
NO_MONDAYS = {"R05"}


def build_schedule() -> list[dict]:
    rng = random.Random(42)
    flights = []
    for n, (route, origin, dest, airline) in enumerate(ROUTES, 1):
        day = FIRST_DAY
        while day <= LAST_DAY:
            if not (route in NO_MONDAYS and day.weekday() == 0):
                for k, hour in enumerate((rng.randint(6, 11), rng.randint(14, 21))):
                    flights.append({"number": f"{airline} {n}{day.day:02d}{k + 1}", "airline": airline,
                                    "route": route, "from": origin, "to": dest, "date": day.isoformat(),
                                    "departs": f"{hour:02d}:{rng.choice(['05', '20', '35', '50'])}",
                                    "price_usd": rng.randint(152, 320)})
            day += timedelta(days=1)
    for f in flights:  # the one flight within 150 dollars from Lisbon to Paris on 2026-12-12
        if f["route"] == "R02" and f["date"] == "2026-12-12" and f["number"].endswith("1"):
            f["price_usd"] = 138
    return flights


FLIGHTS = build_schedule()


# ---------------------------------------------------------------- before: the API, wrapped as it is

BEFORE_TOOLS = [
    {"type": "function", "function": {
        "name": "list_routes",
        "description": "List routes.",
        "parameters": {"type": "object", "properties": {}, "additionalProperties": False}}},
    {"type": "function", "function": {
        "name": "get_flights",
        "description": "Get flights for a route.",
        "parameters": {"type": "object", "properties": {"route_id": {"type": "string"}},
                       "required": ["route_id"], "additionalProperties": False}}},
]


def list_routes() -> list[dict]:
    return [{"route_id": r, "o": o, "d": d} for r, o, d, _ in ROUTES]


def get_flights(route_id: str) -> list[dict] | str:
    rows = [f for f in FLIGHTS if f["route"] == route_id]
    if not rows:
        return "ERR_404"
    return [{"fid": f["number"], "dep": f["date"].replace("-", "") + "T" + f["departs"].replace(":", ""),
             "fare_cents": f["price_usd"] * 100} for f in rows]


def run_before(name: str, args: dict) -> str:
    if name == "list_routes":
        return json.dumps(list_routes())
    if name == "get_flights":
        return json.dumps(get_flights(str(args.get("route_id", ""))))
    return "ERR_400"


# ---------------------------------------------------------------- after: one tool, designed for the model

AFTER_TOOLS = [{"type": "function", "function": {
    "name": "search_flights",
    "description": (
        "Search one-way flights between two cities on one date. Read-only: it never books. "
        "Use city names, such as Paris; a city with more than one airport is searched in all of them. "
        "Returns up to 5 flights sorted by price, each with flight number, airline, airports, departure time "
        "and price in US dollars. If max_price_usd is set, only flights at or under it are returned, "
        "and the reply says what the cheapest flight costs when none fits."),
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
    }}}]


def search_flights(origin_city: str, destination_city: str, date: str, max_price_usd: int | None = None) -> dict:
    served = ", ".join(sorted(CITIES))
    for city in (origin_city, destination_city):
        if city not in CITIES:
            return {"error": f"{city} is not served. Cities served: {served}."}
    if len(date) != 10 or not (FIRST_DAY.isoformat() <= date <= LAST_DAY.isoformat()):
        return {"error": f"No schedule for {date}: flights are scheduled from {FIRST_DAY} to {LAST_DAY}."}
    on_day = [f for f in FLIGHTS if f["date"] == date
              and f["from"] in CITIES[origin_city] and f["to"] in CITIES[destination_city]]
    if not on_day:
        return {"flights": [], "note": f"No flights from {origin_city} to {destination_city} on {date}."}
    fits = [f for f in on_day if max_price_usd is None or f["price_usd"] <= max_price_usd]
    shown = [{"flight": f["number"], "airline": AIRLINES[f["airline"]], "from": f["from"], "to": f["to"],
              "departs": f"{f['date']} {f['departs']}", "price_usd": f["price_usd"]}
             for f in sorted(fits, key=lambda f: f["price_usd"])[:5]]
    reply = {"flights": shown}
    if not fits:
        reply["note"] = (f"No flight at or under {max_price_usd} dollars on {date}; "
                         f"the cheapest costs {min(f['price_usd'] for f in on_day)} dollars.")
    return reply


def run_after(name: str, args: dict) -> str:
    if name != "search_flights":
        return json.dumps({"error": f"Unknown tool {name}. The only tool is search_flights."})
    try:
        return json.dumps(search_flights(**args))
    except TypeError:
        return json.dumps({"error": "Expected origin_city, destination_city, date and, optionally, max_price_usd."})


VERSIONS = {"before": (BEFORE_TOOLS, run_before), "after": (AFTER_TOOLS, run_after)}
