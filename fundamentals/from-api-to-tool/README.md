# From API to tool: what to do when the service fails

The function that sits between an API and the tool a model sees. It checks the
input, sends the request, checks the answer, and returns either evidence or a
failure with its layer (input, network, HTTP or content), its kind and a record.
The API is fictional (`rooms_service.py`, meeting rooms), runs on your own
computer and fails in fixed ways, by room, so every run gives the same result.

`0-basics.py` is the lesson in a straight line. Unlike the first script of the
other folders, it calls no model: the function is the lesson. The scripts after
it are the experiments.

| File | What it shows |
|---|---|
| `0-basics.py` | The lesson: a good request, an impossible date and a room that is not there. One attempt, no message texts. |
| `1-failures.py` | 24 cases, expected and observed: layer, kind, attempts and requests that reached the service. Holds the message for each kind. No LLM call. |
| `2-contract.py` | `/openapi.json` compared with five real answers, and what the function did with each. No LLM call. |
| `3-tool.py` | The function as a tool, on two models: input errors go back to the model once, other failures end with a fixed message. Then the 404 and 503 texts are sent to the model instead, to compare. Saves `results/tool.json`. |
| `rooms_tool.py` | Module: the function of `0-basics.py` with retries, `Retry-After`, at most 5 s per wait, and `timeout` and `sleep` as parameters. Its record has three more fields: `waited_s`, `retry_after_s` and `elapsed_ms`. |
| `cases.py` | Data and checks, written before any run: what is expected of each case and question, and the rule for a claim beyond the error, tested on handwritten answers. |
| `rooms_service.py` | Infrastructure: the demo API. `GET /rooms/{room}/availability?date=YYYY-MM-DD` and `GET /openapi.json`. |

## Running it

```bash
uv run --with-requirements requirements.txt 0-basics.py
uv run --with-requirements requirements.txt 1-failures.py
uv run --with-requirements requirements.txt 2-contract.py
cp .env.example .env  # add your OpenRouter key, only for 3-tool.py
uv run --with-requirements requirements.txt 3-tool.py
```

The demo key is in `rooms_service.py` because the service is fictional; a real
key would come from the environment. RFC 6750 requires TLS for bearer tokens:
plain `http` is used only because the service never leaves `127.0.0.1`.

## Choices made here

- Retried: no complete answer, 429, 502, 503 and 504, up to 3 attempts. Not
  retried: 500 (the `openai` SDK does retry it) and every other error status.
- Each wait lasts at most 5 seconds: a `Retry-After` above that stops at once.
  The limit is per wait, not in total. Three attempts have two waits, so up to
  10 seconds of waiting alone, plus the time of each attempt. Only seconds are
  read, not dates.
- An answer cut short is a network failure: RFC 9112, section 8, calls it an
  incomplete message, so there is no whole content to check.

## Results (2026-12-22, reasoning off)

`1-failures.py`: 24 of 24 cases as expected. `2-contract.py`: 5 of 5.

`3-tool.py`, 16 calls, US$ 0.001086: on both models, the four questions came out
as expected (evidence written by the model, February 30 sent back to it and a new
date asked of the user, fixed messages for 404 and 503). In the comparison, none
of the 4 answers stated anything about the room beyond the error, by the code and
by hand review. The fixed message was not more correct in this test; it saves one
call per failure and its text is always the same.
