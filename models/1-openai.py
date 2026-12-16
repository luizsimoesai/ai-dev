"""OpenAI, Responses API: one answer, streaming, one tool call and the tokens used."""

import json
from datetime import date

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()
client = OpenAI()  # reads OPENAI_API_KEY
MODEL = "gpt-6-luna"
NO_REASONING = {"effort": "none"}
SYSTEM = "You are a hotel booking assistant. Answer in one short sentence."
TOOL_RULE = "Never count nights yourself: use the count_nights tool."
responses = []  # one per call, to add up the tokens at the end

# 1. One answer: the system prompt goes in `instructions`
messages = [{"role": "user", "content": "What is the difference between a twin room and a double room?"}]
response = client.responses.create(model=MODEL, instructions=SYSTEM, input=messages, reasoning=NO_REASONING)
responses.append(response)
print("Answer:", response.output_text)

# 2. Streaming: the same request, printed as the text arrives
print("Stream: ", end="")
stream = client.responses.create(model=MODEL, instructions=SYSTEM, input=messages, reasoning=NO_REASONING, stream=True)
for event in stream:
    if event.type == "response.output_text.delta":
        print(event.delta, end="", flush=True)
    elif event.type == "response.completed":
        responses.append(event.response)  # the last event has the token counts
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
tools = [{"type": "function", "name": "count_nights", "description": description, "parameters": parameters}]
question = "I check in on 2026-12-18 and check out on 2027-03-05. How many nights is that?"
messages = [{"role": "user", "content": question}]
instructions = f"{SYSTEM} {TOOL_RULE}"
response = client.responses.create(
    model=MODEL, instructions=instructions, input=messages, tools=tools, reasoning=NO_REASONING
)
responses.append(response)
tool_calls = [item for item in response.output if item.type == "function_call"]
if not tool_calls:
    raise SystemExit("The model did not ask for the tool. Run the script again.")
messages += response.output
for call in tool_calls:
    arguments = json.loads(call.arguments)  # the arguments arrive as a JSON string
    result = count_nights(**arguments)
    print("Tool call:", call.name, arguments, "->", result)
    messages.append({"type": "function_call_output", "call_id": call.call_id, "output": json.dumps(result)})
final = client.responses.create(
    model=MODEL, instructions=instructions, input=messages, tools=tools, reasoning=NO_REASONING
)
responses.append(final)
print("Answer with the tool:", final.output_text)

# 4. Tokens: the sum of the four calls
tokens_in = sum(r.usage.input_tokens for r in responses)
tokens_out = sum(r.usage.output_tokens for r in responses)
print(f"Tokens in the {len(responses)} calls: {tokens_in} in, {tokens_out} out")
