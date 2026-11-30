# Tool calling: anatomy of a call

The native tool calling format of the Chat Completions API, one piece at a
time: the request carries `tools`, the model replies with `tool_calls`, and
the code validates the arguments, runs the function and sends the result back
as a message with role `tool` and the matching `tool_call_id`. The model never
runs anything; the application does.

The statement is fictional: `statement.csv` has 199 transactions from
2026-08-01 to 2026-10-31 (the same file as
`fundamentals/cost-and-latency/statement-3m.csv`). Amounts are in US dollars,
negative for money out.

The lesson is `1-anatomy.py`, in a straight line, read from top to bottom:
one model, one question, the steps numbered in the comments. The scripts
after it are the experiments: two models, saved calls, checks.
`toolkit.py` is the module: the data, the infrastructure, and the same lesson
as functions that scripts 3 and 4 reuse.

| File | What it shows |
|---|---|
| `1-anatomy.py` | The lesson: the tool `sum_transactions` (a plain function), its definition in `tools`, the first call (the model asks for the tool), the code running it (the arguments arrive as a JSON string), the result sent back with the same `tool_call_id`, and the second call (the model answers). "How much did I spend on restaurants in September 2026?", on `anthropic/claude-haiku-5.5`. From `toolkit.py` it imports only the statement data. No saved calls: every run makes two new calls. |
| `toolkit.py` | The statement data; `client()`; `Results`, which saves each call with its request and replays it only if the request is the same (it stops with an error otherwise); and the lesson as reusable functions for scripts 3 and 4: the tool, its definition, the full validation of the arguments and the tool calling loop (at most 3 LLM calls, `tools` sent in every call). |
| `2-two-models.py` | The same question on two models, with a system prompt that says to use the tool for every number; steps 3 to 6 of the lesson become a loop. Prints each piece of the exchange: `finish_reason`, the tool call (id, name, arguments as a string), whether the arguments could be used, the tool message and the final answer, checked against the total computed in Python. Saves `results/anatomy.json`. |
| `3-parallel.py` | "Compare my restaurant spending in August and September 2026." Shows whether the model asks for both sums in one reply, and that each tool call gets its own tool message with the same id. Saves `results/parallel.json`. |
| `4-validation.py` | First, the validation on hand-written arguments (no LLM call): an unknown category, a date in the wrong format, broken JSON. Then "How much did I spend on restaurants in December 2026?": the arguments fit the schema, the code refuses the period (the statement ends on 2026-10-31) and sends the error back as the tool message. Saves `results/validation.json`. |

The experiments use `anthropic/claude-haiku-5.5` and `openai/gpt-6-luna` via
OpenRouter, with reasoning off (as the lesson does) and `provider.require_parameters`, so the
request goes to a provider that supports tools. The tool definition has no
`strict` flag: the code validates the arguments itself, because not every
provider enforces `strict`, and a rule like "the statement ends on
2026-10-31" doesn't fit in a JSON Schema anyway.

## Run

```bash
cd fundamentals/tool-calling/
cp .env.example .env            # add your OpenRouter key
uv run --with-requirements requirements.txt 1-anatomy.py      # two new calls on every run
uv run --with-requirements requirements.txt 2-two-models.py
uv run --with-requirements requirements.txt 3-parallel.py
uv run --with-requirements requirements.txt 4-validation.py
```

To run the experiments again from scratch, delete `results/`. If you change a
prompt, the tools or a parameter, the script stops at the first saved call
made with a different request: delete that script's file in `results/` to
call the model again. The saved results are from 2026-11-29: 4 calls for each
experiment, 12 in all, US$ 0.0010 in total. The answers can change from run to
run.

**Without OpenRouter** (not tested here): the scripts use the `openai` SDK, so
another OpenAI-compatible API needs a different `base_url` and key (at the top
of `1-anatomy.py`, and in `client()` in `toolkit.py`), model names (`MODEL` in
`1-anatomy.py`, `MODELS` in `2-two-models.py` and `toolkit.py`), and the
OpenRouter-only fields in `extra_body` (`reasoning`, `provider`: `NO_REASONING`
in `1-anatomy.py`, the requests of `2-two-models.py` and `toolkit.py`) removed
or replaced by that API's own setting. That applies to the OpenAI API, the
Anthropic API (through its OpenAI-compatible endpoint) and Ollama on your
computer (`http://localhost:11434/v1`, with a model that supports tools, such
as `qwen3:8b`).
