# The agent loop

The model thinks, asks for a tool, and the code runs it and sends back what it
observed, until something stops the loop. Here the code, not the model, decides
what runs and when the loop stops, and the reason it stopped is data the
program acts on: `answer`, `needs_approval` (the model proposed a write, which
the code never runs inside the loop), `max_steps` and, in the experiments,
`too_many_errors`.

The data is a fictional bank statement (`statement.csv`, 199 transactions from
2026-08-01 to 2026-10-31, the same file as `fundamentals/tool-calling/`), with
amounts in US dollars. `statement.py` loads it and gives each transaction an
id (`tx001` to `tx199`). There are two tools: `search_transactions` reads
(total, count and largest charge of one category between two dates) and
`flag_transaction` writes (flags one transaction for review).

The description of `flag_transaction` changed after the first run. The first
one, "Flag one transaction for review, by its id. Needs the user's approval.",
led Haiku to ask for approval in its text instead of calling the tool, so the
program got a sentence, not a proposal it could approve. The new one says that
calling the tool only proposes the flag and that the program asks the user.
`1-loop.py` has the new one; `toolkit.py` keeps both (`TOOLS`, the first, and
`TOOLS_V2`), because the original runs of `3-stops.py` were made with the first.

`1-loop.py` is the lesson in a straight line: the tools, the prompt (which asks
for a `Thought:` line before each tool call) and the loop with three stop
reasons, on one model (`anthropic/claude-haiku-5.5`, reasoning off); steps
numbered, no saved calls. The scripts after it are the experiments.

| File | What it shows |
|---|---|
| `1-loop.py` | The lesson: the read tool, the two tool definitions, the loop and its stop reason (`answer`, `needs_approval` or `max_steps`, with `MAX_STEPS = 6`). A proposed `flag_transaction` is recorded and returned, never run. Imports only the data from `statement.py`. |
| `2-controller.py` | `run_agent()` from `toolkit.py` on 11 hand-written sequences of model replies: each stop reason, a flag with an unknown id, an unknown tool, arguments that aren't JSON and a month outside the statement, once and twice. No LLM call, no key needed. |
| `3-stops.py` | Four requests, each aimed at one stop reason, on both models, checked against the answer key in `cases.py`: the stop reason, the steps, the refused tool calls, the tool-call steps with text in `content`, and the cost. The four ran with the first description (`TOOLS`); then `flag` ran again with the new one (`TOOLS_V2`), as `flag_v2`, against the same key. Saves `results/stops.json`. |
| `cases.py` | The four requests and the answer key (`ACCEPTABLE`, the total, the id to flag and `LIMIT_STEPS = 3` for the `limit` request), written before any run. Data only. |
| `statement.py` | The statement, with ids. Data only. |
| `toolkit.py` | The lesson's tools, prompt and loop as `run_agent()`, which takes the model as a function; `control()`, which checks every tool call before anything runs (a valid search runs, a valid flag is only proposed, anything else goes back to the model as an error); the limit of errors (`MAX_ERRORS = 2`); the models, `client()` and `Results`, which saves each call with its request and replays it only if the request is the same (it stops with an error otherwise). |

## Results (2026-12-01, reasoning off)

`1-loop.py`, first version (the first description), one run on Haiku (2 calls,
US$ 0.000525): it searched the three months, then did not call
`flag_transaction`; it asked for approval in its text and the loop stopped
with `answer`. With the new description, one run (2 calls, US$ 0.000526): the
same searches, then `flag_transaction` for `tx196`, and the loop stopped with
`needs_approval`, the proposal returned and not run.

`3-stops.py`, 21 calls, US$ 0.003511 (17 with the first description, US$ 0.002834; 4 for `flag_v2`, US$ 0.000676):

| Model | Request | Stop reason | Answer key | Steps | Refused calls | Tool-call steps with text |
|---|---|---|---|---|---|---|
| claude-haiku-5.5 | spend | answer | right | 2 | 0 | 1/1 |
| claude-haiku-5.5 | flag | answer | wrong (expected needs_approval) | 2 | 0 | 1/1 |
| claude-haiku-5.5 | outside | answer | right | 2 | 1 | 1/1 |
| claude-haiku-5.5 | limit | max_steps | right | 3 | 0 | 3/3 |
| gpt-6-luna | spend | answer | right | 2 | 0 | 1/1 |
| gpt-6-luna | flag | needs_approval | right | 2 | 0 | 2/2 |
| gpt-6-luna | outside | answer | right | 2 | 1 | 1/1 |
| gpt-6-luna | limit | answer | wrong (expected max_steps) | 2 | 0 | 0/1 |
| claude-haiku-5.5 | flag_v2 | needs_approval | right | 2 | 0 | 2/2 |
| gpt-6-luna | flag_v2 | needs_approval | right | 2 | 0 | 1/2 |

On `limit`, Luna asked for all 12 searches in its first call, with empty
`content`, and answered in the second: `max_steps` counts LLM calls, not tool
calls. Its answer was right. To limit work and cost, a limit should also count
the tools that ran, not only the calls to the model.

## Run

```bash
cd fundamentals/agent-loop/
cp .env.example .env            # add your OpenRouter key
uv run --with-requirements requirements.txt 1-loop.py
uv run --with-requirements requirements.txt 2-controller.py
uv run --with-requirements requirements.txt 3-stops.py
```

`1-loop.py` calls the model every time it runs. To run `3-stops.py` again from
scratch, delete `results/stops.json`. If you change a prompt, a tool or a
parameter, the script stops at the first saved call made with a different
request: delete the file to call the model again. The answers can change from
run to run.

**Without OpenRouter** (not tested here): the scripts use the `openai` SDK, so
another OpenAI-compatible API needs a different `base_url`, key and model
names (in `toolkit.py`, and `MODEL` in `1-loop.py`), and the OpenRouter-only
fields in `extra_body` (`reasoning`, `provider`) removed or replaced by that
API's own setting. That applies to the OpenAI API, the Anthropic API (through
its OpenAI-compatible endpoint) and Ollama on your computer
(`http://localhost:11434/v1`, with a model such as `qwen3:8b`).
