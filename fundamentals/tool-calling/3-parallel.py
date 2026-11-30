"""
3. Two tool calls in one turn
=============================

A question that needs two sums: restaurant spending in August and in
September 2026. The model may ask for both in the same reply (two entries in
tool_calls) or one per call. Either way, every tool call gets its own tool
message with the matching tool_call_id, and the code checks both totals in
the answer.

    uv run --with-requirements requirements.txt 3-parallel.py   # needs OPENROUTER_API_KEY

Saves results/parallel.json after every call; running it again replays the saved calls.
"""

from toolkit import MAX_STEPS, MODELS, REASONING, Results, answer_of, ask_with_tools, sum_transactions

QUESTION = "Compare my restaurant spending in August and September 2026."
EXPECTED = [
    f"{-sum_transactions('restaurants', start, end)['total']:.2f}"
    for start, end in (("2026-08-01", "2026-08-31"), ("2026-09-01", "2026-09-30"))
]


def main() -> None:
    results = Results("parallel")
    print(f"Reasoning {'on' if REASONING else 'off'} ({results.data['date']}), at most {MAX_STEPS} calls")
    print(f"Question: {QUESTION}")
    for model in MODELS:
        print(f"\n{model}")
        trace = ask_with_tools(results, model, "parallel", QUESTION)
        for n, record in enumerate(trace, 1):
            print(f"  call {n}: finish_reason={record['call']['finish_reason']}, tool calls: {len(record['tools'])}")
            for t in record["tools"]:
                print(f"    id={t['tool_call']['id']} arguments={t['tool_call']['function']['arguments']}")
                print(f"      -> tool_call_id={t['message']['tool_call_id']} content={t['message']['content']}")
        answer = answer_of(trace)
        print(f"  answer: {answer}")
        right = "yes" if answer and all(e in answer for e in EXPECTED) else "no"
        print(f"  right: {right} (expected {' and '.join(EXPECTED)})")
        print(f"  total: {results.summary(model, 'parallel')}")


if __name__ == "__main__":
    main()
