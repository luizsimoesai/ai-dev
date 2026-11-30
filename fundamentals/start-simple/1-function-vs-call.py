"""Start simple: the same request answered by a function (plain code) and by one LLM call."""

import json
import math
import os

from dotenv import load_dotenv
from openai import OpenAI

from recipe import RECIPE  # the fictional pancake recipe, for 4 people (data only)

load_dotenv()
client = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=os.environ["OPENROUTER_API_KEY"])
MODEL = "anthropic/claude-haiku-5.5"
NO_REASONING = {"reasoning": {"enabled": False}}  # set explicitly, never the provider default


# 1. The function: multiply every quantity, then apply the app's rule (eggs are counted whole, rounded up)
def scale(recipe: dict, servings: int) -> list[dict]:
    factor = servings / recipe["servings"]
    ingredients = []
    for item in recipe["ingredients"]:
        quantity = item["quantity"] * factor
        if item["unit"] == "whole":
            quantity = math.ceil(quantity)  # 4.5 eggs -> 5 eggs
        ingredients.append({**item, "quantity": round(quantity, 2)})
    return ingredients


# 2. The same request to the model: the recipe as JSON, with no word about the rule for eggs
system = (
    "You adjust recipes. Keep each ingredient's name and unit exactly as given. Reply with the adjusted ingredients."
)
messages = [
    {"role": "system", "content": system},
    {"role": "user", "content": f"Recipe: {json.dumps(RECIPE)}\n\nAdjust the pancake recipe for 6 people."},
]
ingredient = {
    "type": "object",
    "properties": {"name": {"type": "string"}, "quantity": {"type": "number"}, "unit": {"type": "string"}},
    "required": ["name", "quantity", "unit"],
    "additionalProperties": False,  # strict: every object lists all its fields and allows no others
}
schema = {
    "type": "object",
    "properties": {"ingredients": {"type": "array", "items": ingredient}},
    "required": ["ingredients"],
    "additionalProperties": False,
}

# 3. One call: the model does the arithmetic, and its reply follows the schema
response = client.chat.completions.create(
    model=MODEL,
    messages=messages,
    response_format={"type": "json_schema", "json_schema": {"name": "recipe", "strict": True, "schema": schema}},
    extra_body={**NO_REASONING, "provider": {"require_parameters": True}},  # only providers that honor the schema
)
from_model = json.loads(response.choices[0].message.content)["ingredients"]

# 4. Side by side
print("Function:", {i["name"]: i["quantity"] for i in scale(RECIPE, 6)})
print("Model:   ", {i["name"]: i["quantity"] for i in from_model})
