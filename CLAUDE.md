# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

A personal collection of small, working AI/LLM example scripts, organized by **concept** rather than by provider or framework, so code stays easy to adapt and compare. This is not a single application — there is no shared entry point, build, or test suite across the repo.

## Repository layout

- `fundamentals/` — the code of the site's notes, one folder per note (each with its own `README.md`).
- `models/` — the same small task with each provider's own SDK: `1-openai.py` (Responses API), `2-anthropic.py` (Messages API) and `3-ollama.py` (local). The three scripts keep the same steps, prompts and tool, in the same order and with no shared module: a change in one goes in the other two, and all three are run again.
- `_archive/` — local only (gitignored), not part of the repository — do not treat as active code.

Each numbered recipe directory (e.g. `fundamentals/tool-calling/1-anatomy.py`, `2-two-models.py`, ...) is a progressive walkthrough: later files build on earlier ones and often import shared helpers from local modules in the same folder. Read the recipe's own `README.md` before editing — it documents what each numbered file demonstrates.

## Running code

There is **no shared dependency file, virtualenv, or build system across the repo.** Each recipe folder is self-contained:

- Its own `requirements.txt` listing only what that recipe needs.
- Its own `.env.example` where API keys/config are needed — copy to `.env` and fill in before running.
- `requirements.txt` is the committed source of truth for a recipe's dependencies. The only committed `pyproject.toml` is the root one, which holds just the development tools (ruff); recipe folders commit no `pyproject.toml` or `uv.lock`.

Preferred workflow: `uv`, with its own `pyproject.toml`/`uv.lock`/`.venv` scaffolded per recipe folder (mirrors the per-folder `requirements.txt` isolation). From the recipe folder:

```bash
cd fundamentals/<note>/
uv init --bare                 # scaffolds pyproject.toml (no README/git init/.python-version — repo already has those)
uv add -r requirements.txt     # imports deps into pyproject.toml, creates .venv/ and uv.lock
cp .env.example .env           # fill in the required API key(s), if any
uv run <n-script-name>.py      # runs inside the recipe's own environment, no manual activation
```

Only run `uv init --bare` once per folder (skip it if `pyproject.toml` is already there from a previous session). If you add a new dependency mid-task, use `uv add <package>` (not a manual `requirements.txt` edit) so `pyproject.toml`/`uv.lock` stay authoritative — then update `requirements.txt` to match before committing, since that's the file other people (without `uv`) will install from.

`uv init --bare` names the project after the current folder. That name must not match a dependency in the folder's `requirements.txt` (a folder called `openai/`, for example): `uv add` refuses to add a package that matches the project's own name (a self-dependency). If you ever create a new recipe folder whose name matches one of its own dependencies, either name the folder to avoid the collision or pass `uv init --bare --name <something-else>`.

`pip install -r requirements.txt` + a manually-activated venv also works if `uv` isn't available.

Linting and formatting use ruff, configured in the root `pyproject.toml` (`uv run --group dev ruff format <files>` and `uv run --group dev ruff check <files>`). There is no CI and no shared test suite — verify changes by running the relevant script(s) directly.

## Conventions

- Python 3.12 (see `.python-version`).
- Recipes favor plain, readable scripts over frameworks-within-frameworks — e.g. `fundamentals/agent-frameworks` shows the same small agent by hand, with LangChain's `create_agent` and as a LangGraph graph, side by side.
- `.env` files and API keys are never committed (`.env` is gitignored); only commit `.env.example` with placeholder values.
