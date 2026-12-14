### Introduction

Personal collection of small, working AI examples, organized by concept rather than by provider or framework so the code stays easy to adapt.

## Structure

- `models/` — direct usage of each provider (OpenAI, Anthropic, Ollama): what actually changes from SDK to SDK.
- `techniques/` — provider-agnostic techniques, like RAG from scratch, agentic RAG, prompt engineering, a ReAct agent built from scratch, and typed classification.
- `fundamentals/` — the code of the site's notes, one folder per note (tokens, embeddings, structured output, tool calling, tool design, prompt chaining, routing, parallelization, orchestrator-workers, evaluator-optimizer, context, memory and state, the agent loop, failure modes and safeguards, APIs, HTTP and JSON and more), plus embeddings, document parsing, vector databases, and NLP fundamentals. In each note folder, the numbered scripts hold the lesson and the other `.py` files are modules: data, checks and infrastructure. In `system-prompts`, `what-an-agent-is`, `workflow-or-agent`, `start-simple`, `augmented-llm`, `tool-calling`, `tool-design`, `prompt-chaining`, `routing`, `parallelization`, `orchestrator-workers`, `evaluator-optimizer`, `context-memory-and-state`, `agent-loop`, `failure-modes`, `agent-frameworks` and `apis-http-and-json`, the first script is the lesson in a straight line (one model, no saved calls, read from top to bottom) and the scripts after it are the experiments.
- `mcp_protocol/` — Model Context Protocol recipes: server, client, and function-calling comparisons.
- `tools/` — supporting tooling: uv, deployment (Docker, Google Cloud), scraping, Python utilities.
- `_archive/` — content outside the scope of AI recipes (general Python/dev tutorials, third-party course copies), kept for reference.

Each code recipe carries its own `requirements.txt` (and `.env.example` where relevant) — no shared dependency file across recipes. Run a script from its folder with `uv run --with-requirements requirements.txt <script>.py`.

## Development

The root `pyproject.toml` holds only the development tools: [ruff](https://docs.astral.sh/ruff/) as a dev dependency (line length 120). It is not installed when you run a recipe. Before committing a script:

```bash
uv run --group dev ruff format <files>
uv run --group dev ruff check <files>
```
