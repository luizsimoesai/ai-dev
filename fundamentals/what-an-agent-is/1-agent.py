"""What an agent is: a loop that perceives, decides, acts and observes, until it can answer."""

import json
import os

from dotenv import load_dotenv
from openai import OpenAI

from trip import CITY_AIRPORTS, FLIGHTS  # the fictional flights, Lisbon to Rome (data only)

load_dotenv()
client = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=os.environ["OPENROUTER_API_KEY"])
MODEL = "anthropic/claude-haiku-5.5"
NO_REASONING = {"reasoning": {"enabled": False}}  # set explicitly, never the provider default


# 1. The tool: search the flights of one day, by airport or city code (read-only, it never books)
def search_flights(origin: str, destination: str, date: str) -> list[dict]:
    return [
        {"flight": f, "from": o, "to": d, "departs": t, "price_usd": p}
        for o in CITY_AIRPORTS.get(origin, [origin])  # a city code, such as ROM, covers all of its airports
        for d in CITY_AIRPORTS.get(destination, [destination])
        for f, t, p in FLIGHTS.get((o, d, date), [])
    ]


# 2. The actions the model can propose, one per step, as JSON with a strict schema
schema = {
    "type": "object",
    "properties": {
        "action": {"type": "string", "enum": ["search_flights", "answer"]},
        "origin": {"type": "string"},
        "destination": {"type": "string"},
        "date": {"type": "string"},
        "text": {"type": "string"},
    },
    "required": ["action", "origin", "destination", "date", "text"],  # strict: all fields, unused ones empty
    "additionalProperties": False,
}
system = """You are a travel agent that finds flights. You work in steps. At each step, reply with one JSON action:
- search_flights: fill origin and destination with IATA airport codes and date as YYYY-MM-DD.
- answer: your final answer to the user in text, at most 3 sentences.
Leave the fields you don't use empty. Recommend only flights you saw in an observation."""

# 3. Perceive: the request is the first thing in the agent's memory (the messages)
request = (
    "Find me a one-way flight from Lisbon to Rome on 2026-12-12 for at most 150 dollars. "
    "I can fly one day earlier or later if needed."
)
messages = [{"role": "system", "content": system}, {"role": "user", "content": request}]
response_format = {"type": "json_schema", "json_schema": {"name": "action", "strict": True, "schema": schema}}

for step in range(1, 6):  # at most 5 steps
    # 4. Decide: the model reads everything so far and proposes one action
    response = client.chat.completions.create(
        model=MODEL,
        messages=messages,
        response_format=response_format,
        extra_body={**NO_REASONING, "provider": {"require_parameters": True}},  # only providers that honor the schema
    )
    reply = response.choices[0].message.content
    action = json.loads(reply)
    if action["action"] == "answer":
        print(f"Step {step}, answer: {action['text']}")
        break
    # 5. Act: your code runs the search the model asked for
    result = search_flights(action["origin"], action["destination"], action["date"])
    print(f"Step {step}, search_flights({action['origin']}, {action['destination']}, {action['date']}): {result}")
    # 6. Observe: the result goes back into memory, and the loop decides again
    messages.append({"role": "assistant", "content": reply})
    messages.append({"role": "user", "content": f"Observation: {json.dumps(result)}"})
