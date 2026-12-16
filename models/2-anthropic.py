"""Anthropic, Messages API: one answer, streaming, one tool call and the tokens used."""

import json
from datetime import date

from anthropic import Anthropic
from dotenv import load_dotenv

load_dotenv()
client = Anthropic()  # reads ANTHROPIC_API_KEY
MODEL = "claude-haiku-5-5"
MAX_TOKENS = 1000  # required by this API
NO_THINKING = {"type": "disabled"}
SYSTEM = "You are a hotel booking assistant. Answer in one short sentence."
TOOL_RULE = "Never count nights yourself: use the count_nights tool."
responses = []  # one per call, to add up the tokens at the end

# 1. One answer: the system prompt goes in `system`
messages = [{"role": "user", "content": "What is the difference between a twin room and a double room?"}]
response = client.messages.create(
    model=MODEL, max_tokens=MAX_TOKENS, system=SYSTEM, messages=messages, thinking=NO_THINKING
)
responses.append(response)
print("Answer:", response.content[0].text)

# 2. Streaming: the same request, printed as the text arrives
print("Stream: ", end="")
with client.messages.stream(
    model=MODEL, max_tokens=MAX_TOKENS, system=SYSTEM, messages=messages, thinking=NO_THINKING
) as stream:
    for text in stream.text_stream:
        print(text, end="", flush=True)
    responses.append(stream.get_final_message())  # the final message has the token counts
print()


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
tools = [{"name": "count_nights", "description": description, "input_schema": parameters}]
question = "I check in on 2026-12-18 and check out on 2027-03-05. How many nights is that?"
messages = [{"role": "user", "content": question}]
system = f"{SYSTEM} {TOOL_RULE}"
response = client.messages.create(
    model=MODEL, max_tokens=MAX_TOKENS, system=system, messages=messages, tools=tools, thinking=NO_THINKING
)
responses.append(response)
tool_calls = [block for block in response.content if block.type == "tool_use"]
if not tool_calls:
    raise SystemExit("The model did not ask for the tool. Run the script again.")
messages.append({"role": "assistant", "content": response.content})
results = []
for call in tool_calls:
    result = count_nights(**call.input)  # the arguments arrive as a dict
    print("Tool call:", call.name, call.input, "->", result)
    results.append({"type": "tool_result", "tool_use_id": call.id, "content": json.dumps(result)})
messages.append({"role": "user", "content": results})  # all the results in one user message
final = client.messages.create(
    model=MODEL, max_tokens=MAX_TOKENS, system=system, messages=messages, tools=tools, thinking=NO_THINKING
)
responses.append(final)
print("Answer with the tool:", final.content[0].text)

# 4. Tokens: the sum of the four calls
tokens_in = sum(r.usage.input_tokens for r in responses)
tokens_out = sum(r.usage.output_tokens for r in responses)
print(f"Tokens in the {len(responses)} calls: {tokens_in} in, {tokens_out} out")
