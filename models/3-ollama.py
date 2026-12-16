"""Ollama, on your computer: one answer, streaming, one tool call and the tokens used."""

import json
from datetime import date

from ollama import Client

client = Client()  # http://localhost:11434, no key
MODEL = "qwen3.5:4b"
SYSTEM = "You are a hotel booking assistant. Answer in one short sentence."
TOOL_RULE = "Never count nights yourself: use the count_nights tool."
responses = []  # one per call, to add up the tokens at the end

# 1. One answer: the system prompt is the first message
messages = [
    {"role": "system", "content": SYSTEM},
    {"role": "user", "content": "What is the difference between a twin room and a double room?"},
]
response = client.chat(model=MODEL, messages=messages, think=False)
responses.append(response)
print("Answer:", response.message.content)

# 2. Streaming: the same request, printed as the text arrives
print("Stream: ", end="")
for chunk in client.chat(model=MODEL, messages=messages, think=False, stream=True):
    print(chunk.message.content, end="", flush=True)
print()
responses.append(chunk)  # the last chunk has the token counts


# 3. One tool call: a plain function, its definition, and two calls to the model
def count_nights(check_in: str, check_out: str) -> dict:
    return {"nights": (date.fromisoformat(check_out) - date.fromisoformat(check_in)).days}


parameters = {
    "type": "object",
    "properties": {
        "check_in": {"type": "string", "description": "YYYY-MM-DD"},
        "check_out": {"type": "string", "description": "YYYY-MM-DD"},
    },
    "required": ["check_in", "check_out"],
}
description = "Count the nights between check-in and check-out."
tools = [
    {
        "type": "function",
        "function": {"name": "count_nights", "description": description, "parameters": parameters},
    }
]
messages = [
    {"role": "system", "content": f"{SYSTEM} {TOOL_RULE}"},
    {"role": "user", "content": "I check in on 2026-12-18 and check out on 2027-03-05. How many nights is that?"},
]
response = client.chat(model=MODEL, messages=messages, tools=tools, think=False)
responses.append(response)
if not response.message.tool_calls:
    raise SystemExit("The model did not ask for the tool. Run the script again.")
messages.append(response.message)
for call in response.message.tool_calls:
    result = count_nights(**call.function.arguments)  # the arguments arrive as a dict
    print("Tool call:", call.function.name, call.function.arguments, "->", result)
    messages.append({"role": "tool", "tool_name": call.function.name, "content": json.dumps(result)})
final = client.chat(model=MODEL, messages=messages, tools=tools, think=False)
responses.append(final)
print("Answer with the tool:", final.message.content)

# 4. Tokens: the sum of the four calls
tokens_in = sum(r.prompt_eval_count for r in responses)
tokens_out = sum(r.eval_count for r in responses)
print(f"Tokens in the {len(responses)} calls: {tokens_in} in, {tokens_out} out")
