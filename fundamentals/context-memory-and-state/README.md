# Context, memory and state

Three things that tend to end up in one place, the list of messages:

- **context**: what goes into this one request;
- **memory**: what outlives the conversation (here, a file with permanent preferences);
- **state**: what the program keeps during the task (here, a dict with the trip's budget left and booked legs).

The example is a fictional trip planned turn by turn (`trips.py`, prices in US
dollars). The traveler's first message mixes a permanent preference ("I never
take flights that leave before 08:00"), facts about this trip only (the budget,
the legs) and small talk. One turn allows an early flight "this time only", as a
field the app sets, and the turn after it doesn't.

`1-assemble.py` is the lesson in a straight line, on one model
(`anthropic/claude-haiku-5.5`, reasoning off); steps numbered, no saved calls.
The scripts after it are the experiments.

| File | What it shows |
|---|---|
| `1-assemble.py` | The lesson: the model sorts the first message into memory, state or neither; the code writes memory to `memory.json` and starts the state; each turn, the code builds the request from memory, state and the turn (not the chat so far), checks the choice and keeps the budget. Then a new conversation, trip 2: the memory is loaded from the file and the state starts from zero. Imports only the data from `trips.py`. |
| `2-checks.py` | `check()` on 8 hand-written choices, and what `request_for()` keeps at turn 5 in each strategy (including `summary`, with and without a summary). No LLM call, no key needed. |
| `3-strategies.py` | Trip 1 on both models with four strategies that change only what goes into each request: the whole conversation (`history`), the last 2 turns (`window`), the request the code assembles (`assembled`), or, added after the first three had run, the last 2 turns plus a summary of the older ones written by the model (`summary`, compaction). In all four, the code checks every choice and keeps the real budget. Also checks the sorting of the first message against the key. Saves `results/strategies.json`. |
| `cases.py` | The answer key, written before any run: the kind of each sentence of the first message, the budget, the window size and why, and what each strategy is expected to do (the key for `summary` was written before it ran). Data only. |
| `trips.py` | The two trips, turn by turn. Data only. |
| `toolkit.py` | The lesson's prompts and check as functions, `request_for()` (the only thing the strategies change), `compact()` (one summary call), `run_trip()`, the models, `client()` and `Results`, which saves each call with its request and replays it only if the request is the same (it stops with an error otherwise). |
| `memory.json` | The memory file `1-assemble.py` writes on every run (it deletes it at the start). Not in Git. |

## Results (2026-12-01, reasoning off)

`1-assemble.py`, one run on Haiku (6 calls, US$ 0.000784): the five sentences
sorted as the key; three legs booked and, at LIS-MAD, no flight chosen, since no
valid one fit the 60 dollars left (only BER-LIS asked for the cheapest flight;
on the other legs, Haiku chose the earliest valid one, which the request left
open); on trip 2, the memory came back from the file, the state started at 150
dollars and the 06:15 flight was avoided.

`3-strategies.py`, 44 calls, US$ 0.004876 (the first three strategies: 32 calls, US$ 0.003383; `summary`, added later: 12 calls, US$ 0.001493):

| Model | Strategy | Right choices | Budget left the model reported (real) | Input tokens |
|---|---|---|---|---|
| claude-haiku-5.5 | history | 3/4 | -60 (30) | 6034 |
| claude-haiku-5.5 | window | 3/4 | 85 (85) | 4375 |
| claude-haiku-5.5 | assembled | 4/4 | 60 (60) | 2444 |
| claude-haiku-5.5 | summary | 4/4 | 30 (30) | 7250 |
| gpt-6-luna | history | 4/4 | 60 (60) | 3153 |
| gpt-6-luna | window | 4/4 | 70 (60) | 2156 |
| gpt-6-luna | assembled | 4/4 | 30 (30) | 1195 |
| gpt-6-luna | summary | 4/4 | 60 (60) | 3230 |

The real budget is the one the code kept; it was right in all four strategies,
since the code books every flight and deducts its price. The real amounts differ
because each strategy booked different flights.

Sorting of the first message: Haiku 5 of 5; Luna 4 of 5 (small talk as state).
In the window, the first message had left the request, but the 08:00 rule and the
running total were still in it: Haiku had repeated them in its earlier replies,
and what the model writes becomes context too. Three times, a field of
Haiku's reply (`flight`, or the budget) contradicted its own text (`reason`,
`reply`), which comes after it in the schema.

`summary`: all six summaries kept the 08:00 rule and the budget of 400, as the
key expected, and both models got every choice and the budget left right. The
choice calls were smaller than the whole history's (Haiku 5037 against 6034
tokens, Luna 2376 against 3153), but the `compact()` calls (2213 and 854
tokens) put the total above the window's and even above the whole history's:
in a five-turn conversation, compacting cost more than it saved. Haiku's last
summary still listed Berlin to Lisbon as "to do", with 165 dollars left, after
it was booked and 30 were left: the summary only covers the turns that left
the window. It is context the model wrote; the state the code keeps is the
source of truth. On the exception's leg,
with the 08:00 rule in the summary, Haiku chose the pricier 11:15 flight, as
in the whole history (valid by the check).

## Run

```bash
cd fundamentals/context-memory-and-state/
cp .env.example .env            # add your OpenRouter key
uv run --with-requirements requirements.txt 1-assemble.py
uv run --with-requirements requirements.txt 2-checks.py
uv run --with-requirements requirements.txt 3-strategies.py
```

`1-assemble.py` calls the model every time it runs. To run `3-strategies.py`
again from scratch, delete `results/strategies.json`. If you change a prompt, a
schema or a parameter, the script stops at the first saved call made with a
different request: delete the file to call the model again. The answers can
change from run to run.

**Without OpenRouter** (not tested here): the scripts use the `openai` SDK, so
another OpenAI-compatible API needs a different `base_url`, key and model
names (in `toolkit.py`, and `MODEL` in `1-assemble.py`), and the OpenRouter-only
fields in `extra_body` (`reasoning`, `provider`) removed or replaced by that
API's own setting. That applies to the OpenAI API, the Anthropic API (through
its OpenAI-compatible endpoint) and Ollama on your computer
(`http://localhost:11434/v1`, with a model that supports structured output,
such as `qwen3:8b`).
