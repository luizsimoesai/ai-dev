# Agent frameworks: the LangChain ecosystem

One handbook agent (four fictional policy documents, the same as in
`fundamentals/workflow-or-agent`), built three times: by hand with the `openai`
SDK, with LangChain's `create_agent`, and as a LangGraph graph. The same system
prompt, the same tools (two reads and `propose_update`, a write that is only
proposed), the same models through OpenRouter, reasoning off and
`require_parameters` on, at most 8 model calls per request.

`1-create-agent.py` is the lesson in a straight line, on one model
(`anthropic/claude-haiku-5.5`, reasoning off): `create_agent` with the two read
tools and one question, then every message of the run. The scripts after it are
the experiments.

Versions tested (pinned in `requirements.txt`): `langchain` 1.5.2,
`langchain-openrouter` 0.3.0, `langgraph` 1.2.24, `openai` 3.61.0. The APIs
change fast; the code follows the official docs as of 2026-12-01.

| File | What it shows |
|---|---|
| `1-create-agent.py` | The lesson: the tools as functions with `@tool`, `create_agent` with the model and the system prompt, one `invoke()`, and the messages of the loop it ran. Imports only the documents from `handbook.py`. |
| `by_hand.py` | The agent by hand: the tool schemas written out, the loop of `fundamentals/agent-loop`, a write that stops the loop for approval. |
| `with_langchain.py` | The same agent with `create_agent`: `HumanInTheLoopMiddleware` for the write, `ModelCallLimitMiddleware` for the limit, a checkpointer for the pause. |
| `with_langgraph.py` | The same agent as a graph: a model node, a tools node, an approval node with `interrupt()`, the routes between them and `recursion_limit`. |
| `2-checks.py` | No LLM call, no key needed. The three versions on a fake OpenRouter (an `httpx.MockTransport`), to see the exact request each one sends: reasoning off and `require_parameters` in all three, the system prompt unchanged, and the tool schemas compared. Then the lines of code of each version and of the installed packages behind it. |
| `3-compare.py` | The three versions on the four requests and both models, checked against `cases.py`; the saved requests compared. Saves `results/compare.json`. |
| `cases.py` | The answer key and the rule for counting lines, written before any run. Data only. |
| `handbook.py` | The documents, the requests, the checks, the shared settings and the tool functions, the same for the three versions (not counted in their lines). |
| `recorder.py` | Infrastructure: an `httpx` transport that saves every call with its exact HTTP request body and replays it only if the body is the same (the API key travels in a header and is never saved). |

## How lines are counted

A line counts if it has code: no blank lines, no comment-only lines, no
docstrings. Each version file is counted alone; `handbook.py` and `recorder.py`
are not counted in any version. The installed packages behind each version are
counted apart, with the same rule (`httpx` and `pydantic`, used by all three,
left out).

## Results (2026-12-01, reasoning off)

`1-create-agent.py`, one run on Haiku (3 model calls, about US$ 0.00044 by the
key's usage): `list_documents`, then three documents read in one step, then the
answer (300 dollars a month, with the manager's approval).

`2-checks.py`: in all three requests, `reasoning {'enabled': False}` and
`provider {'require_parameters': True}`, and the system prompt as written. The
tool schemas differ in one detail: `by_hand.py` sends `"required": []` for
`list_documents`, the framework versions leave it out. Lines of code:
`by_hand.py` 38, `with_langchain.py` 31, `with_langgraph.py` 49; installed
packages behind them: `openai` 159373 lines, the LangChain packages 237730.

`3-compare.py`, 69 calls, US$ 0.006091:

| Model | Version | Right | Model calls | Input tokens |
|---|---|---|---|---|
| claude-haiku-5.5 | by_hand | 4/4 | 12 | 10489 |
| claude-haiku-5.5 | with_langchain | 4/4 | 12 | 10375 |
| claude-haiku-5.5 | with_langgraph | 4/4 | 12 | 10370 |
| gpt-6-luna | by_hand | 4/4 | 11 | 3158 |
| gpt-6-luna | with_langchain | 4/4 | 11 | 3144 |
| gpt-6-luna | with_langgraph | 4/4 | 11 | 3144 |

The answer key held on answers, calls and tokens, and missed twice. It expected
the same tool schemas (they differ in `"required": []`) and `by_hand.py` as the
longest file (`with_langgraph.py` is). The small token difference comes from
`by_hand.py`, not from the frameworks: it passes `read_document`'s text through
`json.dumps()`, so the model gets the document as a quoted string with escaped
line breaks; the frameworks send the text as it is.

## Run

```bash
cd fundamentals/agent-frameworks/
cp .env.example .env            # add your OpenRouter key
uv run --with-requirements requirements.txt 1-create-agent.py
uv run --with-requirements requirements.txt 2-checks.py
uv run --with-requirements requirements.txt 3-compare.py
```

`1-create-agent.py` calls the model every time it runs. To run `3-compare.py`
again from scratch, delete `results/compare.json`. If a version changes what it
sends, the script stops at the first saved call made with a different request:
delete the file to call the model again. The answers can change from run to run.
