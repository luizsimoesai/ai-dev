# Start simple

One request, three ways to build it: plain code, one LLM call and an agent.
The request is "Adjust the pancake recipe for 6 people."

The recipe (`recipe.py`) is fictional: pancakes for 4, in metric units. Every
quantity scales to an exact number except one: 3 eggs for 4 people become 4.5
for 6. The app's rule, written in `scale()`, is that eggs are counted whole and
rounded up, so the app's answer is 5 eggs. The requests sent to the models do
not mention that rule, as in a real app where the rule lives in the code.

The lesson is `1-function-vs-call.py`, in a straight line, read from top to
bottom: the function and one LLM call (`anthropic/claude-haiku-5.5`,
reasoning off) answer the same request, side by side. The scripts after it
are the experiments: the call on two models, and the agent.

| File | What it shows |
|---|---|
| `1-function-vs-call.py` | The lesson: the function `scale()` (multiply every quantity, round eggs up) and one call to the model with the recipe as JSON, the request and a strict JSON Schema; prints both answers side by side. Imports only `RECIPE` from `recipe.py`. No saved calls: every run makes a new call. |
| `recipe.py` | The recipe, the `scale()` function with the rule for whole items, the check (`check()`: every ingredient as `scale()` returns it, same name and unit), the two tools for the agent, `request_for()` and `Results`, which saves each call with a copy of its request and replays it only if the request is the same (it stops with an error otherwise). |
| `2-one-call.py` | The same request on two models: the recipe as JSON and the request go in, the scaled ingredients come back with a strict JSON Schema, and the code checks them. At the end, it times `scale()` itself (no LLM call). Saves `results/one-call.json`. |
| `3-agent.py` | The loop of `fundamentals/what-an-agent-is` with two tools, `get_recipe` and `scale_recipe` (the `scale()` function itself): at each step the model picks one JSON action, the code checks it and runs it, and the result goes back as an observation. At most 6 steps. Saves `results/agent.json` after every call; if the run stops, running it again replays the saved steps and continues. |

The experiments use `anthropic/claude-haiku-5.5` and `openai/gpt-6-luna` via
OpenRouter, with reasoning off and `provider.require_parameters`, so the
strict schema is enforced.

## Run

```bash
cd fundamentals/start-simple/
cp .env.example .env            # add your OpenRouter key
uv run --with-requirements requirements.txt 1-function-vs-call.py   # one new call on every run
uv run --with-requirements requirements.txt 2-one-call.py
uv run --with-requirements requirements.txt 3-agent.py
```

To run the experiments again from scratch, delete `results/`. If you change a
prompt, the schema or a parameter, the script stops at the first saved call
made with a different request: delete that script's file in `results/` to
call the model again. The saved results are from 2026-11-23: 2 calls for `2-one-call.py` and 6 for `3-agent.py`,
US$ 0.0008 in total. The answers and the agent's steps can change from run to
run.

**Without OpenRouter** (not tested here): the scripts use the `openai` SDK, so
another OpenAI-compatible API needs a different `base_url` and key (at the top
of `1-function-vs-call.py`, and in `client()` in `recipe.py`), model names
(`MODEL` in `1-function-vs-call.py`, `MODELS` in `recipe.py`), and the
OpenRouter-only fields in `extra_body` (`reasoning`, `provider`: in the call of
`1-function-vs-call.py` and in `request_for()` in `recipe.py`) removed or replaced by that API's own setting. That applies to the
OpenAI API, the Anthropic API (through its OpenAI-compatible endpoint, which
may not enforce the strict schema) and Ollama on your computer
(`http://localhost:11434/v1`, with a model that supports structured output,
such as `qwen3:8b`).
