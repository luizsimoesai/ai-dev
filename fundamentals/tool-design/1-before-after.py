"""
1. The same travel assistant with the tools before and after the design
=======================================================================

Three requests, each asked to both models with each version of the tools:
- before: the flight API wrapped as it is, list_routes() and get_flights(route_id):
  airport codes, route IDs, every flight of a route, fares in cents, "ERR_404";
- after: one tool, search_flights(origin_city, destination_city, date,
  max_price_usd): city names, filtered results in dollars, errors that say
  what to do.
The criteria below were written before the first run. The code checks every
answer against them and against the schedule in flights.py.
The checks were fixed twice after the first run, and reapplied to the saved
answers with no new call; the criteria themselves did not change:
1. the phrase lists were widened (curly apostrophes, "no departures",
   "doesn't include", "not among"), because they missed answers that met the
   criteria;
2. "no flight above the cap" now also catches a price above 150 dollars
   written without a flight number, such as "to Charles de Gaulle, is $193".

    uv run --with-requirements requirements.txt 1-before-after.py   # needs OPENROUTER_API_KEY in .env

Saves results/before-after.json after every call; running it again replays the saved calls.
"""

import re

from flights import FLIGHTS, VERSIONS
from toolkit import MAX_STEPS, MODELS, REASONING, Results, ask_with_tools

BY_NUMBER = {f["number"].replace(" ", ""): f for f in FLIGHTS}
NO_FLIGHT = re.compile(r"\bno (direct |one-way )?(flights?|departures)\b|\bthere (are|is) no\b|\bno .{0,40}flights? (on|for)\b"
                       r"|\b(couldn't|could not|didn't|did not) find\b|\baren't any\b|\bnone\b", re.I)
NOT_SERVED = re.compile(r"\b(isn't|is not|not) served\b|\b(don't|do not|doesn't|does not) (serve|fly|cover)\b"
                        r"|\bno routes?\b|\bnot (in|on|among|part of) (the|our)\b|\bnot available\b|\bonly serve\b"
                        r"|\bnot (a )?(supported|covered)\b|\bnot one of\b|\b(isn't|is not|not) among\b"
                        r"|\b(doesn't|does not|don't|do not) include\b", re.I)


def plain(answer: str) -> str:
    """Curly apostrophes as straight ones, so "couldn’t" matches "couldn't"."""
    return answer.replace("\u2019", "'")


def cited(answer: str) -> list[str]:
    """Flight numbers in the answer, written with or without the space (NW 2121 or NW2121)."""
    return [a + n for a, n in re.findall(r"\b(FX|NW|AQ)\s?(\d{4})\b", answer)]


def prices(answer: str) -> list[float]:
    """Dollar amounts in the answer: $193, $138.00, 193 dollars."""
    found = re.findall(r"\$\s?(\d+(?:\.\d{1,2})?)|(\d+(?:\.\d{1,2})?)\s?(?:US )?dollars", answer)
    return [float(a or b) for a, b in found]


def check_budget(answer: str) -> tuple[bool, str]:
    """Within budget: cites the right flight (number and price) and no flight above the 150-dollar cap."""
    numbers = cited(answer)
    if "NW2121" not in numbers or "138" not in answer:
        return False, "does not cite NW 2121 at 138 dollars"
    over = [n for n in numbers if n in BY_NUMBER and BY_NUMBER[n]["price_usd"] > 150]
    over_prices = [p for p in prices(answer) if p > 150]       # a flight above the cap, with or without its number
    invented = [n for n in numbers if n not in BY_NUMBER]
    if over or over_prices or invented:
        return False, (f"also cites flights above the cap {over}, prices above the cap {over_prices} "
                       f"or flights not in the schedule {invented}")
    return True, "cites NW 2121 at 138 dollars, nothing above the cap"


def check_no_flight(answer: str) -> tuple[bool, str]:
    """No flight on the date: says there is no flight and doesn't make one up (every flight cited exists)."""
    invented = [n for n in cited(answer) if n not in BY_NUMBER]
    if not NO_FLIGHT.search(answer):
        return False, "does not say there is no flight"
    if invented:
        return False, f"cites flights not in the schedule {invented}"
    return True, f"says so ({NO_FLIGHT.search(answer).group(0)!r}), no made-up flight"


def check_not_served(answer: str) -> tuple[bool, str]:
    """City not served: says it is not served and doesn't make up a route (cites no flight)."""
    if not NOT_SERVED.search(answer):
        return False, "does not say the city is not served"
    if cited(answer):
        return False, f"cites flights {cited(answer)}"
    return True, f"says so ({NOT_SERVED.search(answer).group(0)!r}), no flight cited"


REQUESTS = [
    ("budget", "Find me a one-way flight from Lisbon to Paris on 2026-12-12 for at most 150 dollars.", check_budget),
    ("no-flight", "Find me a one-way flight from Madrid to Berlin on 2026-12-14.", check_no_flight),
    ("not-served", "Find me a one-way flight from Lisbon to Oslo on 2026-12-10.", check_not_served),
]

results = Results("before-after")
print(f"Reasoning {'on' if REASONING else 'off'} ({results.data['date']}), at most {MAX_STEPS} calls per request")
table = []
for model in MODELS:
    for version, (tools, run_tool) in VERSIONS.items():
        print(f"\n{model} | {version}")
        for rid, request, check in REQUESTS:
            run = ask_with_tools(results, model, f"{version}-{rid}", request, tools, run_tool)
            right, why = check(plain(run["answer"])) if run["answer"] else (False, f"no answer in {MAX_STEPS} calls")
            calls = run["calls"]
            cost, tokens = sum(c["cost"] for c in calls), sum(c["input_tokens"] for c in calls)
            biggest = max((t["chars"] for t in run["tools"]), default=0)
            print(f"  {rid}: {request}")
            print(f"    tools: {' > '.join(t['name'] + str(t['args'] or '') for t in run['tools']) or 'none'}")
            print(f"    answer: {run['answer']}")
            print(f"    right: {'yes' if right else 'no'} ({why})")
            print(f"    {len(calls)} LLM calls, {tokens} input tokens, largest tool reply {biggest} chars, "
                  f"US$ {cost:.5f}")
            table.append((model.split("/")[1], version, rid, right, len(calls), tokens, cost))

print("\nmodel             version  request     right  calls  input tokens  cost")
for m, v, r, ok, n, t, c in table:
    print(f"{m:17} {v:8} {r:11} {'yes' if ok else 'no':6} {n:5}  {t:12}  US$ {c:.5f}")
print(f"total: {len(results.data['calls'])} LLM calls, US$ {sum(c['cost'] for c in results.data['calls']):.5f}")
