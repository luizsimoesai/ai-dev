"""
3. The same path on a real API: will it rain in Lisbon tomorrow?
================================================================

Asks Open-Meteo, a public weather API, and builds the evidence of 0-basics.py: what was observed and what
the code derived. No LLM call, no key, no cost. The output changes with every forecast.

    uv run --with-requirements requirements.txt 3-real-api.py

Weather data by Open-Meteo.com (https://open-meteo.com/), licensed under CC BY 4.0. The free API is for
non-commercial use, under 10,000 calls a day (https://open-meteo.com/en/terms).
"""

import json
from urllib.parse import urlencode
from urllib.request import Request, urlopen

CREDIT = (
    "Weather data by Open-Meteo.com (https://open-meteo.com/), CC BY 4.0 "
    "(https://creativecommons.org/licenses/by/4.0/). Changes: one day kept, rain_likely added."
)
FIELD = "precipitation_probability_max"  # the highest hourly chance of rain of the day, in percent
RAIN_THRESHOLD = 50  # percent, the same rule as 0-basics.py


def main() -> None:
    # 1. Request: coordinates instead of a city name; day 0 is today in Lisbon, day 1 is tomorrow
    place = {"latitude": 38.72, "longitude": -9.14, "timezone": "Europe/Lisbon"}
    url = "https://api.open-meteo.com/v1/forecast?" + urlencode(place | {"daily": FIELD, "forecast_days": 2})
    print("Request: GET", url)
    with urlopen(Request(url, headers={"Accept": "application/json"}), timeout=10) as response:
        print("Status:", response.status, "| Content-Type:", response.headers["Content-Type"])
        body = response.read().decode()
    print("Body:", body)

    # 2. Observed: one list per field, so tomorrow is the same position in each list
    daily = json.loads(body)["daily"]
    observed = {"date": daily["time"][1]}
    if FIELD in daily:  # a missing field stays missing
        observed[FIELD] = daily[FIELD][1]

    # 3. Derived: the same rule as before; null or missing gives no verdict
    probability = observed.get(FIELD)
    rain_likely = None if probability is None else probability >= RAIN_THRESHOLD
    derived = {"rain_likely": rain_likely, "rule": f"{FIELD} >= {RAIN_THRESHOLD}"}

    # The response names neither the city nor the source: the code adds them
    evidence = {"city": "Lisbon", "source": "Open-Meteo.com", "observed": observed, "derived": derived}
    print("Evidence:", json.dumps(evidence))
    print("Credit:", CREDIT)


if __name__ == "__main__":
    main()
