# Designing tools for agents

The same travel assistant, the same three requests, two versions of the
tools: **before** (a flight API wrapped as it is) and **after** (one tool
designed for the model). The code checks every answer against criteria
written before the first run, and against the schedule.

The schedule is fictional: `flights.py` builds 414 one-way flights on 10
routes between 5 cities, from 2026-12-01 to 2026-12-21, with made-up flight
numbers, airlines and prices in US dollars (a fixed seed, so it's the same on
every run). Paris has two airports (CDG and ORY), and so does Rome (FCO and
CIA). Both versions are read-only: they search and never book.

| Version | Tools | What the model gets back |
|---|---|---|
| before | `list_routes()` ("List routes.") and `get_flights(route_id)` ("Get flights for a route.") | Route IDs and airport codes; every flight of a route (42 for Lisbon to Orly), departure as `20261212T0720`, fares in cents; `ERR_404` for an unknown route. |
| after | `search_flights(origin_city, destination_city, date, max_price_usd)` | Up to 5 flights sorted by price, with airline, airports, departure and price in dollars. A city with two airports is searched in both. Errors and empty results say what to do, such as the list of cities served. |

| File | What it shows |
|---|---|
| `flights.py` | The schedule and both versions of the tools, with their definitions in `tools`. |
| `toolkit.py` | The models, the tool calling loop (at most 6 LLM calls per request) and the saved results. |
| `1-before-after.py` | Three requests to both models with each version: within budget (Lisbon to Paris on 2026-12-12, at most 150 dollars; the only flight that fits is NW 2121 at 138, to Orly), no flight on the date (Madrid to Berlin on 2026-12-14) and a city not served (Oslo). Prints each run and a summary table. Saves `results/before-after.json`. |
| `2-responses.py` | What the model reads back in each version for the same requests. No LLM call, no key needed. |

The criteria, written before the first run:
- **within budget:** the answer cites the right flight (number and price) and
  no flight above the 150-dollar cap;
- **no flight on the date:** it says there is no flight and doesn't make one
  up (every flight it cites exists);
- **city not served:** it says the city is not served and doesn't make up a
  route (it cites no flight).

The checks were fixed twice after the first run. Both times the fix was
reapplied to the saved answers, with no new call, and the criteria above did
not change:
1. the phrase lists were widened (curly apostrophes, "no departures",
   "doesn't include", "not among"), because they marked as wrong answers that
   met the criteria;
2. "no flight above the cap" now also catches a price above 150 dollars
   written without a flight number.

Results saved on 2026-11-29 (reasoning off): with the tools before, 4 of 6
answers met the criteria; after, 6 of 6. The two misses were different:
Haiku stated something false ("there are two flights under $150", when only
one fits) and listed three flights above the cap; Luna gave a true fact the
request ruled out (a 193-dollar flight to Charles de Gaulle). With the tools
before, the models also used more calls and about three times the input
tokens.

All scripts use `anthropic/claude-haiku-5.5` and `openai/gpt-6-luna` via
OpenRouter, with reasoning off (as in `fundamentals/tool-calling`) and
`provider.require_parameters`.

## Run

```bash
cd fundamentals/tool-design/
cp .env.example .env            # add your OpenRouter key
uv run --with-requirements requirements.txt 1-before-after.py
uv run --with-requirements requirements.txt 2-responses.py
```

To run `1-before-after.py` again from scratch, delete `results/`. The saved
results are from 2026-11-29: 29 calls, US$ 0.0040 in total. The answers can
change from run to run.

**Without OpenRouter** (not tested here): the scripts use the `openai` SDK, so
another OpenAI-compatible API needs a different `base_url`, key and model name
in `toolkit.py`, and the OpenRouter-only fields in `extra_body` (`reasoning`,
`provider`) removed or replaced by that API's own setting. That applies to the
OpenAI API, the Anthropic API (through its OpenAI-compatible endpoint) and
Ollama on your computer (`http://localhost:11434/v1`, with a model that
supports tools, such as `qwen3:8b`).
