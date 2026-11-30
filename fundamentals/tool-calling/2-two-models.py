"""
2. Anatomy of a tool call, on two models
========================================

The lesson of 1-anatomy.py, asked to two models with a system prompt that
says to use the tool for every number. Steps 3 to 6 of 1-anatomy.py become a
loop (at most 3 calls), because a model may ask for more than one tool or ask
again after seeing the result. The script prints every piece of the exchange:
- the model's reply: finish_reason and tool_calls (id, name, arguments);
- the arguments, which arrive as a string, and whether they could be used;
- the tool message the code sends back, with the same tool_call_id;
- the final answer, checked against the total computed in Python.

From toolkit.py it takes only the statement data, client() and Results, which
saves each call with its request and replays it only if the request is the
same. 3-parallel.py and 4-validation.py reuse these same pieces from
toolkit.py, where the validation of the arguments is complete.

    uv run --with-requirements requirements.txt 2-two-models.py   # needs OPENROUTER_API_KEY

Saves results/anatomy.json after every call; running it again replays the saved calls.
"""

import json

from toolkit import CATEGORIES, TRANSACTIONS, Results, client  # data and infrastructure

MODELS = ["anthropic/claude-haiku-5.5", "openai/gpt-6-luna"]
REASONING = False  # set explicitly, never the provider default
MAX_STEPS = 3  # LLM calls per question, at most
QUESTION = "How much did I spend on restaurants in September 2026?"
SYSTEM = (
    "You answer questions about the user's bank statement. Amounts are in US dollars. "
    "Use the tools for every number; never add up amounts yourself. Answer in one or two sentences."
)
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "sum_transactions",
            "description": (
                "Add up the bank statement transactions of one category between two dates, inclusive. "
                "Returns the total (negative means money spent) and the number of transactions."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "category": {"type": "string", "enum": CATEGORIES},
                    "start_date": {"type": "string", "description": "First day, YYYY-MM-DD."},
                    "end_date": {"type": "string", "description": "Last day, YYYY-MM-DD."},
                },
                "required": ["category", "start_date", "end_date"],
                "additionalProperties": False,
            },
        },
    }
]


def sum_transactions(category: str, start_date: str, end_date: str) -> dict:
    """The tool itself: read-only, it changes nothing."""
    rows = [t for t in TRANSACTIONS if t["category"] == category and start_date <= t["date"] <= end_date]
    return {"total": round(sum(float(t["amount"]) for t in rows), 2), "count": len(rows)}


def run_tool_call(tool_call: dict) -> tuple[str, str | None]:
    """Parse the arguments (a string) and run the tool. Returns the tool message content and the error."""
    try:
        return json.dumps(sum_transactions(**json.loads(tool_call["function"]["arguments"]))), None
    except (json.JSONDecodeError, TypeError) as e:  # broken JSON or wrong fields: 3-validation.py goes further
        return json.dumps({"error": f"bad arguments: {e}"}), f"bad arguments: {e}"


def ask(results: Results, model: str, step: int, messages: list) -> dict:
    request = {
        "model": model,
        "max_tokens": 500,
        "messages": messages,
        "tools": TOOLS,  # tools in every call
        "extra_body": {"reasoning": {"enabled": REASONING}, "provider": {"require_parameters": True}},
    }
    call = results.saved_call(f"anatomy-{step}", request)  # replayed only if the request is the same
    if call is None:
        call = results.save_call(f"anatomy-{step}", request, client().chat.completions.create(**request))
    return call


def main() -> None:
    results = Results("anatomy")
    expected = f"{-sum_transactions('restaurants', '2026-09-01', '2026-09-30')['total']:.2f}"
    print(f"Reasoning {'on' if REASONING else 'off'} ({results.data['date']}), at most {MAX_STEPS} calls")
    print(f"Question: {QUESTION}")
    for model in MODELS:
        print(f"\n{model}")
        messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": QUESTION}]
        for step in range(1, MAX_STEPS + 1):
            call = ask(results, model, step, messages)
            print(f"  call {step}: finish_reason={call['finish_reason']}, input tokens={call['input_tokens']}")
            if not call["tool_calls"]:
                break  # a plain answer: the loop ends
            messages.append({"role": "assistant", "content": call["content"], "tool_calls": call["tool_calls"]})
            for tool_call in call["tool_calls"]:  # one tool message per tool call, same id
                content, error = run_tool_call(tool_call)
                messages.append({"role": "tool", "tool_call_id": tool_call["id"], "content": content})
                print(f"    tool_call id={tool_call['id']} name={tool_call['function']['name']}")
                print(f"      arguments (a string): {tool_call['function']['arguments']}")
                print(f"      validation: {error or 'ok'}")
                print(f"      tool message: tool_call_id={tool_call['id']} content={content}")
        answer = None if call["tool_calls"] else (call["content"] or "").strip()
        print(f"  answer: {answer}")
        print(f"  right: {'yes' if answer and expected in answer else 'no'} (expected {expected})")
        print(f"  total: {results.summary(model, 'anatomy')}")


if __name__ == "__main__":
    main()
