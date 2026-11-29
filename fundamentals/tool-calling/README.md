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

| File | What it shows |
|---|---|
| `toolkit.py` | The models, the tool `sum_transactions` (read-only) and its definition in `tools`, the validation of the arguments, the tool calling loop (at most 3 LLM calls, `tools` sent in every call) and the saved results. |
| `1-anatomy.py` | "How much did I spend on restaurants in September 2026?" Prints each piece of the exchange: `finish_reason`, the tool call (id, name, arguments as a string), the validation, the tool message and the final answer, checked against the total computed in Python. Saves `results/anatomy.json`. |
| `2-parallel.py` | "Compare my restaurant spending in August and September 2026." Shows whether the model asks for both sums in one reply, and that each tool call gets its own tool message with the same id. Saves `results/parallel.json`. |
| `3-validation.py` | First, the validation on hand-written arguments (no LLM call): an unknown category, a date in the wrong format, broken JSON. Then "How much did I spend on restaurants in December 2026?": the arguments fit the schema, the code refuses the period (the statement ends on 2026-10-31) and sends the error back as the tool message. Saves `results/validation.json`. |

All three scripts use `anthropic/claude-haiku-5.5` and `openai/gpt-6-luna` via
OpenRouter, with reasoning off and `provider.require_parameters`, so the
request goes to a provider that supports tools. The tool definition has no
`strict` flag: the code validates the arguments itself, because not every
provider enforces `strict`, and a rule like "the statement ends on
2026-10-31" doesn't fit in a JSON Schema anyway.

## Run

```bash
cd fundamentals/tool-calling/
cp .env.example .env            # add your OpenRouter key
uv run --with-requirements requirements.txt 1-anatomy.py
uv run --with-requirements requirements.txt 2-parallel.py
uv run --with-requirements requirements.txt 3-validation.py
```

To run the scripts again from scratch, delete `results/`. The saved results are
from 2026-11-29: 4 calls for each script, 12 in all, US$ 0.0010 in total. The
answers can change from run to run.

**Without OpenRouter** (not tested here): the scripts use the `openai` SDK, so
another OpenAI-compatible API needs a different `base_url`, key and model name
in `toolkit.py`, and the OpenRouter-only fields in `extra_body` (`reasoning`,
`provider`) removed or replaced by that API's own setting. That applies to the
OpenAI API, the Anthropic API (through its OpenAI-compatible endpoint) and
Ollama on your computer (`http://localhost:11434/v1`, with a model that
supports tools, such as `qwen3:8b`).
