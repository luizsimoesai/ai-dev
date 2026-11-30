"""
4. Fixed sections: the best a developer would write for weeknight dinners
=========================================================================

Written before any run, as a developer would build a weeknight-dinner feature
without an orchestrator: the code splits every request into five subtasks, one
dinner per weekday, each with a different kind of dish so the week doesn't
repeat, and copies the request's constraints into each one from the form
(menus.py), so no subtask can lose them. The workers are the lesson's (the same
prompt and schema), and the checks are the same as in 3-orchestrator.py.
It has no plan call, so it makes one call fewer per request.

    uv run --with-requirements requirements.txt 4-fixed.py   # needs OPENROUTER_API_KEY

Saves results/fixed.json after every call; running it again replays the saved calls.
"""

import asyncio
import importlib.util
import json
from pathlib import Path
from types import ModuleType

from menus import REQUESTS
from toolkit import COOK_PROMPT, DISH, MODELS, REASONING, Results, request_for, strict

WEEK = {  # one kind of dish per weekday, so the five dinners don't repeat
    "Monday": "a pasta or noodle dish",
    "Tuesday": "a soup or stew",
    "Wednesday": "a rice or grain bowl",
    "Thursday": "a tray bake",
    "Friday": "an egg or bean dish",
}


def load(script: str) -> ModuleType:
    """Loads a numbered script as a module (its name can't be imported); main() doesn't run."""
    spec = importlib.util.spec_from_file_location(script.replace("-", "_"), Path(__file__).parent / f"{script}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


report = load("3-orchestrator").report  # the same checks and printout as the orchestrator


def subtasks_for(name: str) -> list[dict]:
    need = REQUESTS[name]
    return [
        {
            "task": f"{day} dinner: {kind}",
            "allergies": need["allergies"],
            "diet": need["diet"],
            "max_minutes": need["max_minutes"],
        }
        for day, kind in WEEK.items()
    ]


async def run(results: Results, model: str, name: str) -> dict:
    subtasks = subtasks_for(name)
    cooks = await asyncio.gather(
        *(
            results.ask(f"{name}-cook-{n}", request_for(model, COOK_PROMPT, json.dumps(s), strict("dish", DISH)))
            for n, s in enumerate(subtasks, 1)
        )
    )
    return {"subtasks": subtasks, "lost": [], "dishes": [json.loads(c["reply"]) for c in cooks], "calls": cooks}


async def main() -> None:
    results = Results("fixed")
    print(f"Reasoning {'on' if REASONING else 'off'} ({results.data['date']}), {len(REQUESTS)} requests")
    totals = {}
    for model in MODELS:
        print(f"\n{model}")
        outcomes = await asyncio.gather(*(run(results, model, name) for name in REQUESTS))
        rows = [report(name, o) for name, o in zip(REQUESTS, outcomes, strict=True)]
        totals[model] = {k: sum(r[k] for r in rows) for k in rows[0]}
    print(f"\n{'model':<17} {'allergen':>8}  {'over time':>9}  {'missing':>7}")
    for model, t in totals.items():
        print(f"{model.split('/')[1]:<17} {t['hits']:>8}  {t['over']:>9}  {t['unmet']:>7}")
    print(f"\n{'model':<17} {'calls':>5}  {'input tokens':>12}  cost")
    for model in MODELS:
        mine = [c for c in results.data["calls"] if c["model"] == model]
        tokens, cost = sum(c["input_tokens"] for c in mine), sum(c["cost"] for c in mine)
        print(f"{model.split('/')[1]:<17} {len(mine):>5}  {tokens:>12}  US$ {cost:.5f}")


if __name__ == "__main__":
    asyncio.run(main())
