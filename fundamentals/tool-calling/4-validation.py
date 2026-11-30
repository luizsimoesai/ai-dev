"""
4. Arguments the code refuses
=============================

A question about December 2026, a month the statement doesn't cover (it ends
on 2026-10-31). The arguments fit the schema, so the API accepts them; the
code's validation refuses the period and sends the error back as the tool
message, so the conversation goes on and the model can tell the user.
The script also runs the validation on a few hand-written arguments, with no
LLM call, to show each check.

    uv run --with-requirements requirements.txt 4-validation.py   # needs OPENROUTER_API_KEY

Saves results/validation.json after every call; running it again replays the saved calls.
"""

from toolkit import MAX_STEPS, MODELS, REASONING, Results, answer_of, ask_with_tools, validate

QUESTION = "How much did I spend on restaurants in December 2026?"
HAND_WRITTEN = [
    '{"category": "restaurants", "start_date": "2026-09-01", "end_date": "2026-09-30"}',
    '{"category": "dining", "start_date": "2026-09-01", "end_date": "2026-09-30"}',
    '{"category": "restaurants", "start_date": "09/01/2026", "end_date": "09/30/2026"}',
    '{"category": "restaurants", "start_date": "2026-09-01"',
]


def main() -> None:
    print("Validation only, no LLM call:")
    for arguments in HAND_WRITTEN:
        print(f"  {arguments}\n    -> {validate(arguments)[1] or 'ok'}")

    results = Results("validation")
    print(f"\nReasoning {'on' if REASONING else 'off'} ({results.data['date']}), at most {MAX_STEPS} calls")
    print(f"Question: {QUESTION}")
    for model in MODELS:
        print(f"\n{model}")
        trace = ask_with_tools(results, model, "validation", QUESTION)
        for n, record in enumerate(trace, 1):
            print(f"  call {n}: finish_reason={record['call']['finish_reason']}")
            for t in record["tools"]:
                print(f"    arguments={t['tool_call']['function']['arguments']}")
                print(f"      validation: {t['error'] or 'ok'}")
        print(f"  answer: {answer_of(trace)}")
        print(f"  total: {results.summary(model, 'validation')}")


if __name__ == "__main__":
    main()
