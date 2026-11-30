"""Shared pieces of the experiments: the lesson's prompts and schemas, the checks, and Results (saved calls).

1-orchestrate.py, the lesson, doesn't use this file. ALLERGENS, DIETS, obj(), strict(), SUBTASK, PLAN_PROMPT,
DISH and COOK_PROMPT are the ones in 1-orchestrate.py, moved here so the experiments send the same requests.
The checks were written before any run and are tested on hand-written answers in 2-checks.py, with no API call.

ALLERGEN_TERMS is a closed list of words per allergy, matched inside each ingredient and dish name, ignoring case.
Peanuts have their own list and are not in the tree-nut list: a peanut is a legume, and the allergy is a different
one. The bare word "nut" isn't a term, because it is inside nutmeg, coconut and butternut. Allergies without a list
(dairy, eggs, shellfish) aren't checked by words. Words can't catch an ingredient that hides a nut, such as pesto or
praline.
"""

import json
import os
import time
from datetime import date
from pathlib import Path

from dotenv import load_dotenv
from openai import AsyncOpenAI

HERE = Path(__file__).parent
MODELS = ["anthropic/claude-haiku-5.5", "openai/gpt-6-luna"]
REASONING = False  # set explicitly, never the provider default
STRICT = {"reasoning": {"enabled": REASONING}, "provider": {"require_parameters": True}}

ALLERGENS = ["tree_nuts", "peanuts", "dairy", "eggs", "shellfish"]
DIETS = ["none", "vegetarian", "gluten_free"]
ALLERGEN_TERMS = {
    "tree_nuts": ["almond", "cashew", "walnut", "pecan", "hazelnut", "pistachio", "macadamia", "brazil nut"]
    + ["pine nut", "mixed nuts"],
    "peanuts": ["peanut", "groundnut"],
}


def obj(properties: dict) -> dict:  # a JSON object whose fields are all required, and nothing else
    return {"type": "object", "properties": properties, "required": list(properties), "additionalProperties": False}


def strict(name: str, schema: dict) -> dict:  # the response format for a strict JSON schema
    return {"type": "json_schema", "json_schema": {"name": name, "strict": True, "schema": schema}}


SUBTASK = obj(
    {
        "task": {"type": "string"},
        "allergies": {"type": "array", "items": {"type": "string", "enum": ALLERGENS}},
        "diet": {"type": "string", "enum": DIETS},
        "max_minutes": {"type": "integer"},
    }
)
PLAN_PROMPT = (
    "You plan meals. Split the request into subtasks, one per dish, for cooks who each see only their own subtask. "
    "Copy into every subtask the request's allergies, diet and time limit (max_minutes, 0 if there is none)."
)
PLAN = strict("plan", obj({"subtasks": {"type": "array", "items": SUBTASK}}))
DISH = obj(
    {
        "dish": {"type": "string"},
        "ingredients": {"type": "array", "items": {"type": "string"}},
        "minutes": {"type": "integer"},
    }
)
COOK_PROMPT = (
    "You are a cook. Write one dish for this subtask, within its allergies, diet and time limit "
    "(max_minutes 0 means no limit). List every ingredient."
)


def lost_constraints(subtasks: list[dict], need: dict) -> list[str]:
    """The gate: the subtasks that don't carry the request's allergies, diet or time limit."""
    lost = []
    for s in subtasks:
        no_allergy = not set(need["allergies"]) <= set(s["allergies"])
        no_diet = need["diet"] != "none" and s["diet"] != need["diet"]
        no_limit = need["max_minutes"] > 0 and not 0 < s["max_minutes"] <= need["max_minutes"]
        if no_allergy or no_diet or no_limit:
            lost.append(s["task"])
    return lost


def allergen_hits(dish: dict, allergies: list[str]) -> list[str]:
    """The allergen words found in a dish's name or ingredients, for the allergies that have a list."""
    texts = [dish["dish"], *dish["ingredients"]]
    terms = [t for a in allergies for t in ALLERGEN_TERMS.get(a, [])]
    return [f"{t} in {x!r}" for x in texts for t in terms if t in x.lower()]


def unmet(dishes: list[dict], expect: dict) -> list[str]:
    """What the final menu was expected to have and doesn't (see "expect" in menus.py)."""
    missing = []
    if "dishes" in expect and len(dishes) != expect["dishes"]:
        missing.append(f"{expect['dishes']} dishes (got {len(dishes)})")
    for w in expect.get("dish_words", []):
        if not any(w in d["dish"].lower() for d in dishes):
            missing.append(f"a dish named with {w!r}")
    for w in expect.get("ingredient_words", []):
        if not any(w in i.lower() for d in dishes for i in d["ingredients"]):
            missing.append(f"{w!r} among the ingredients")
    return missing


def client() -> AsyncOpenAI:
    load_dotenv(HERE / ".env")  # a key already in the environment wins
    return AsyncOpenAI(base_url="https://openrouter.ai/api/v1", api_key=os.environ["OPENROUTER_API_KEY"])


def request_for(model: str, system: str, user: str, response_format: dict) -> dict:
    return {
        "model": model,
        "max_tokens": 2000,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        "response_format": response_format,
        "extra_body": STRICT,
    }


class Results:
    """Saves every call to results/<name>.json and replays saved calls, so a stopped run resumes.

    Each saved call keeps a copy of its request. A saved call is replayed only if the request is the same,
    so a change to a prompt, a schema or a parameter can't reuse an old answer by mistake.
    Calls run at the same time; each one saves the file when it ends (one thread, so writes don't overlap).
    """

    def __init__(self, name: str):
        self.path = HERE / "results" / f"{name}.json"
        self.path.parent.mkdir(exist_ok=True)
        self.data = (
            json.loads(self.path.read_text())
            if self.path.exists()
            else {"date": date.today().isoformat(), "reasoning": REASONING, "calls": []}
        )

    async def ask(self, step: str, request: dict) -> dict:
        """The saved call for (model, step) if its request is the same, or a new call to the model, saved right away."""
        request = json.loads(json.dumps(request))  # a copy
        saved = next((c for c in self.data["calls"] if (c["model"], c["step"]) == (request["model"], step)), None)
        if saved is not None:
            if saved.get("request") != request:
                raise SystemExit(
                    f"saved call {request['model']} {step} was made with a different request; "
                    f"delete {self.path.name} to call the model again"
                )
            return saved
        start = time.perf_counter()
        resp = await client().chat.completions.create(**request)
        call = {
            "id": resp.id,
            "model": request["model"],
            "provider": resp.model_extra.get("provider"),
            "step": step,
            "reply": (resp.choices[0].message.content or "").strip(),
            "input_tokens": resp.usage.prompt_tokens,
            "output_tokens": resp.usage.completion_tokens,
            "cost": resp.usage.model_extra["cost"],
            "seconds": round(time.perf_counter() - start, 2),
            "date": date.today().isoformat(),
            "request": request,
        }
        self.data["calls"].append(call)
        self.path.write_text(json.dumps(self.data, indent=2))  # save after every call
        return call
