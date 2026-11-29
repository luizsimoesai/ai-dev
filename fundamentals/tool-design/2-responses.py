"""
2. What the model reads back, before and after (no LLM call)
============================================================

The tool replies each version gives for the three requests of 1-before-after.py,
as the model would see them. The before version has no way to filter, so the
model gets every flight of a route and has to find the date and the price
itself; the after version returns only what the request needs.

    uv run --with-requirements requirements.txt 2-responses.py   # no API key needed
"""

import json

from flights import run_after, run_before

print("BEFORE")
routes = run_before("list_routes", {})
print(f"list_routes() -> {routes}")
flights = json.loads(run_before("get_flights", {"route_id": "R02"}))
print(f"get_flights(R02) -> {len(flights)} flights, {len(json.dumps(flights))} chars; first 3:")
for f in flights[:3]:
    print(f"  {json.dumps(f)}")
print(f"get_flights(R99) -> {run_before('get_flights', {'route_id': 'R99'})}")

print("\nAFTER")
for args in ({"origin_city": "Lisbon", "destination_city": "Paris", "date": "2026-12-12", "max_price_usd": 150},
             {"origin_city": "Madrid", "destination_city": "Berlin", "date": "2026-12-14"},
             {"origin_city": "Lisbon", "destination_city": "Oslo", "date": "2026-12-10"}):
    print(f"search_flights({', '.join(f'{k}={v}' for k, v in args.items())})\n  -> {run_after('search_flights', args)}")
