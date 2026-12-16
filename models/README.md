# The same task in three SDKs

One small task written with each provider's own SDK: OpenAI (Responses API),
Anthropic (Messages API) and Ollama (a model on your computer). The site's notes
use the Chat Completions format through OpenRouter; this folder shows what changes
when you call each provider directly.

**This compares SDKs, not models.** The three models differ in size and price, and
one task this small says nothing about their quality.

| File | What it shows |
|---|---|
| `1-openai.py` | The task with the `openai` SDK, on `gpt-6-luna`. |
| `2-anthropic.py` | The task with the `anthropic` SDK, on `claude-haiku-5-5`. |
| `3-ollama.py` | The task with the `ollama` SDK, on `qwen3.5:4b`, with no key and no API cost. |

The scripts have the same four steps, in the same order, with the same prompts and
the same tool, so you can read them side by side:

1. One answer: a system prompt and a question.
2. Streaming: the same request, printed as the text arrives.
3. One tool call: the model asks for `count_nights`, the code runs it and the model
   answers with the result.
4. Tokens: the sum of the four calls.

The system prompt of step 3 says "Never count nights yourself: use the count_nights
tool." because, without that rule, the local model often guessed the number instead
of calling the tool (6 of 10 test calls). If the model still doesn't ask for the
tool, the script stops and says so.

Reasoning is off in the three scripts, and the three models allow it.

## What changes between the SDKs

| | OpenAI | Anthropic | Ollama |
|---|---|---|---|
| Key | `OPENAI_API_KEY` | `ANTHROPIC_API_KEY` | [none for the local API](https://docs.ollama.com/api/authentication) |
| System prompt | [`instructions`](https://developers.openai.com/api/docs/guides/text) | [`system`](https://platform.claude.com/docs/en/api/messages/create) | [first message, with role `system`](https://docs.ollama.com/api/chat) |
| Output limit | not sent | [`max_tokens`, required](https://platform.claude.com/docs/en/api/messages/create) | not sent |
| Reasoning off | [`reasoning={"effort": "none"}`](https://developers.openai.com/api/docs/models/gpt-6-luna) | [`thinking={"type": "disabled"}`](https://platform.claude.com/docs/en/build-with-claude/thinking) | [`think=False`](https://docs.ollama.com/capabilities/thinking) |
| Streaming | [typed events; the text is in `response.output_text.delta`](https://developers.openai.com/api/docs/guides/streaming-responses) | [`messages.stream()`, with the text in `text_stream`](https://platform.claude.com/docs/en/build-with-claude/streaming) | [chunks, with the text in `message.content`](https://docs.ollama.com/capabilities/streaming) |
| Tool definition | [`name` and `parameters` at the top level](https://developers.openai.com/api/docs/guides/function-calling) | [`name` and `input_schema`](https://platform.claude.com/docs/en/agents-and-tools/tool-use/handle-tool-calls) | [`name` and `parameters` inside `function`](https://docs.ollama.com/capabilities/tool-calling) |
| Tool arguments | [a JSON string](https://developers.openai.com/api/docs/guides/function-calling) | [an object](https://platform.claude.com/docs/en/agents-and-tools/tool-use/handle-tool-calls) | [an object](https://docs.ollama.com/capabilities/tool-calling) |
| Tool result | [a `function_call_output` item, linked by `call_id`](https://developers.openai.com/api/docs/guides/function-calling) | [a `tool_result` block in a user message, linked by `tool_use_id`](https://platform.claude.com/docs/en/agents-and-tools/tool-use/handle-tool-calls) | [a message with role `tool` and `tool_name`](https://docs.ollama.com/capabilities/tool-calling) |
| Token counts | `usage.input_tokens`, `usage.output_tokens` | `usage.input_tokens`, `usage.output_tokens` | [`prompt_eval_count`, `eval_count`](https://docs.ollama.com/api/usage) |

## Run

```bash
cd models/
cp .env.example .env            # add your OpenAI and Anthropic keys
uv run --with-requirements requirements.txt 1-openai.py
uv run --with-requirements requirements.txt 2-anthropic.py
```

`3-ollama.py` needs no key, only [Ollama](https://ollama.com/download) running and
the model (a 4 GB download):

```bash
ollama pull qwen3.5:4b
uv run --with-requirements requirements.txt 3-ollama.py
```

## Published run

2026-12-16, Python 3.12, each script run 10 times. In every run the model asked for
the tool and answered 77 nights.

| Script | Model | SDK version | Tokens in | Tokens out | Cost per run |
|---|---|---|---|---|---|
| `1-openai.py` | `gpt-6-luna` | `openai` 3.71.0 | 366 | 95 to 105 | about US$ 0.0001 |
| `2-anthropic.py` | `claude-haiku-5-5` | `anthropic` 2.22.0 | 1,174 | 151 to 174 | about US$ 0.0002 |
| `3-ollama.py` | `qwen3.5:4b` | `ollama` 0.6.5 (Ollama 0.40.22) | 902 | 107 to 114 | none |

The same prompts give different token counts because each provider splits text and
formats the tool in its own way, so the counts don't compare the models either. The
cost uses the price on that date, US$ 0.10 per million input tokens and US$ 0.50 per
million output tokens for both paid models
([OpenAI](https://developers.openai.com/api/docs/pricing),
[Anthropic](https://platform.claude.com/docs/en/about-claude/pricing)).

One run of `2-anthropic.py`:

```
Answer: A twin room has two separate single beds, while a double room has one larger bed meant for two people.
Stream: A twin room has two separate single beds, while a double room has one larger bed meant for two people.
Tool call: count_nights {'check_in': '2026-12-18', 'check_out': '2027-03-05'} -> {'nights': 77}
Answer with the tool: Your stay from 2026-12-18 to 2027-03-05 is 77 nights.
Tokens in the 4 calls: 1174 in, 174 out
```
