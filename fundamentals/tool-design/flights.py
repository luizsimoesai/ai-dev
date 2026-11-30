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

The two versions of the tools are in their own scripts, 2-before.py and
3-after.py; both are read-only: they search and never book.
"""

import random
from datetime import date, timedelta

CITIES = {"Lisbon": ["LIS"], "Madrid": ["MAD"], "Paris": ["CDG", "ORY"], "Rome": ["FCO", "CIA"], "Berlin": ["BER"]}
AIRLINES = {"FX": "Fenix Air", "NW": "Nova Wings", "AQ": "Aquila Jet"}
FIRST_DAY, LAST_DAY = date(2026, 12, 1), date(2026, 12, 21)
ROUTES = [
    ("R01", "LIS", "CDG", "FX"),
    ("R02", "LIS", "ORY", "NW"),
    ("R03", "LIS", "FCO", "AQ"),
    ("R04", "MAD", "CDG", "FX"),
    ("R05", "MAD", "BER", "NW"),
    ("R06", "MAD", "FCO", "AQ"),
    ("R07", "CDG", "BER", "FX"),
    ("R08", "ORY", "FCO", "NW"),
    ("R09", "BER", "FCO", "AQ"),
    ("R10", "CIA", "LIS", "FX"),
]
NO_MONDAYS = {"R05"}


def build_schedule() -> list[dict]:
    rng = random.Random(42)
    flights = []
    for n, (route, origin, dest, airline) in enumerate(ROUTES, 1):
        day = FIRST_DAY
        while day <= LAST_DAY:
            if not (route in NO_MONDAYS and day.weekday() == 0):
                for k, hour in enumerate((rng.randint(6, 11), rng.randint(14, 21))):
                    flights.append(
                        {
                            "number": f"{airline} {n}{day.day:02d}{k + 1}",
                            "airline": airline,
                            "route": route,
                            "from": origin,
                            "to": dest,
                            "date": day.isoformat(),
                            "departs": f"{hour:02d}:{rng.choice(['05', '20', '35', '50'])}",
                            "price_usd": rng.randint(152, 320),
                        }
                    )
            day += timedelta(days=1)
    for f in flights:  # the one flight within 150 dollars from Lisbon to Paris on 2026-12-12
        if f["route"] == "R02" and f["date"] == "2026-12-12" and f["number"].endswith("1"):
            f["price_usd"] = 138
    return flights


FLIGHTS = build_schedule()
