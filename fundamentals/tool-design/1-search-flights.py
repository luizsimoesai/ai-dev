"""Tool design: one tool designed for the model, search_flights, and the two calls of a request that uses it."""

import json
import os

from dotenv import load_dotenv
from openai import OpenAI

from flights import CITIES, FLIGHTS  # the fictional flight schedule (data only)

load_dotenv()
client = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=os.environ["OPENROUTER_API_KEY"])
MODEL = "anthropic/claude-haiku-5.5"
NO_REASONING = {"reasoning": {"enabled": False}}  # set explicitly, never the provider default


# 1. The tool, designed for the model
def search_flights(origin_city: str, destination_city: str, date: str, max_price_usd: int | None = None) -> dict:
    for city in (origin_city, destination_city):
        if city not in CITIES:  # an error that says what to do: it lists the cities served
            return {"error": f"{city} is not served. Cities served: {', '.join(sorted(CITIES))}."}
    origins, destinations = CITIES[origin_city], CITIES[destination_city]  # a city resolved to all its airports
    found = [f for f in FLIGHTS if f["date"] == date and f["from"] in origins and f["to"] in destinations]
    fits = [f for f in found if max_price_usd is None or f["price_usd"] <= max_price_usd]  # the budget filter
    cheapest = sorted(fits, key=lambda f: f["price_usd"])[:5]  # at most 5 results, the cheapest first
    return {  # prices in US dollars, as the user talks about them
        "flights": [
            {"flight": f["number"], "to": f["to"], "departs": f["departs"], "price_usd": f["price_usd"]}
            for f in cheapest
        ]
    }


# 2. Its definition: what the model reads to decide when and how to use it
tools = [
    {
        "type": "function",
        "function": {
            "name": "search_flights",
            "description": (
                "Search one-way flights between two cities on one date. Read-only: it never books. "
                "Use city names, such as Paris; a city with more than one airport is searched in all of them. "
                "Returns up to 5 flights sorted by price, each with flight number, arrival airport, departure time "
                "and price in US dollars. If max_price_usd is set, only flights at or under it are returned."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "origin_city": {"type": "string", "description": "City name, for example Lisbon."},
                    "destination_city": {"type": "string", "description": "City name, for example Paris."},
                    "date": {"type": "string", "description": "Departure date, YYYY-MM-DD."},
                    "max_price_usd": {"type": "integer", "description": "Optional budget per ticket, in US dollars."},
                },
                "required": ["origin_city", "destination_city", "date"],
                "additionalProperties": False,
            },
        },
    }
]
system = (
    "You are a travel assistant. You search flights with the tools; you never book. "
    "Prices are in US dollars. Only mention flights that the tools returned. "
    "Answer in two or three sentences."
)
messages = [
    {"role": "system", "content": system},
    {"role": "user", "content": "Find me a one-way flight from Lisbon to Paris on 2026-12-12 for at most 150 dollars."},
]

# 3. First call: the model asks for the tool, with the arguments it chose
response = client.chat.completions.create(model=MODEL, messages=messages, tools=tools, extra_body=NO_REASONING)
message = response.choices[0].message
tool_call = message.tool_calls[0]
print("The model asks for:", tool_call.function.name, tool_call.function.arguments)

# 4. Your code runs the tool and sends the result back, with the same id
result = search_flights(**json.loads(tool_call.function.arguments))
print("The tool returns:", result)
messages += [message, {"role": "tool", "tool_call_id": tool_call.id, "content": json.dumps(result)}]

# 5. Second call: the model answers from what the tool returned
final = client.chat.completions.create(model=MODEL, messages=messages, tools=tools, extra_body=NO_REASONING)
print("Answer:", final.choices[0].message.content)
