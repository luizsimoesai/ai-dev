# Routing

Questions about a bank statement come in different kinds. A **router** (one
LLM call with a strict JSON Schema) picks a route from a closed list, the code
**checks** that choice, and the question goes down the chosen path, which
answers on its own: plain code for a total, a second LLM call with its own
prompt for a summary, and fixed replies for the rest.

The statement is fictional (`statement.csv`): 199 transactions from
2026-08-01 to 2026-10-31, in US dollars, negative for money out (the same file
as `fundamentals/tool-calling/statement.csv`).

The routes:

| Route | When | What answers |
|---|---|---|
| `spending` | the total spent in one category in one month | code: the sum of the transactions (income and transfers aren't spending) |
| `month_summary` | a summary of one month | a second LLM call with a prompt of its own, from the total and category totals the code adds up (income and transfers aren't spending, `NOT_SPENDING`) |
| `out_of_scope` | an action (paying, moving money) or anything not about the statement | a fixed reply |
| `unclear` | about the statement, but fits no other route or misses the category or the month | a fixed reply that says what can be asked |

`unclear` is the escape route of the closed list: without it, a question that
fits no route would be forced into one of the others. A choice that fails the
check in code (a route without the category or the month it needs, or a month
outside the statement) goes down the `unclear` path too.

`1-route.py` is the lesson in a straight line: the router on one model
(`anthropic/claude-haiku-5.5`, reasoning off), the check and the paths, over
three questions, one per route, steps numbered, no saved calls and no checks
of the answers. The scripts after it are the experiments.

| File | What it shows |
|---|---|
| `1-route.py` | The lesson: the router prompt, the schema with the closed list of routes, the check in code and the three paths, over three questions. Imports only the statement from `statement.py`. |
| `2-router.py` | The same router (the same prompt, schema and routes) on both models, over 12 questions, with the check as a function (`controller`). Only the routing is tested; the chosen path doesn't run. What counts as right was written for each question before the first run: the outcome after the check, or the set of acceptable outcomes for an ambiguous question. Saves `results/router.json`. |
| `3-controller.py` | The check (loaded from `2-router.py` itself) on hand-written router choices. No LLM call, no key needed. |
| `statement.py` | The statement: the transactions, the categories and the months. Data only. |
| `toolkit.py` | Infrastructure for the experiments: the models, `client()` and `Results`, which saves each call with its request and replays it only if the request is the same (it stops with an error otherwise). |

## Run

```bash
cd fundamentals/routing/
cp .env.example .env            # add your OpenRouter key
uv run --with-requirements requirements.txt 1-route.py
uv run --with-requirements requirements.txt 2-router.py
uv run --with-requirements requirements.txt 3-controller.py
```

`1-route.py` calls the model every time it runs. To run `2-router.py` again
from scratch, delete `results/router.json`. If you change the prompt, the
schema or a parameter, the script stops at the first saved call made with a
different request: delete the file to call the model again. The saved results
are from 2026-11-30: 24 calls, US$ 0.0011 in total. The answers can change
from run to run.

**Without OpenRouter** (not tested here): the scripts use the `openai` SDK, so
another OpenAI-compatible API needs a different `base_url`, key and model
names (in `toolkit.py`, and `MODEL` in `1-route.py`), and the OpenRouter-only
fields in `extra_body` (`reasoning`, `provider`) removed or replaced by that
API's own setting. That applies to the OpenAI API, the Anthropic API (through
its OpenAI-compatible endpoint) and Ollama on your computer
(`http://localhost:11434/v1`, with a model such as `qwen3:8b`).
