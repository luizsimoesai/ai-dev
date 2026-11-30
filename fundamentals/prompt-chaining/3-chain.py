"""
3. The chain: extract, check in code, then write
================================================

Same instructions as 2-one-call.py; only the structure changes. The whole
chain is in this file, as in 1-chain.py, the lesson, run on both models and
with the checks:
- call 1 extracts the main points as JSON (strict schema), each with a quote
  copied word for word from the report;
- the gate (code, no LLM) keeps the points whose quote is in the report and
  drops the others. With fewer than MIN_POINTS left, the chain stops here;
- call 2 writes the summary from the kept points only; it doesn't see the report.
From chain.py it takes the report, the checks (the same as 2-one-call.py),
client() and Results.

    uv run --with-requirements requirements.txt 3-chain.py   # needs OPENROUTER_API_KEY

Saves results/chain.json after every call; running it again replays the saved calls.
"""

import json
import re

from chain import MODELS, REASONING, REPORT, Results, check_correction, check_numbers, client

INSTRUCTIONS = (
    "You work for the board of a library network and you read its quarterly report. "
    "Use only facts stated in the report."
)
EXTRACT = (
    "List the 6 to 8 main points of the report. For each point, copy the sentence or phrase "
    "from the report that supports it, word for word, as the quote."
)
WRITE = "Write a summary of the report for the board in 4 to 6 sentences, using only these points:"
POINT = {
    "type": "object",
    "additionalProperties": False,
    "required": ["point", "quote"],
    "properties": {"point": {"type": "string"}, "quote": {"type": "string"}},
}
SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["points"],
    "properties": {"points": {"type": "array", "items": POINT}},
}
MIN_POINTS = 3  # the gate stops the chain if fewer supported points survive


def normalize(text: str) -> str:
    """Spaces, curly quotes and apostrophes, and dashes made uniform, so a faithful quote still matches."""
    for curly, plain in (("’", "'"), ("‘", "'"), ("“", '"'), ("”", '"'), ("–", "-"), ("—", "-")):
        text = text.replace(curly, plain)
    return re.sub(r"\s+", " ", text).strip()


def gate(points: list[dict]) -> tuple[list[dict], list[dict]]:
    """Keep the points whose quote appears word for word in the report; drop the others."""
    report = normalize(REPORT)
    kept = [p for p in points if p["quote"].strip() and normalize(p["quote"]) in report]
    dropped = [p for p in points if p not in kept]
    return kept, dropped


def ask(results: Results, model: str, step: str, prompt: str, schema: dict | None = None) -> dict:
    request = {
        "model": model,
        "max_tokens": 900,
        "messages": [{"role": "system", "content": INSTRUCTIONS}, {"role": "user", "content": prompt}],
        "extra_body": {"reasoning": {"enabled": REASONING}, "provider": {"require_parameters": True}},
    }
    if schema:  # call 1 only: the reply must follow the schema
        request["response_format"] = {
            "type": "json_schema",
            "json_schema": {"name": "points", "strict": True, "schema": schema},
        }
    call = results.saved_call(step, request)  # replayed only if the request is the same
    if call is None:
        call = results.save_call(step, request, client().chat.completions.create(**request))
    return call


def main() -> None:
    results = Results("chain")
    print(f"Reasoning {'on' if REASONING else 'off'} ({results.data['date']}), the gate needs {MIN_POINTS} points")
    for model in MODELS:
        print(f"\n{model}")
        first = ask(results, model, "1-extract", f"{REPORT}\n\n{EXTRACT}", SCHEMA)
        points = json.loads(first["reply"])["points"]  # call 1: points with quotes

        kept, dropped = gate(points)  # the gate: code, no LLM
        print(f"  call 1: {len(points)} points; gate: {len(kept)} kept, {len(dropped)} dropped")
        for p in dropped:
            print(f"    dropped: {p['point']}\n      quote not in the report: {p['quote']}")
        if len(kept) < MIN_POINTS:
            print(f"  stopped at the gate: fewer than {MIN_POINTS} supported points")
            continue

        listing = "\n".join(f"- {p['point']}" for p in kept)
        second = ask(results, model, "2-write", f"{WRITE}\n{listing}")  # call 2: only the kept points
        print("  kept points:\n" + "\n".join(f"    - {p['point']}" for p in kept))
        print(f"  summary: {second['reply']}")
        print(f"  numbers not in the report (review by hand): {check_numbers(second['reply']) or 'none'}")
        print(f"  digital loans growth: {check_correction(second['reply'])}")
        calls = [first, second]
        print(
            f"  2 LLM calls, {sum(c['input_tokens'] for c in calls)} input tokens, "
            f"US$ {sum(c['cost'] for c in calls):.5f}, {sum(c['seconds'] for c in calls):.1f} s"
        )


if __name__ == "__main__":
    main()
