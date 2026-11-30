# The augmented LLM

One LLM call, extended three ways: retrieval and memory put information into
the request; a tool lets the model ask for an action that the code runs.

The codebase is fictional: `project/` is **shortlinks**, a small link shortener
with three modules (`slugs.py`, `store.py`, `expiry.py`) and six tests. One
test fails on purpose: `is_expired()` uses `>` where
`test_link_expires_on_day_90` expects a link to expire on day 90.

The lesson is `1-augmented.py`, in a straight line, read from top to bottom:
the three extensions on one model (`anthropic/claude-haiku-5.5`, reasoning
off), with plain-text answers. The scripts after it are the experiments: each
extension without and with it, on two models, with JSON answers checked by
the code.

| File | What it shows |
|---|---|
| `1-augmented.py` | The lesson: retrieval (the code picks the project file with the most words of the question and puts it in the request), a tool (the model replies `run_tests`, the code runs pytest and sends the output back) and memory (the code saves a convention to `memory.txt` and puts it in the system prompt of a new conversation). Imports only `PROJECT` and `project_files()` from `assistant.py`. No saved calls: every run makes four new calls. |
| `assistant.py` | The models, `request_for()` (one request with a strict JSON Schema), `Results`, which saves each call with a copy of its request and replays it only if the request is the same (it stops with an error otherwise), and the project files. |
| `2-retrieval.py` | "What is the maximum length of a custom slug, and which function checks it?" Without retrieval, and with a keyword search: the code ranks the project files by how many words of the question they contain and puts the top 2 in the request; it also prints the input tokens of each call. Saves `results/retrieval.json`. |
| `3-tool.py` | "Do the shortlinks tests pass? If not, which test fails?" Without a tool, and with the read-only action `run_tests`: the model replies with a JSON action, the code runs pytest and sends the summary back as an observation, without the run time (" in 0.01s"), so the request is the same on every run. At most 3 steps. Saves `results/tool.json`. |
| `4-memory.py` | Session 1: the user states a convention (new function names start with `sl_`); one call extracts what to remember and the code saves it to `results/memory.json`. Session 2, a new conversation: write a new function, without and with the saved notes in the system prompt. The code checks every function name, and counts the arguments of each call to `is_expired` (the project's `is_expired(link, now)` needs 2). Saves `results/memory-calls.json`. |

The experiments use `anthropic/claude-haiku-5.5` and `openai/gpt-6-luna` via
OpenRouter, with reasoning off and `provider.require_parameters`, so the
strict schema is enforced. The actions are JSON replies, as in
`fundamentals/what-an-agent-is`; the APIs' native tool calling format is not
used here.

## Run

```bash
cd fundamentals/augmented-llm/
cp .env.example .env            # add your OpenRouter key
uv run --with-requirements requirements.txt 1-augmented.py   # four new calls on every run
uv run --with-requirements requirements.txt 2-retrieval.py
uv run --with-requirements requirements.txt 3-tool.py
uv run --with-requirements requirements.txt 4-memory.py
```

To see the failing test yourself: `cd project && uv run --with pytest python -m pytest -q`.

To run the experiments again from scratch, delete `results/`. If you change a
prompt, the schema or a parameter, the script stops at the first saved call
made with a different request: delete that script's file in `results/` to
call the model again. The saved results are from 2026-11-24: 4 calls for
`2-retrieval.py`, 6 for `3-tool.py` and 6 for `4-memory.py`, US$ 0.0010 in
total. The answers can change from run to run.

The requests were saved with the calls later, by the same code, with no new
call. In the second step of `3-tool.py`, the saved request is a
reconstruction: on 2026-11-24 the model saw the same pytest output with the
run time at the end, which the code now removes.

**Without OpenRouter** (not tested here): the scripts use the `openai` SDK, so
another OpenAI-compatible API needs a different `base_url` and key (at the top
of `1-augmented.py`, and in `client()` in `assistant.py`), model names (`MODEL`
in `1-augmented.py`, `MODELS` in `assistant.py`), and the OpenRouter-only
fields in `extra_body` (`reasoning`, `provider`: `NO_REASONING` in
`1-augmented.py`, `request_for()` in `assistant.py`) removed or replaced by that API's own setting. That applies to the
OpenAI API, the Anthropic API (through its OpenAI-compatible endpoint, which
may not enforce the strict schema) and Ollama on your computer
(`http://localhost:11434/v1`, with a model that supports structured output,
such as `qwen3:8b`).
