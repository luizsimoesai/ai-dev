"""
3. Sectioning against one reviewer, on two models and six files
================================================================

For each file of snippets.py and each model: one reviewer with all three
aspects in one prompt, and the three focused reviewers of 1-review.py (the same
prompts and schema, now in toolkit.py). All four calls of a file go out
together. score() checks each answer against the planted problems by line and
type (tested in 2-checker.py). Time: the slowest of the three focused calls is
what the reader waits in parallel, and their sum is what one after the other
would take (each call timed on its own).

    uv run --with-requirements requirements.txt 3-sections.py   # needs OPENROUTER_API_KEY

Saves results/sections.json after every call; running it again replays the saved calls.
"""

import asyncio
import json

from snippets import SNIPPETS
from toolkit import MODELS, REASONING, REVIEWERS, SCHEMA, Results, numbered, prompt, score

SINGLE = (  # one reviewer, all three aspects and all the types of finding in one prompt
    "You review Python code for security (injection, path_traversal, hardcoded_secret), "
    "logic (wrong_comparison, wrong_calculation) and error handling (unhandled_exception, resource_leak). "
    "Report each real problem with its lines; none is fine."
)


def request_for(model: str, system: str, code: str) -> dict:
    return {
        "model": model,
        "max_tokens": 1500,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": numbered(code)}],
        "response_format": {
            "type": "json_schema",
            "json_schema": {"name": "review", "strict": True, "schema": SCHEMA},
        },
        "extra_body": {"reasoning": {"enabled": REASONING}, "provider": {"require_parameters": True}},
    }


async def run(results: Results, model: str, name: str) -> dict:
    code = SNIPPETS[name]["code"]
    steps = {"single": SINGLE, **{aspect: prompt(focus) for aspect, focus in REVIEWERS.items()}}
    calls = await asyncio.gather(*(results.ask(f"{name}-{s}", request_for(model, p, code)) for s, p in steps.items()))
    return dict(zip(steps, calls, strict=True))


async def main() -> None:
    results = Results("sections")
    print(f"Reasoning {'on' if REASONING else 'off'} ({results.data['date']}), {len(SNIPPETS)} files")
    for model in MODELS:
        print(f"\n{model}")
        totals = {"single": [0, 0, 0.0], "sections": [0, 0, 0.0, 0.0]}  # found, extra, seconds (+ the sum)
        planted_count = 0
        for name, snippet in SNIPPETS.items():
            calls = await run(results, model, name)
            planted = snippet["planted"]
            planted_count += len(planted)
            single = json.loads(calls["single"]["reply"])["findings"]
            focused = [f for a in REVIEWERS for f in json.loads(calls[a]["reply"])["findings"]]
            for label, findings in (("one reviewer", single), ("three reviewers", focused)):
                found, missed, extra = score(findings, planted)
                print(f"  {name:<9} {label:<16} found {len(found)} of {len(planted)}, extra {extra}, missed {missed}")
            seconds = [calls[a]["seconds"] for a in REVIEWERS]
            for key, findings, secs in (
                ("single", single, [calls["single"]["seconds"]]),
                ("sections", focused, seconds),
            ):
                found, _, extra = score(findings, planted)
                totals[key][0] += len(found)
                totals[key][1] += extra
                totals[key][2] += max(secs)
            totals["sections"][3] += sum(seconds)
        print(f"\n  {'':<16} {'found':>9}  {'extra':>5}  {'waited':>7}  one after the other")
        s, p = totals["single"], totals["sections"]
        print(f"  {'one reviewer':<16} {f'{s[0]} of {planted_count}':>9}  {s[1]:>5}  {s[2]:>6.1f}s")
        print(f"  {'three reviewers':<16} {f'{p[0]} of {planted_count}':>9}  {p[1]:>5}  {p[2]:>6.1f}s  {p[3]:.1f}s")
    print(f"\n{'model':<17} {'calls':>5}  {'input tokens':>12}  cost")
    for model in MODELS:
        mine = [c for c in results.data["calls"] if c["model"] == model]
        tokens, cost = sum(c["input_tokens"] for c in mine), sum(c["cost"] for c in mine)
        print(f"{model.split('/')[1]:<17} {len(mine):>5}  {tokens:>12}  US$ {cost:.5f}")


if __name__ == "__main__":
    asyncio.run(main())
