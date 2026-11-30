"""
2. Scaling a recipe with one LLM call
=====================================

The same request, with the model doing the arithmetic: one call per model gets
the recipe as JSON and the user's request, and returns the scaled ingredients
with a strict JSON Schema. The request does not mention the app's rule for
eggs. The code checks the reply against scale(), and times scale() itself
(plain code, no LLM call) to compare.

The lesson, 1-function-vs-call.py, sends the same request to one model.

    uv run --with-requirements requirements.txt 2-one-call.py   # needs OPENROUTER_API_KEY

Saves results/one-call.json after every call, with its request; running it
again replays a saved call only if the request is the same, and stops otherwise.
"""

import json
import time

from recipe import (
    INGREDIENTS_SCHEMA,
    MODELS,
    REASONING,
    RECIPE,
    REQUEST,
    SERVINGS,
    Results,
    call_model,
    check,
    quantity_of,
    request_for,
    scale,
)

SYSTEM = (
    "You adjust recipes. Keep each ingredient's name and unit exactly as given. Reply with the adjusted ingredients."
)
SCHEMA = {
    "type": "object",
    "properties": {"ingredients": INGREDIENTS_SCHEMA},
    "required": ["ingredients"],
    "additionalProperties": False,
}
MESSAGES = [
    {"role": "system", "content": SYSTEM},
    {"role": "user", "content": f"Recipe: {json.dumps(RECIPE)}\n\n{REQUEST}"},
]


def main() -> None:
    results = Results("one-call")
    reasoning = "on" if REASONING else "off"
    print(f"Reasoning {reasoning} ({results.data['date']}), {RECIPE['servings']} -> {SERVINGS} servings")
    for model in MODELS:
        request = request_for(model, MESSAGES, "recipe", SCHEMA)
        call = results.saved_call(1, request)  # replayed only if the request is the same
        if call is None:  # not saved yet: call the model
            call = results.save_call(1, request, *call_model(request))
        ingredients = json.loads(call["reply"])["ingredients"]  # the model did the arithmetic
        problems = check(ingredients)  # the code checks every ingredient
        print(f"\n{model}")
        print(f"  right: {'yes' if not problems else 'no'}")
        print(f"  eggs:  {quantity_of(ingredients, 'eggs')}")
        for problem in problems:
            print(f"  differs: {problem}")
        print(f"  total: {results.summary(model)}")

    start = time.perf_counter()
    scale(RECIPE, SERVINGS)  # the function: no LLM call
    print(f"\nscale() in code: 0 LLM calls, {(time.perf_counter() - start) * 1000:.3f} ms")


if __name__ == "__main__":
    main()
