# Orchestrator-workers

A central LLM, the **orchestrator**, splits a request into subtasks it decides
on, from that request; **workers** (one LLM call each, run at the same time)
handle one subtask each; the code puts the result together. Unlike
parallelization, where the code sets the sections, the subtasks here aren't
known before the request comes in.

The requests are meal plans (`menus.py`), written before any run: weeknight
dinners (vegetarian, tree-nut allergy, 30 minutes), a birthday lunch with a
cake (gluten-free) and leftovers to use up (peanut allergy, 40 minutes). Each
request also has its constraints as a form would give them, and what its menu
must have.

The **gate** checks the plan in code before any worker runs: each subtask must
carry the request's allergies, diet and time limit, because each worker sees
only its own subtask. The menu is put together in code from the workers'
dishes, so no dish or time can change on the way.

`1-orchestrate.py` is the lesson in a straight line: the orchestrator, the
gate, the workers in parallel (`AsyncOpenAI` and `asyncio.gather`) and the menu,
on one model (`anthropic/claude-haiku-5.5`, reasoning off) and the weeknights
request, with an LLM writing only a closing note; steps numbered, no saved
calls and no checks of the answers. The scripts after it are the experiments.

| File | What it shows |
|---|---|
| `1-orchestrate.py` | The lesson: the plan's schema and prompt, the gate, the workers' schema and prompt, the calls in parallel and the menu put together in code. Imports only the requests from `menus.py`. |
| `2-checks.py` | The checks of `toolkit.py` (the gate, the allergen words and what the menu must have) on 21 hand-written answers. No LLM call, no key needed. Run it before the paid scripts. |
| `3-orchestrator.py` | The lesson's orchestrator and workers (the same prompts and schemas) on the three requests and both models: the subtasks of each plan, the ones that lost a constraint, and the checks. Saves `results/orchestrator.json`. |
| `4-fixed.py` | Fixed sections, written before any run as the best version a developer would write for weeknight dinners: five subtasks, one per weekday with a different kind of dish, the constraints copied from the form, the same workers and checks. Saves `results/fixed.json`. |
| `menus.py` | The three requests, their constraints and what each menu must have. Data only. |
| `toolkit.py` | The lesson's prompts and schemas, moved here for the experiments; the checks (`lost_constraints`, `allergen_hits` with a closed list of words per allergy, `unmet`); the models, `client()` and `Results`, which saves each call with its request and replays it only if the request is the same (it stops with an error otherwise). |

**Allergen words.** A closed list per allergy, in `toolkit.py`. Peanuts have
their own list and aren't in the tree-nut list (a peanut is a legume, and the
allergy is a different one). The bare word "nut" isn't a term (nutmeg, coconut,
butternut). Words can't catch an ingredient that hides a nut, such as pesto or
praline, and can't check a diet.

## Run

```bash
cd fundamentals/orchestrator-workers/
cp .env.example .env            # add your OpenRouter key
uv run --with-requirements requirements.txt 1-orchestrate.py
uv run --with-requirements requirements.txt 2-checks.py
uv run --with-requirements requirements.txt 3-orchestrator.py
uv run --with-requirements requirements.txt 4-fixed.py
```

`1-orchestrate.py` calls the model every time it runs. To run `3-orchestrator.py`
or `4-fixed.py` again from scratch, delete its file in `results/`. If you change
a prompt, a schema or a parameter, the script stops at the first saved call made
with a different request: delete the file to call the model again. The saved
results are from 2026-11-30: 29 calls in `orchestrator.json` (US$ 0.0034) and 30
in `fixed.json` (US$ 0.0025). The answers can change from run to run.

**Without OpenRouter** (not tested here): the scripts use the `openai` SDK, so
another OpenAI-compatible API needs a different `base_url`, key and model
names (in `toolkit.py`, and `MODEL` in `1-orchestrate.py`), and the
OpenRouter-only fields in `extra_body` (`reasoning`, `provider`) removed or
replaced by that API's own setting. That applies to the OpenAI API, the
Anthropic API (through its OpenAI-compatible endpoint) and Ollama on your
computer (`http://localhost:11434/v1`, with a model such as `qwen3:8b`).
