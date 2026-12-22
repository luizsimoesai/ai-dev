# ai-dev

Small, working AI examples, organized by concept rather than by provider or framework, so the code stays easy to adapt. Most of it is the code behind the notes on [Luiz Simões.AI](https://www.luizsimoesai.com/en/notes): each note links to its folder here, and each folder's `README.md` says what every script shows and what the published run returned.

## What's inside

- `fundamentals/` — the code of the site's notes, one folder per note (tokens, embeddings, structured output, tool calling, tool design, prompt chaining, routing, parallelization, orchestrator-workers, evaluator-optimizer, context, memory and state, the agent loop, failure modes and safeguards, APIs, HTTP and JSON, from API to tool and more). In each note folder, the numbered scripts hold the lesson and the other `.py` files are modules: data, checks and infrastructure. In `system-prompts`, `what-an-agent-is`, `workflow-or-agent`, `start-simple`, `augmented-llm`, `tool-calling`, `tool-design`, `prompt-chaining`, `routing`, `parallelization`, `orchestrator-workers`, `evaluator-optimizer`, `context-memory-and-state`, `agent-loop`, `failure-modes`, `agent-frameworks`, `apis-http-and-json` and `from-api-to-tool`, the first script is the lesson in a straight line (one model, or none in `from-api-to-tool`; no saved calls, read from top to bottom) and the scripts after it are the experiments.
- `models/` — the same small task (one answer, streaming, a tool call, token counts) with the OpenAI, Anthropic and Ollama SDKs, side by side: what changes when you call each provider directly.

## How to run

You need [uv](https://docs.astral.sh/uv/) and, for the notes' examples that call an API, an [OpenRouter](https://openrouter.ai) API key. `models/` calls each provider directly: it uses OpenAI and Anthropic keys, and its Ollama script needs no key. Each folder is self-contained: its own `requirements.txt` and, where a key is needed, a `.env.example`.

```bash
git clone https://github.com/luizsimoesai/ai-dev.git
cd ai-dev/fundamentals/tool-calling
cp .env.example .env    # then set OPENROUTER_API_KEY
uv run --with-requirements requirements.txt 1-anatomy.py
```

## Versions and cost

- **Python 3.12** (`.python-version`).
- **Dependencies** live in each folder's `requirements.txt`. `fundamentals/agent-frameworks/`, `fundamentals/apis-http-and-json/` and `fundamentals/from-api-to-tool/` pin their main packages; the other folders list package names only, so a fresh run installs the latest versions. The site's note pages give the model and the date of each published run.
- **Models:** the notes' API examples use `anthropic/claude-haiku-5.5` and `openai/gpt-6-luna` through OpenRouter, with reasoning set explicitly (on or off). The internals notes run `Qwen/Qwen2.5-0.5B-Instruct` locally: no API cost, about a 1 GB download. `models/` uses `gpt-6-luna`, `claude-haiku-5-5` and, on your computer, `qwen3.5:4b`.
- **Cost:** the notes' experiments save every call under `results/` and replay it when the request is unchanged, so rerunning them costs nothing; the first script of each note makes new calls. Running a note's scripts from scratch cost from less than a cent to about one cent in the published runs (2026-11 and 2026-12); each folder's `README.md` lists the calls and their cost. Each paid script in `models/` costs about US$ 0.0002 or less per run.

## License

[MIT](LICENSE).

## Development

The root `pyproject.toml` holds only the development tools: [ruff](https://docs.astral.sh/ruff/) as a dev dependency (line length 120). It is not installed when you run a recipe. Before committing a script:

```bash
uv run --group dev ruff format <files>
uv run --group dev ruff check <files>
```
