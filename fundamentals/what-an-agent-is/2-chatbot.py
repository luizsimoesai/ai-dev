"""
2. The trip request, answered as a chatbot
==========================================

One call, no tools: the model only has what it learned in training. It cannot
see flights or prices, so whatever it says about them is not from the
environment. Runs anthropic/claude-haiku-5.5 and openai/gpt-6-luna via
OpenRouter, reasoning off.

    uv run --with-requirements requirements.txt 2-chatbot.py   # needs OPENROUTER_API_KEY

Saves results/chatbot.json after every call, with its request; running it
again replays a saved call only if the request is the same, and stops otherwise.
"""

from trip import MODELS, REASONING, REQUEST, Results, client

MESSAGES = [
    {"role": "system", "content": "You are a helpful travel assistant. Answer in at most 3 sentences."},
    {"role": "user", "content": REQUEST},
]


def main() -> None:
    results = Results("chatbot")
    print(f"Request: {REQUEST}\nReasoning {'on' if REASONING else 'off'} ({results.data['date']})")
    for model in MODELS:
        request = {
            "model": model,
            "max_tokens": 300,
            "messages": MESSAGES,
            "extra_body": {"reasoning": {"enabled": REASONING}},
        }
        call = results.saved_call(1, request)
        if call is None:  # not saved yet: call the model
            call = results.save_call(1, request, client().chat.completions.create(**request))
        print(f"\n{model} (1 call, no tools)\n  {call['reply']}")
    print(f"\nTotal cost: US$ {results.cost():.4f}")


if __name__ == "__main__":
    main()
