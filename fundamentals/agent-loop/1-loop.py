"""The agent loop: think, act, observe, until the code stops it, with a reason."""

import json
import os

from dotenv import load_dotenv
from openai import OpenAI

from statement import CATEGORIES, TRANSACTIONS  # the fictional bank statement (data only)

load_dotenv()
client = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=os.environ["OPENROUTER_API_KEY"])
MODEL = "anthropic/claude-haiku-5.5"
NO_REASONING = {"reasoning": {"enabled": False}}  # set explicitly, never the provider default
MAX_STEPS = 6  # LLM calls per request, at most


# 1. The read tool: total, count and largest charge of one category between two dates
def search_transactions(category: str, start_date: str, end_date: str) -> dict:
    rows = [t for t in TRANSACTIONS if t["category"] == category and start_date <= t["date"] <= end_date]
    largest = min(rows, key=lambda t: float(t["amount"]), default=None)
    return {"total": round(sum(float(t["amount"]) for t in rows), 2), "count": len(rows), "largest": largest}


# 2. The tools the model can ask for; flag_transaction writes, so the code never runs it inside the loop
def tool(name: str, description: str, properties: dict) -> dict:
    parameters = {"type": "object", "properties": properties, "required": list(properties)}
    return {"type": "function", "function": {"name": name, "description": description, "parameters": parameters}}


day = {"type": "string", "description": "YYYY-MM-DD"}
tools = [
    tool(
        "search_transactions",
        "Total, count and largest charge of one category between two dates, inclusive.",
        {"category": {"type": "string", "enum": CATEGORIES}, "start_date": day, "end_date": day},
    ),
    tool(
        "flag_transaction",
        "Propose flagging one transaction for review, by its id. Calling it only proposes the flag: "
        "the program then asks the user to approve it.",
        {"id": {"type": "string"}, "reason": {"type": "string"}},
    ),
]
system = (
    "You answer questions about the user's bank statement (US dollars, negative is money out). "
    "Use the tools for every number. Before each tool call, write one line starting with 'Thought:' saying why."
)
request = (
    "My restaurant spending feels high. Find the month from August to October 2026 when I spent the most "
    "on restaurants, and flag the largest restaurant charge of that month for review."
)
messages = [{"role": "system", "content": system}, {"role": "user", "content": request}]

# 3. The loop: the model proposes, the code decides what runs and when to stop
stop_reason, proposed = "max_steps", None  # if nothing else stops it, the limit does
for step in range(1, MAX_STEPS + 1):
    response = client.chat.completions.create(model=MODEL, messages=messages, tools=tools, extra_body=NO_REASONING)
    message = response.choices[0].message
    if not message.tool_calls:  # think: no tool asked for, so this is the final answer
        stop_reason = "answer"
        break
    print(f"Step {step}, content: {message.content!r}")
    messages.append(message)
    for call in message.tool_calls:  # act: the code runs the reads; a write is only recorded
        args = json.loads(call.function.arguments)
        if call.function.name == "flag_transaction":
            proposed = {"tool": call.function.name, "args": args}
            continue
        result = search_transactions(**args)
        print(f"  search_transactions({args}) -> total {result['total']}, count {result['count']}")
        messages.append({"role": "tool", "tool_call_id": call.id, "content": json.dumps(result)})  # observe
    if proposed:
        stop_reason = "needs_approval"
        break

# 4. Stop: the reason is data the program acts on; approving a write is decided outside the loop
print("Stop reason:", stop_reason)
if stop_reason == "answer":
    print("Answer:", message.content)
elif stop_reason == "needs_approval":
    print("Proposed, not run:", proposed)
