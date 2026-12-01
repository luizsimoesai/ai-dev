"""Context, memory and state: the code builds each request from what it keeps, instead of the whole chat."""

import json
import os
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

from trips import TRIP_1_FIRST_MESSAGE, TRIP_1_TURNS, TRIP_2_FIRST_MESSAGE, TRIP_2_TURN  # fictional trips (data only)

load_dotenv()
client = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=os.environ["OPENROUTER_API_KEY"])
MODEL = "anthropic/claude-haiku-5.5"
NO_REASONING = {"reasoning": {"enabled": False}}  # set explicitly, never the provider default
MEMORY_FILE = Path("memory.json")  # memory: outlives the conversation


def ask(content: str, name: str, properties: dict) -> dict:
    schema = {"type": "object", "properties": properties, "required": list(properties), "additionalProperties": False}
    response = client.chat.completions.create(
        model=MODEL,
        messages=[{"role": "user", "content": content}],  # context: only what the code put in this request
        response_format={"type": "json_schema", "json_schema": {"name": name, "strict": True, "schema": schema}},
        extra_body={**NO_REASONING, "provider": {"require_parameters": True}},  # only providers that honor the schema
    )
    print(f"  ({response.usage.prompt_tokens} input tokens)")
    return json.loads(response.choices[0].message.content)


# 1. Start a trip: the model sorts the first message; the code writes memory to a file and starts the state
def start_trip(message: str) -> dict:
    kinds = {"type": "string", "enum": ["memory", "state", "neither"]}
    sentence = {
        "type": "object",
        "properties": {"text": {"type": "string"}, "kind": kinds},
        "required": ["text", "kind"],
        "additionalProperties": False,
    }
    out = ask(
        "Split this message into sentences. Mark each one memory (a preference that lasts beyond this trip), "
        f"state (true only for this trip) or neither. Also give this trip's budget.\n\nMessage: {message}",
        "first_message",
        {"sentences": {"type": "array", "items": sentence}, "budget_usd": {"type": "number"}},
    )
    print("  sorted:", [(s["kind"], s["text"]) for s in out["sentences"]])
    memory = json.loads(MEMORY_FILE.read_text()) if MEMORY_FILE.exists() else []
    memory += [s["text"] for s in out["sentences"] if s["kind"] == "memory" and s["text"] not in memory]
    MEMORY_FILE.write_text(json.dumps(memory))
    return {"budget_left": out["budget_usd"], "booked": [], "early_flight_ok_this_leg": False}  # state: this trip only


# 2. Each turn: the code assembles the request from memory, state and the turn, then checks the choice
def book(turn: dict, state: dict) -> None:
    state["early_flight_ok_this_leg"] = turn.get("early_ok", False)  # an exception for this turn: state, never memory
    memory = json.loads(MEMORY_FILE.read_text())
    choice = ask(
        f"Memory: {json.dumps(memory)}\nState of this trip: {json.dumps(state)}\n"
        f"Options: {json.dumps(turn['options'])}\nRequest: {turn['message']}\n"
        "Choose one flight that respects the memory and the state, or '' if none fits.",
        "choice",
        {"flight": {"type": "string"}, "reason": {"type": "string"}},
    )
    flight = next((f for f in turn["options"] if f["flight"] == choice["flight"]), None)
    ok = (
        flight
        and (flight["departs"] >= "08:00" or state["early_flight_ok_this_leg"])
        and flight["price_usd"] <= state["budget_left"]
    )
    if ok:  # the code, not the model, books and keeps the budget
        state["booked"].append(f"{turn['leg']} {flight['flight']}")
        state["budget_left"] -= flight["price_usd"]
    print(f"  {turn['leg']}: {choice['flight'] or 'none'} -> {'booked' if ok else 'refused'}; {choice['reason']}")


# 3. Trip 1: memory from the first message, the state through four legs
MEMORY_FILE.unlink(missing_ok=True)  # start the demo with no memory
print("Trip 1, first message")
state = start_trip(TRIP_1_FIRST_MESSAGE)
for turn in TRIP_1_TURNS:
    book(turn, state)
print("Trip 1 state:", state)

# 4. A new conversation: the memory is loaded from the file, the state starts from zero
print("\nTrip 2, first message")
state = start_trip(TRIP_2_FIRST_MESSAGE)
book(TRIP_2_TURN, state)
print("Trip 2 state:", state, "\nMemory file:", MEMORY_FILE.read_text())
