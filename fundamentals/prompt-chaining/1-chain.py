"""Prompt chaining: extract the points with quotes, check the quotes in code, then write from the kept points only."""

import json
import os
import re

from dotenv import load_dotenv
from openai import OpenAI

from chain import REPORT  # the fictional quarterly report of a library network (data only)

load_dotenv()
client = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=os.environ["OPENROUTER_API_KEY"])
MODEL = "anthropic/claude-haiku-5.5"
NO_REASONING = {"reasoning": {"enabled": False}}  # set explicitly, never the provider default
MIN_POINTS = 3  # the gate stops the chain if fewer supported points survive
system = (
    "You work for the board of a library network and you read its quarterly report. "
    "Use only facts stated in the report."
)

# 1. First call: the main points as JSON, each with a quote copied word for word from the report
point = {
    "type": "object",
    "properties": {"point": {"type": "string"}, "quote": {"type": "string"}},
    "required": ["point", "quote"],
    "additionalProperties": False,
}
schema = {
    "type": "object",
    "properties": {"points": {"type": "array", "items": point}},
    "required": ["points"],
    "additionalProperties": False,
}
extract = (
    "List the 6 to 8 main points of the report. For each point, copy the sentence or phrase "
    "from the report that supports it, word for word, as the quote."
)
response = client.chat.completions.create(
    model=MODEL,
    messages=[{"role": "system", "content": system}, {"role": "user", "content": f"{REPORT}\n\n{extract}"}],
    response_format={"type": "json_schema", "json_schema": {"name": "points", "strict": True, "schema": schema}},
    extra_body={**NO_REASONING, "provider": {"require_parameters": True}},  # only providers that honor the schema
)
points = json.loads(response.choices[0].message.content)["points"]


# 2. The gate, in code: keep the points whose quote is in the report (spaces, quotes and dashes made uniform)
def plain(text: str) -> str:
    for curly, straight in (("’", "'"), ("‘", "'"), ("“", '"'), ("”", '"'), ("–", "-"), ("—", "-")):
        text = text.replace(curly, straight)
    return re.sub(r"\s+", " ", text).strip()


kept = [p for p in points if p["quote"].strip() and plain(p["quote"]) in plain(REPORT)]
print(f"Call 1: {len(points)} points; the gate kept {len(kept)}")
for p in points:
    print("  kept   " if p in kept else "  DROPPED", p["point"])
    if p not in kept:
        print("    quote not in the report:", p["quote"])
if len(kept) < MIN_POINTS:
    raise SystemExit(f"Stopped at the gate: fewer than {MIN_POINTS} supported points")

# 3. Second call: the summary, written from the kept points only; the model doesn't see the report again
listing = "\n".join(f"- {p['point']}" for p in kept)
write = f"Write a summary of the report for the board in 4 to 6 sentences, using only these points:\n{listing}"
final = client.chat.completions.create(
    model=MODEL,
    messages=[{"role": "system", "content": system}, {"role": "user", "content": write}],
    extra_body=NO_REASONING,
)
print("\nSummary:", final.choices[0].message.content)
