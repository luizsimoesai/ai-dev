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

`1-search-flights.py` is the lesson in a straight line: a lean version of
`search_flights` with the five design principles, one model
(`anthropic/claude-haiku-5.5`, reasoning off) and one request, the two calls
of the tool calling loop written out, no saved calls and no check. The scripts
after it are the experiments: `2-before.py` and `3-after.py` each hold one
version of the tools in full and ask the three requests to both models. `criteria.py`, `flights.py` and
`toolkit.py` are modules: the requests and criteria, the schedule, and the
tool calling loop of `fundamentals/tool-calling` with the infrastructure.

| File | What it shows |
|---|---|
| `1-search-flights.py` | The lesson: the tool after the design, in a lean version (a city resolved to all its airports, an error that lists the cities served, prices in dollars, the budget filter, at most 5 results), its definition, and one request in two calls: the model asks for the tool, the code runs it and sends the result back, the model answers. Leaves out the date error, the airline's name and the note on the cheapest flight, which are in `3-after.py`. |
| `2-before.py` | The whole "before" version in one file: the system prompt, the two tools as the API is (`list_routes`, `get_flights`) and what they send back. Asks the three requests to both models and prints each run and its half of the summary table. |
| `3-after.py` | The whole "after" version in one file: the same system prompt, `search_flights` and what it sends back. Same requests, same output. |
| `4-responses.py` | What the model reads back in each version for the same requests, with the tools loaded from `2-before.py` and `3-after.py`. No LLM call, no key needed. |
| `criteria.py` | The three requests (within budget: Lisbon to Paris on 2026-12-12, at most 150 dollars, where the only flight that fits is NW 2121 at 138, to Orly; no flight on the date: Madrid to Berlin on 2026-12-14; a city not served: Oslo) and the criteria each answer is checked against. |
| `flights.py` | The fictional schedule. |
| `toolkit.py` | The tool calling loop of `fundamentals/tool-calling` (at most 6 LLM calls per request); `Results`, which saves each call with its request and replays it only if the request is the same (it stops with an error otherwise); and the printed report. |

`2-before.py` and `3-after.py` both save to `results/before-after.json`.

The criteria, written before the first run (in `criteria.py`):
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
uv run --with-requirements requirements.txt 1-search-flights.py
uv run --with-requirements requirements.txt 2-before.py
uv run --with-requirements requirements.txt 3-after.py
uv run --with-requirements requirements.txt 4-responses.py
```

To run the scripts again from scratch, delete `results/`. If you change a
prompt, the tools or a parameter, the script stops at the first saved call
made with a different request: delete `results/before-after.json` to call the
model again. The saved results are from 2026-11-29: 29 calls (17 before, 12
after), US$ 0.0040 in total. The answers can change from run to run.

**Without OpenRouter** (not tested here): the scripts use the `openai` SDK, so
another OpenAI-compatible API needs a different `base_url`, key and model
names (all in `toolkit.py`), and the OpenRouter-only fields in `extra_body` (`reasoning`,
`provider`) removed or replaced by that API's own setting. That applies to the
OpenAI API, the Anthropic API (through its OpenAI-compatible endpoint) and
Ollama on your computer (`http://localhost:11434/v1`, with a model that
supports tools, such as `qwen3:8b`).
