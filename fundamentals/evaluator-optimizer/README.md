# Evaluator-optimizer

One LLM call writes a reply; your **code** checks what it can and a second
LLM call, the **evaluator**, judges the rest; their feedback goes back to the
writer, and the loop repeats until both approve or a limit of rounds is
reached. The stopping rule and the limit live in code.

The tickets are customer support requests to an online store (`tickets.py`):
a returns policy, six tickets with their order records, and most with a trap,
such as a wrong date or amount cited by the customer, or a request outside
the policy. `EXPECTED`, the decision the policy calls for, was written before
any run.

The code checks four criteria: dates (the delivery date cited, no date outside
the order record), amounts (only the item price, the shipping fee or their
sum), length (at most 120 words) and the next step (the last line starts with
`Next step:`). The evaluator judges tone and policy, and also gives a verdict
on the code's four, which only the experiment uses: to compare, criterion by
criterion, what it passed with what the code failed, and to tell errors of fact
(a date or an amount that isn't in the order record) from errors of format or
omission.

`1-refine.py` is the lesson in a straight line: the writer, the code check, the
evaluator and the loop, on one model (`anthropic/claude-haiku-5.5`, reasoning
off) and the `wrong_date` ticket; steps numbered, no saved calls. The scripts
after it are the experiments.

| File | What it shows |
|---|---|
| `1-refine.py` | The lesson: the writer's prompt and schema (a decision and a reply), `code_check()`, the evaluator's prompt and schema (a verdict per criterion) and the loop, which stops when the code and the evaluator both approve, or after 3 rounds. Imports only the data from `tickets.py`. |
| `2-checks.py` | `code_check()` on 17 hand-written replies, each with the criteria it should fail, then `wrong_facts()` on four of them. The last four replies were added after reading the outputs of `3-loop.py`: the first version of the amounts check didn't read numbers without "dollars" or with "dollar" in the singular, formats found in real replies; the fixed version reads them, and the verdicts on every saved reply are the same. No LLM call, no key needed. |
| `3-loop.py` | The lesson's loop on the six tickets and both models, each reviewing its own replies: rounds, the tickets that stopped at the limit, the first reply against the last (the code check, and the decision against `EXPECTED`), the agreement between the code and the evaluator on each of the code's four criteria, the replies with an error of fact, and, for the tickets stopped at the limit, the calls spent after the reply was already right but for the line of the next step. Saves `results/loop.json`. |
| `tickets.py` | The policy, the tickets and `EXPECTED`. Data only. |
| `toolkit.py` | The lesson's prompts, schemas and `code_check()`, moved here for the experiments; `wrong_facts()`, the dates and amounts that aren't in the order record; the models, `client()` and `Results`, which saves each call with its request and replays it only if the request is the same (it stops with an error otherwise). |

## Run

```bash
cd fundamentals/evaluator-optimizer/
cp .env.example .env            # add your OpenRouter key
uv run --with-requirements requirements.txt 1-refine.py
uv run --with-requirements requirements.txt 2-checks.py
uv run --with-requirements requirements.txt 3-loop.py
```

`1-refine.py` calls the model every time it runs. To run `3-loop.py` again from
scratch, delete `results/loop.json`. If you change a prompt, a schema or a
parameter, the script stops at the first saved call made with a different
request: delete the file to call the model again. The saved results are from
2026-11-30: 52 calls (US$ 0.0105). The answers can change from run to run.

**Without OpenRouter** (not tested here): the scripts use the `openai` SDK, so
another OpenAI-compatible API needs a different `base_url`, key and model
names (in `toolkit.py`, and `MODEL` in `1-refine.py`), and the OpenRouter-only
fields in `extra_body` (`reasoning`, `provider`) removed or replaced by that
API's own setting. That applies to the OpenAI API, the Anthropic API (through
its OpenAI-compatible endpoint) and Ollama on your computer
(`http://localhost:11434/v1`, with a model such as `qwen3:8b`).
