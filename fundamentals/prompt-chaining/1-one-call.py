"""
1. One call: the report in, the summary out
===========================================

The whole report goes into one call that writes the summary for the board.
Nothing can be checked in between: the code only sees the final text. The
checks in chain.py (written before the first run) are applied to it.

    uv run --with-requirements requirements.txt 1-one-call.py   # needs OPENROUTER_API_KEY in .env

Saves results/one-call.json after every call; running it again replays the saved calls.
"""

from chain import INSTRUCTIONS, MODELS, REASONING, REPORT, Results, check_correction, check_numbers

TASK = "Write a summary of the report for the board in 4 to 6 sentences."

results = Results("one-call")
print(f"Reasoning {'on' if REASONING else 'off'} ({results.data['date']})")
for model in MODELS:
    messages = [{"role": "system", "content": INSTRUCTIONS}, {"role": "user", "content": f"{REPORT}\n\n{TASK}"}]
    call = results.ask(model, "summary", messages)
    print(f"\n{model}\n  summary: {call['reply']}")
    print(f"  numbers not in the report (review by hand): {check_numbers(call['reply']) or 'none'}")
    print(f"  digital loans growth: {check_correction(call['reply'])}")
    print(f"  1 LLM call, {call['input_tokens']} input tokens, US$ {call['cost']:.5f}, {call['seconds']} s")
