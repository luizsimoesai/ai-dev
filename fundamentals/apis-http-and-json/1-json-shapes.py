"""
1. Value, null, empty list, missing: what each shape lets the assistant say
===========================================================================

No LLM call, no key needed. The same question ("will it rain, and are there alerts?")
for three cities on the demo service. For two fields, the script tells apart the
four shapes a JSON value can take and prints what the assistant may say in each
case. Then it reads the service's contract (/openapi.json) to see what the
documentation already said about those shapes.

    uv run --with-requirements requirements.txt 1-json-shapes.py
"""

import json
import urllib.request

from weather_service import start_service

DAY = "2026-12-15"
CITIES = ["lisbon", "tokyo", "nairobi"]


def get_json(url: str) -> dict:
    with urllib.request.urlopen(url, timeout=5) as response:
        return json.loads(response.read())


def shape(forecast: dict, name: str) -> str:
    """The four cases, in the order they must be tested: missing first, then null, then an empty list."""
    if name not in forecast:
        return "missing"
    if forecast[name] is None:
        return "null"
    if forecast[name] == []:
        return "empty list"
    return "value"


# What the assistant may say about each field, for each shape
MAY_SAY = {
    "precipitation_probability": {
        "value": "the chance of rain is {value}%",
        "null": "the service has no rain probability for this day",
        "missing": "the response does not mention rain probability",
    },
    "alerts": {
        "value": "alerts issued: {value}",
        "empty list": "no alerts were issued",
        "missing": "nothing can be said about alerts",
    },
}


def main() -> None:
    base_url = start_service()
    for city in CITIES:
        forecast = get_json(f"{base_url}/cities/{city}/forecast?date={DAY}")
        print(f"{forecast['city']}, {DAY}")
        for name, sayings in MAY_SAY.items():
            found = shape(forecast, name)
            raw = json.dumps(forecast[name]) if name in forecast else "(not in the JSON)"
            value = forecast.get(name)
            value = ", ".join(value) if isinstance(value, list) else value
            print(f"  {name:<26} {raw:<26} {found:<11} -> {sayings[found].format(value=value)}")

    contract = get_json(f"{base_url}/openapi.json")["components"]["schemas"]["Forecast"]
    print("\nWhat the contract (/openapi.json) says")
    for name in MAY_SAY:
        required = "required" if name in contract["required"] else "optional"
        print(f"  {name:<26} type {json.dumps(contract['properties'][name]['type']):<20} {required}")


if __name__ == "__main__":
    main()
