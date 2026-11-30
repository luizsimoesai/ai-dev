"""Parallelization (sectioning): three focused reviewers read the same code at the same time; the code joins them."""

import asyncio
import json
import os
import time

from dotenv import load_dotenv
from openai import AsyncOpenAI

from snippets import SNIPPETS  # fictional code to review (data only)

load_dotenv()
client = AsyncOpenAI(base_url="https://openrouter.ai/api/v1", api_key=os.environ["OPENROUTER_API_KEY"])
MODEL = "anthropic/claude-haiku-5.5"
NO_REASONING = {"reasoning": {"enabled": False}}  # set explicitly, never the provider default

# 1. The code to review, with line numbers the reviewers can point to
code = "\n".join(f"{n:>2} | {line}" for n, line in enumerate(SNIPPETS["upload"]["code"].splitlines(), 1))

# 2. Three reviewers, each with one aspect and the types of finding it may report
reviewers = {
    "security": "security only: injection, path_traversal, hardcoded_secret",
    "logic": "logic only: wrong_comparison, wrong_calculation",
    "errors": "error handling only: unhandled_exception, resource_leak",
}
types = ["injection", "path_traversal", "hardcoded_secret", "wrong_comparison", "wrong_calculation"]
types += ["unhandled_exception", "resource_leak"]
finding = {
    "type": "object",
    "properties": {
        "line_start": {"type": "integer"},
        "line_end": {"type": "integer"},
        "type": {"type": "string", "enum": types},
        "issue": {"type": "string"},
    },
    "required": ["line_start", "line_end", "type", "issue"],
    "additionalProperties": False,
}
schema = {
    "type": "object",
    "properties": {"findings": {"type": "array", "items": finding}},
    "required": ["findings"],
    "additionalProperties": False,
}


async def review(focus: str) -> tuple[list, float]:
    start = time.perf_counter()
    prompt = f"You review Python code for one aspect, {focus}. Report each real problem with its lines; none is fine."
    response = await client.chat.completions.create(
        model=MODEL,
        messages=[{"role": "system", "content": prompt}, {"role": "user", "content": code}],
        response_format={"type": "json_schema", "json_schema": {"name": "review", "strict": True, "schema": schema}},
        extra_body={**NO_REASONING, "provider": {"require_parameters": True}},  # only providers that honor the schema
    )
    return json.loads(response.choices[0].message.content)["findings"], time.perf_counter() - start


# 3. The three calls go out together: gather starts them all and waits until every one has answered
async def review_all() -> list:
    return await asyncio.gather(*(review(focus) for focus in reviewers.values()))


start = time.perf_counter()
results = asyncio.run(review_all())
print(f"All three reviewers: {time.perf_counter() - start:.1f} s")

# 4. Join in code: every finding, sorted by line, with the reviewer that reported it
joined = []
for aspect, (findings, seconds) in zip(reviewers, results, strict=True):
    print(f"  {aspect}: {len(findings)} finding(s) in {seconds:.1f} s")
    joined += [(f["line_start"], f["line_end"], f["type"], aspect, f["issue"]) for f in findings]
print("\nFindings:")
for line_start, line_end, kind, aspect, issue in sorted(joined):
    print(f"  lines {line_start}-{line_end} {kind} ({aspect}): {issue}")
