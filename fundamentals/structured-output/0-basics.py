"""Structured output in one call: a JSON Schema in, JSON that code can use out."""

import json
import os

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()
client = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=os.environ["OPENROUTER_API_KEY"])
MODEL = "anthropic/claude-haiku-5.5"
NO_REASONING = {"reasoning": {"enabled": False}}  # set explicitly, never the provider default

# 1. The input: a statement excerpt as plain text (made-up, in US dollars)
STATEMENT = """ACCOUNT STATEMENT  2026-08-04 to 2026-08-06
Aug 04   FRESHMART #212                    -64.29
Aug 04   METRO TRANSIT                      -2.75
Aug 05   ACME CORP PAYROLL              +3,250.00
Aug 06   FRESHMART #212                    -94.55"""

# 2. The schema: the shape the answer must have
SCHEMA = {
    "type": "object",
    "properties": {
        "transactions": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "date": {"type": "string", "description": "YYYY-MM-DD"},
                    "description": {"type": "string"},
                    "amount": {"type": "number", "description": "negative for money out"},
                    "category": {"type": "string", "enum": ["groceries", "income", "transport", "other"]},
                },
                "required": ["date", "description", "amount", "category"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["transactions"],
    "additionalProperties": False,
}

# 3. The call: the schema goes in response_format, with strict on
response = client.chat.completions.create(
    model=MODEL,
    messages=[{"role": "user", "content": f"Extract every transaction from this bank statement:\n\n{STATEMENT}"}],
    response_format={"type": "json_schema", "json_schema": {"name": "transactions", "strict": True, "schema": SCHEMA}},
    extra_body={**NO_REASONING, "provider": {"require_parameters": True}},  # only providers that support it
)

# 4. The answer is still text: a string that holds JSON
text = response.choices[0].message.content
print(type(text).__name__, text)

# 5. One line turns it into Python data
data = json.loads(text)
print(type(data).__name__, data["transactions"][0])

# 6. Now code can use the fields, with no reading or guessing
spent = sum(t["amount"] for t in data["transactions"] if t["amount"] < 0)
print("Transactions:", len(data["transactions"]), "| Money out:", round(spent, 2))
