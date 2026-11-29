"""
2. The chain: extract, check in code, then write
================================================

Same instructions as 1-one-call.py; only the structure changes.
- Call 1 extracts the main points as JSON (strict schema), each with a quote
  copied word for word from the report.
- The gate (code, no LLM) keeps the points whose quote is in the report and
  drops the others. With fewer than MIN_POINTS left, the chain stops here.
- Call 2 writes the summary from the kept points only; it doesn't see the report.
The same checks as 1-one-call.py are applied to the summary.

    uv run --with-requirements requirements.txt 2-chain.py   # needs OPENROUTER_API_KEY in .env

Saves results/chain.json after every call; running it again replays the saved calls.
"""

import json

from chain import INSTRUCTIONS, MIN_POINTS, MODELS, REASONING, REPORT, Results, check_correction, check_numbers, gate

EXTRACT = ("List the 6 to 8 main points of the report. For each point, copy the sentence or phrase "
           "from the report that supports it, word for word, as the quote.")
WRITE = "Write a summary of the report for the board in 4 to 6 sentences, using only these points:"
SCHEMA = {"type": "object", "additionalProperties": False, "required": ["points"],
          "properties": {"points": {"type": "array", "items": {
              "type": "object", "additionalProperties": False, "required": ["point", "quote"],
              "properties": {"point": {"type": "string"}, "quote": {"type": "string"}}}}}}

results = Results("chain")
print(f"Reasoning {'on' if REASONING else 'off'} ({results.data['date']}), the gate needs {MIN_POINTS} points")
for model in MODELS:
    print(f"\n{model}")
    messages = [{"role": "system", "content": INSTRUCTIONS}, {"role": "user", "content": f"{REPORT}\n\n{EXTRACT}"}]
    first = results.ask(model, "1-extract", messages, SCHEMA)
    points = json.loads(first["reply"])["points"]                 # call 1: points with quotes

    kept, dropped = gate(points)                                  # the gate: code, no LLM
    print(f"  call 1: {len(points)} points; gate: {len(kept)} kept, {len(dropped)} dropped")
    for p in dropped:
        print(f"    dropped: {p['point']}\n      quote not in the report: {p['quote']}")
    if len(kept) < MIN_POINTS:
        print(f"  stopped at the gate: fewer than {MIN_POINTS} supported points")
        continue

    listing = "\n".join(f"- {p['point']}" for p in kept)
    messages = [{"role": "system", "content": INSTRUCTIONS}, {"role": "user", "content": f"{WRITE}\n{listing}"}]
    second = results.ask(model, "2-write", messages)               # call 2: only the kept points
    print(f"  kept points:\n" + "\n".join(f"    - {p['point']}" for p in kept))
    print(f"  summary: {second['reply']}")
    print(f"  numbers not in the report (review by hand): {check_numbers(second['reply']) or 'none'}")
    print(f"  digital loans growth: {check_correction(second['reply'])}")
    calls = [first, second]
    print(f"  2 LLM calls, {sum(c['input_tokens'] for c in calls)} input tokens, "
          f"US$ {sum(c['cost'] for c in calls):.5f}, {sum(c['seconds'] for c in calls):.1f} s")
