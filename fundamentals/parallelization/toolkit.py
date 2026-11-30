"""Shared pieces of the experiments: the lesson's reviewers and schema, the checker, and Results (saved calls).

1-review.py, the lesson, doesn't use this file. REVIEWERS, TYPES, SCHEMA and prompt() are the ones in
1-review.py, moved here so the experiments send the same requests; 2-checker.py tests score() on
hand-written answers, with no API call; 3-sections.py and 4-voting.py call the models through Results.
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
MAX_RANGE = 3  # the most lines a finding may span and still match a planted problem

REVIEWERS = {
    "security": "security only: injection, path_traversal, hardcoded_secret",
    "logic": "logic only: wrong_comparison, wrong_calculation",
    "errors": "error handling only: unhandled_exception, resource_leak",
}
TYPES = ["injection", "path_traversal", "hardcoded_secret", "wrong_comparison", "wrong_calculation"]
TYPES += ["unhandled_exception", "resource_leak"]
FINDING = {
    "type": "object",
    "properties": {
        "line_start": {"type": "integer"},
        "line_end": {"type": "integer"},
        "type": {"type": "string", "enum": TYPES},
        "issue": {"type": "string"},
    },
    "required": ["line_start", "line_end", "type", "issue"],
    "additionalProperties": False,
}
SCHEMA = {
    "type": "object",
    "properties": {"findings": {"type": "array", "items": FINDING}},
    "required": ["findings"],
    "additionalProperties": False,
}


def numbered(code: str) -> str:
    """The code with line numbers, as the reviewers see it."""
    return "\n".join(f"{n:>2} | {line}" for n, line in enumerate(code.splitlines(), 1))


def prompt(focus: str) -> str:
    return f"You review Python code for one aspect, {focus}. Report each real problem with its lines; none is fine."


def score(findings: list[dict], planted: list[tuple[int, str]]) -> tuple[list, list, int]:
    """Which planted problems were found: a finding of the same type whose lines include the planted line.

    A finding counts only if its range has at most MAX_RANGE lines, so a range over the whole file can't match.

    Returns the planted problems found, the ones missed, and how many findings matched no planted problem.
    """
    found, matched = [], set()
    spans = [(min(f["line_start"], f["line_end"]), max(f["line_start"], f["line_end"])) for f in findings]
    for line, kind in planted:
        hits = [
            i
            for i, (f, (low, high)) in enumerate(zip(findings, spans, strict=True))
            if f["type"] == kind and low <= line <= high and high - low < MAX_RANGE
        ]
        if hits:
            found.append((line, kind))
            matched.update(hits)
    missed = [p for p in planted if p not in found]
    return found, missed, len(findings) - len(matched)


def client() -> AsyncOpenAI:
    load_dotenv(HERE / ".env")  # a key already in the environment wins
    return AsyncOpenAI(base_url="https://openrouter.ai/api/v1", api_key=os.environ["OPENROUTER_API_KEY"])


class Results:
    """Saves every call to results/<name>.json and replays saved calls, so a stopped run resumes.

    Each saved call keeps a copy of its request. A saved call is replayed only if the request is the same,
    so a change to the prompt, the schema or a parameter can't reuse an old answer by mistake.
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
