"""Anatomy of a tool call: the model asks, your code runs the tool, the model answers."""

import json
import os

from dotenv import load_dotenv
from openai import OpenAI

from toolkit import CATEGORIES, TRANSACTIONS  # the fictional bank statement (data only)

load_dotenv()
client = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=os.environ["OPENROUTER_API_KEY"])
MODEL = "anthropic/claude-haiku-5.5"
NO_REASONING = {"reasoning": {"enabled": False}}  # set explicitly, never the provider default


# 1. The tool: a plain Python function
def sum_transactions(category: str, start_date: str, end_date: str) -> dict:
    rows = [t for t in TRANSACTIONS if t["category"] == category and start_date <= t["date"] <= end_date]
    return {"total": round(sum(float(t["amount"]) for t in rows), 2), "count": len(rows)}


# 2. Its definition, sent to the model with the question
tools = [
    {
        "type": "function",
        "function": {
            "name": "sum_transactions",
            "description": "Add up the transactions of one category between two dates, inclusive.",
            "parameters": {
                "type": "object",
                "properties": {
                    "category": {"type": "string", "enum": CATEGORIES},
                    "start_date": {"type": "string", "description": "YYYY-MM-DD"},
                    "end_date": {"type": "string", "description": "YYYY-MM-DD"},
                },
                "required": ["category", "start_date", "end_date"],
            },
        },
    }
]
messages = [{"role": "user", "content": "How much did I spend on restaurants in September 2026?"}]

# 3. First call: the model does not answer; it asks for the tool
response = client.chat.completions.create(model=MODEL, messages=messages, tools=tools, extra_body=NO_REASONING)
message = response.choices[0].message
tool_call = message.tool_calls[0]
print("The model asks for:", tool_call.function.name, tool_call.function.arguments)

# 4. Your code runs the tool (the arguments arrive as a JSON string)
result = sum_transactions(**json.loads(tool_call.function.arguments))
print("The tool returns:", result)

# 5. Send the result back, linked by the same id
messages.append(message)
messages.append({"role": "tool", "tool_call_id": tool_call.id, "content": json.dumps(result)})

# 6. Second call: now the model answers, using the result
final = client.chat.completions.create(model=MODEL, messages=messages, tools=tools, extra_body=NO_REASONING)
print("Answer:", final.choices[0].message.content)
