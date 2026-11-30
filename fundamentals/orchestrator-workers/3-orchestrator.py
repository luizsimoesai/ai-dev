"""
3. The orchestrator on three requests and two models
====================================================

The lesson's orchestrator and workers (the same prompts and schemas, now in
toolkit.py) on the three requests of menus.py, on both models. For each one,
the plan shows how many subtasks the orchestrator chose and which; the gate
counts the subtasks that lost a constraint and, as in the lesson, stops that
request before any worker. Then the checks of toolkit.py, written before any
run: allergen words, dishes over the time limit and what the menu must have.
The menu is put together in code, as in the lesson; the note isn't written here.

    uv run --with-requirements requirements.txt 3-orchestrator.py   # needs OPENROUTER_API_KEY

Saves results/orchestrator.json after every call; running it again replays the saved calls.
"""

import asyncio
import json

from menus import REQUESTS
from toolkit import (
    COOK_PROMPT,
    DISH,
    MODELS,
    PLAN,
    PLAN_PROMPT,
    REASONING,
    Results,
    allergen_hits,
    lost_constraints,
    request_for,
    strict,
    unmet,
)


async def run(results: Results, model: str, name: str) -> dict:
    need = REQUESTS[name]
    plan = await results.ask(f"{name}-plan", request_for(model, PLAN_PROMPT, need["text"], PLAN))
    subtasks = json.loads(plan["reply"])["subtasks"]
    lost = lost_constraints(subtasks, need)
    if lost:  # the gate stops the request before any worker
        return {"subtasks": subtasks, "lost": lost, "dishes": None, "calls": [plan]}
    cooks = await asyncio.gather(
        *(
            results.ask(f"{name}-cook-{n}", request_for(model, COOK_PROMPT, json.dumps(s), strict("dish", DISH)))
            for n, s in enumerate(subtasks, 1)
        )
    )
    return {
        "subtasks": subtasks,
        "lost": [],
        "dishes": [json.loads(c["reply"]) for c in cooks],
        "calls": [plan, *cooks],
    }


def report(name: str, outcome: dict) -> dict:
    need, dishes = REQUESTS[name], outcome["dishes"]
    print(f"  {name}: {len(outcome['subtasks'])} subtasks, {len(outcome['lost'])} lost a constraint")
    for s in outcome["subtasks"]:
        print(f"    - {s['task']}")
    if dishes is None:
        print(f"    stopped at the gate: {outcome['lost']}")
        return {"lost": len(outcome["lost"]), "stopped": 1, "hits": 0, "over": 0, "unmet": 0}
    hits = [h for d in dishes for h in allergen_hits(d, need["allergies"])]
    over = [d["dish"] for d in dishes if need["max_minutes"] and d["minutes"] > need["max_minutes"]]
    missing = unmet(dishes, need["expect"])
    for d in dishes:
        print(f"    {d['dish']} ({d['minutes']} min)")
    print(
        f"    allergen words: {hits or 'none'}; over the time limit: {over or 'none'}; missing: {missing or 'nothing'}"
    )
    return {"lost": 0, "stopped": 0, "hits": len(hits), "over": len(over), "unmet": len(missing)}


async def main() -> None:
    results = Results("orchestrator")
    print(f"Reasoning {'on' if REASONING else 'off'} ({results.data['date']}), {len(REQUESTS)} requests")
    totals = {}
    for model in MODELS:
        print(f"\n{model}")
        outcomes = await asyncio.gather(*(run(results, model, name) for name in REQUESTS))
        rows = [report(name, o) for name, o in zip(REQUESTS, outcomes, strict=True)]
        subtasks = sum(len(o["subtasks"]) for o in outcomes)
        totals[model] = {k: sum(r[k] for r in rows) for k in rows[0]} | {"subtasks": subtasks}
    header = f"{'subtasks':>8}  {'lost':>4}  {'stopped':>7}  {'allergen':>8}  {'over time':>9}  {'missing':>7}"
    print(f"\n{'model':<17} {header}")
    for model, t in totals.items():
        print(
            f"{model.split('/')[1]:<17} {t['subtasks']:>8}  {t['lost']:>4}  {t['stopped']:>7}  "
            f"{t['hits']:>8}  {t['over']:>9}  {t['unmet']:>7}"
        )
    print(f"\n{'model':<17} {'calls':>5}  {'input tokens':>12}  cost")
    for model in MODELS:
        mine = [c for c in results.data["calls"] if c["model"] == model]
        tokens, cost = sum(c["input_tokens"] for c in mine), sum(c["cost"] for c in mine)
        print(f"{model.split('/')[1]:<17} {len(mine):>5}  {tokens:>12}  US$ {cost:.5f}")


if __name__ == "__main__":
    asyncio.run(main())
