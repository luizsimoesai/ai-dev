"""
1. Anatomy of a tool call
=========================

One question about the fictional bank statement, asked to each model with the
tool sum_transactions in the request (`tools`). The script prints every piece
of the exchange:
- the model's reply: finish_reason and tool_calls (id, name, arguments);
- the arguments, which arrive as a string, and the code's validation;
- the tool message the code sends back, with the same tool_call_id;
- the final answer, checked against the total computed in Python.

    uv run --with-requirements requirements.txt 1-anatomy.py   # needs OPENROUTER_API_KEY in .env

Saves results/anatomy.json after every call; running it again replays the saved calls.
"""

from toolkit import MAX_STEPS, MODELS, REASONING, Results, answer_of, ask_with_tools, sum_transactions

QUESTION = "How much did I spend on restaurants in September 2026?"
EXPECTED = f"{-sum_transactions('restaurants', '2026-09-01', '2026-09-30')['total']:.2f}"

results = Results("anatomy")
print(f"Reasoning {'on' if REASONING else 'off'} ({results.data['date']}), at most {MAX_STEPS} calls")
print(f"Question: {QUESTION}")
for model in MODELS:
    print(f"\n{model}")
    trace = ask_with_tools(results, model, "anatomy", QUESTION)
    for n, record in enumerate(trace, 1):
        call = record["call"]
        print(f"  call {n}: finish_reason={call['finish_reason']}, input tokens={call['input_tokens']}")
        for t in record["tools"]:
            tc = t["tool_call"]
            print(f"    tool_call id={tc['id']} name={tc['function']['name']}")
            print(f"      arguments (a string): {tc['function']['arguments']}")
            print(f"      validation: {t['error'] or 'ok'}")
            print(f"      tool message: tool_call_id={t['message']['tool_call_id']} content={t['message']['content']}")
    answer = answer_of(trace)
    print(f"  answer: {answer}")
    print(f"  right: {'yes' if answer and EXPECTED in answer else 'no'} (expected {EXPECTED})")
    print(f"  total: {results.summary(model, 'anatomy')}")
