"""Orchestrator-workers: an LLM plans the subtasks, the code checks the plan, workers cook at the same time."""

import asyncio
import json
import os

from dotenv import load_dotenv
from openai import AsyncOpenAI, OpenAI

from menus import REQUESTS  # the meal requests and their constraints, as a form would give them (data only)

load_dotenv()
client = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=os.environ["OPENROUTER_API_KEY"])
async_client = AsyncOpenAI(base_url="https://openrouter.ai/api/v1", api_key=os.environ["OPENROUTER_API_KEY"])
MODEL = "anthropic/claude-haiku-5.5"
STRICT = {"reasoning": {"enabled": False}, "provider": {"require_parameters": True}}  # reasoning off, set explicitly
ALLERGENS = ["tree_nuts", "peanuts", "dairy", "eggs", "shellfish"]
DIETS = ["none", "vegetarian", "gluten_free"]
need = REQUESTS["weeknights"]


def obj(properties: dict) -> dict:  # a JSON object whose fields are all required, and nothing else
    return {"type": "object", "properties": properties, "required": list(properties), "additionalProperties": False}


def strict(name: str, schema: dict) -> dict:  # the response format for a strict JSON schema
    return {"type": "json_schema", "json_schema": {"name": name, "strict": True, "schema": schema}}


# 1. The orchestrator plans the subtasks, one per dish, and copies the request's constraints into each one
subtask = obj(
    {
        "task": {"type": "string"},
        "allergies": {"type": "array", "items": {"type": "string", "enum": ALLERGENS}},
        "diet": {"type": "string", "enum": DIETS},
        "max_minutes": {"type": "integer"},
    }
)
plan_prompt = (
    "You plan meals. Split the request into subtasks, one per dish, for cooks who each see only their own subtask. "
    "Copy into every subtask the request's allergies, diet and time limit (max_minutes, 0 if there is none)."
)
response = client.chat.completions.create(
    model=MODEL,
    messages=[{"role": "system", "content": plan_prompt}, {"role": "user", "content": need["text"]}],
    response_format=strict("plan", obj({"subtasks": {"type": "array", "items": subtask}})),
    extra_body=STRICT,
)
subtasks = json.loads(response.choices[0].message.content)["subtasks"]

# 2. The gate, in code: every subtask must carry the request's allergies, diet and time limit
lost = [
    s["task"]
    for s in subtasks
    if not set(need["allergies"]) <= set(s["allergies"])
    or s["diet"] != need["diet"]
    or not 0 < s["max_minutes"] <= need["max_minutes"]
]
print(f"Plan: {len(subtasks)} subtasks, {len(lost)} lost a constraint")
if lost:
    raise SystemExit(f"Stopped at the gate, before any worker: {lost}")

# 3. The workers, at the same time: each one cooks its own subtask and sees nothing else
dish = obj(
    {
        "dish": {"type": "string"},
        "ingredients": {"type": "array", "items": {"type": "string"}},
        "minutes": {"type": "integer"},
    }
)
cook_prompt = (
    "You are a cook. Write one dish for this subtask, within its allergies, diet and time limit "
    "(max_minutes 0 means no limit). List every ingredient."
)


async def cook(s: dict) -> dict:
    response = await async_client.chat.completions.create(
        model=MODEL,
        messages=[{"role": "system", "content": cook_prompt}, {"role": "user", "content": json.dumps(s)}],
        response_format=strict("dish", dish),
        extra_body=STRICT,
    )
    return json.loads(response.choices[0].message.content)


async def cook_all() -> list:
    return await asyncio.gather(*(cook(s) for s in subtasks))


dishes = asyncio.run(cook_all())

# 4. The synthesis: the code puts the menu together from the workers' dishes, and an LLM only writes a note
menu = "\n".join(f"{s['task']}: {d['dish']} ({d['minutes']} min)" for s, d in zip(subtasks, dishes, strict=True))
note_prompt = "Write a two-sentence note for the family about this menu. Don't add, drop or change any dish or time."
response = client.chat.completions.create(
    model=MODEL,
    messages=[{"role": "system", "content": note_prompt}, {"role": "user", "content": menu}],
    extra_body=STRICT,
)
print(f"\n{menu}\n\n{response.choices[0].message.content}")
