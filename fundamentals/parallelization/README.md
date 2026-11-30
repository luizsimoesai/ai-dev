# Parallelization

Some LLM calls don't depend on each other, so they can run at the same time,
with the code joining their outputs. Two variations, on a code review:

- **Sectioning**: three focused reviewers (security, logic, error handling)
  read the same file at the same time, and the code joins their findings. The
  wait is close to the slowest call, not the sum of the three.
- **Voting**: three different prompts (a security reviewer, an attacker, a
  checklist) vote on whether a file has a vulnerability, and the code flags it
  at a threshold of 1, 2 or 3 votes.

The code to review is fictional (`snippets.py`): six short Python files with
problems planted on purpose, each written down with its line and type before
any run. Three files have a security problem and three don't.

The calls run at the same time with the `openai` SDK's async client
(`AsyncOpenAI`) and `asyncio.gather`, which starts the calls together and
returns their results, in order, when the last one ends.

`1-review.py` is the lesson in a straight line: the three focused reviewers on
one model (`anthropic/claude-haiku-5.5`, reasoning off) over the upload file,
the calls sent together, the time of each call and of all three, and the
findings joined in code; steps numbered, no saved calls and no checks of the
answers. The scripts after it are the experiments.

| File | What it shows |
|---|---|
| `1-review.py` | The lesson: the three reviewers' prompts, the schema of a finding (lines, type, issue), the three calls sent together and the join. Imports only the code to review from `snippets.py`. |
| `2-checker.py` | `score()` from `toolkit.py`, the check of a finding against a planted problem (same type, a range of at most 3 lines that includes the planted line), on ten hand-written answers. No LLM call, no key needed. Run it before the paid scripts. |
| `3-sections.py` | One reviewer with all three aspects against the three focused reviewers of the lesson (the same prompts and schema), on both models and all six files, checked with `score()`; the wait (the slowest call of each file) and the sum of the three times. Saves `results/sections.json`. |
| `4-voting.py` | Three different prompts vote on each file, on both models; false positives and false negatives at each threshold. Saves `results/voting.json`. |
| `snippets.py` | The six files to review, whether each has a security problem, and the planted problems as (line, type). Data only. |
| `toolkit.py` | The lesson's reviewers, schema and prompt, moved here for the experiments; `numbered()`, `score()`, the models, `client()` and `Results`, which saves each call with its request and replays it only if the request is the same (it stops with an error otherwise). |

## Run

```bash
cd fundamentals/parallelization/
cp .env.example .env            # add your OpenRouter key
uv run --with-requirements requirements.txt 1-review.py
uv run --with-requirements requirements.txt 2-checker.py
uv run --with-requirements requirements.txt 3-sections.py
uv run --with-requirements requirements.txt 4-voting.py
```

`1-review.py` calls the model every time it runs. To run `3-sections.py` or
`4-voting.py` again from scratch, delete its file in `results/`. If you change
a prompt, the schema or a parameter, the script stops at the first saved call
made with a different request: delete the file to call the model again. The
saved results are from 2026-11-30: 48 calls in `sections.json` (US$ 0.0044)
and 36 in `voting.json` (US$ 0.0018). The answers and the times change from run
to run; the "one after the other" time is the sum of calls timed while running
together, an estimate rather than a run in sequence.

**Without OpenRouter** (not tested here): the scripts use the `openai` SDK, so
another OpenAI-compatible API needs a different `base_url`, key and model
names (in `toolkit.py`, and `MODEL` in `1-review.py`), and the OpenRouter-only
fields in `extra_body` (`reasoning`, `provider`) removed or replaced by that
API's own setting. That applies to the OpenAI API, the Anthropic API (through
its OpenAI-compatible endpoint) and Ollama on your computer
(`http://localhost:11434/v1`, with a model such as `qwen3:8b`).
