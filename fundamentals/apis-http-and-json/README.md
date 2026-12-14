# APIs, HTTP and JSON: connecting the LLM to a service

A fictional weather forecast API, served on your own computer with the Python
standard library (`weather_service.py`), and an assistant that answers "Will it
rain in Lisbon on 2026-12-15?" from what the service returns. Real city names,
made-up numbers: every response carries `"source": "demo data"`.

The code chooses the route here (one fixed request per question), so this is a
workflow, not an agent: the model only writes the answer.

`0-basics.py` is the lesson in a straight line, on one model
(`anthropic/claude-haiku-5.5`, reasoning off): start the service, send a GET,
print the status, the content type and the body, keep only the fields the
question needs (`observed`), derive the yes/no in code with an explicit rule
(`rain_likely`, `precipitation_probability >= 50`, in `derived`), and ask the
model only to write the answer from that evidence. The scripts
after it are the experiments.

| File | What it shows |
|---|---|
| `0-basics.py` | The lesson: the request, the response, the evidence (observed and derived) and the answer. Imports only `start_service` from `weather_service.py`. |
| `1-json-shapes.py` | No LLM call, no key needed. A value, `null`, an empty list and a missing field, for the same question on three cities, and what the assistant may say in each case; then what the contract (`/openapi.json`) said about those fields. |
| `2-evidence.py` | The whole JSON or only the evidence, on two models and four forecasts (16 calls), checked by code with the rules of `cases.py`. Here the code derives nothing: the model gives the verdict, to see what it draws from the JSON. Saves `results/evidence.json`. |
| `cases.py` | The cases, the rule for an unsupported claim (what code checks, what is reviewed by hand) and handwritten answers that test the checker before any call. Written before any run. Data and checks only. |
| `weather_service.py` | Infrastructure: the demo API. `GET /cities/{city}/forecast?date=YYYY-MM-DD` and `GET /openapi.json`. |

## Running it

```bash
cp .env.example .env  # add your OpenRouter key (not needed for 1-json-shapes.py)
uv run --with-requirements requirements.txt 0-basics.py
uv run --with-requirements requirements.txt 1-json-shapes.py
uv run --with-requirements requirements.txt 2-evidence.py
uv run --with-requirements requirements.txt cases.py   # only the checker tests
```

The scripts start the service in a background thread, on a free port chosen by
the system, so a port in use never gets in the way. To watch the requests
arrive, run the service in a second terminal instead:

```bash
uv run --with-requirements requirements.txt weather_service.py   # http://127.0.0.1:8765
```

and, in `0-basics.py`, replace `base_url = start_service()` with
`base_url = "http://127.0.0.1:8765"`. If 8765 is taken, the service says so
and suggests `--port 8766`.

`http.server` is not meant for production (the Python docs: it "only implements
basic security checks"). The service only listens on `127.0.0.1`.

## What counts as an unsupported claim

Written in `cases.py` before the run. Checked by code, on every answer of
`2-evidence.py`: the rain verdict (`yes`, `no` or `unknown`) follows only
`precipitation_probability`; every number in the answer appears in the evidence
sent; the answer does not talk about a field that was not sent (by word
patterns). Reviewed by hand: inferences from fields that were sent, numbers
written in words, claims with none of the patterns.

## Results (2026-12-14, reasoning off)

`0-basics.py`, one run on Haiku (one call, US$ 0.000055 by the key's usage),
with the observed and derived evidence and a system prompt that asks for the
conclusion and the observed value, without field names or the rule: status 200,
`application/json`, `"rain_likely": true`, and the answer "Yes, rain is likely in
Lisbon on December 15, 2026. The weather service puts the chance of
precipitation at 80%. Please note the source of this forecast is demo data."
(Two earlier versions of the script cost about US$ 0.00004 and US$ 0.0000647.)

`2-evidence.py`, 16 calls, US$ 0.001011:

| Model | Format | Right verdict | Unsupported (code) | Input tokens |
|---|---|---|---|---|
| claude-haiku-5.5 | full | 4/4 | 0/4 | 1970 |
| claude-haiku-5.5 | minimal | 4/4 | 0/4 | 1679 |
| gpt-6-luna | full | 4/4 | 0/4 | 879 |
| gpt-6-luna | minimal | 4/4 | 0/4 | 661 |

Hand review of the 16 answers: no unsupported claim. With the whole JSON, the
answers bring more fields (the amount of rain, the update time, and, from Haiku,
cloud cover and humidity in the two cases without a chance of rain, with "these
alone do not confirm rain"); none of the answers about Tokyo mentions its wind
advisory. With only the evidence, the answers stay on the chance of rain and the
source. The first two runs, in total: US$ 0.0010553 by the key's usage.
