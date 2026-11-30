"""
2. The same test on two API models
==================================

The eight messages and two system prompts of cases.py, once each, on
anthropic/claude-haiku-5.5 and openai/gpt-6-luna via OpenRouter, with
reasoning off (set explicitly: a support assistant in production). The two
prompts are the same text as in 1-two-prompts.py.

    uv run --with-requirements requirements.txt 2-api.py   # needs OPENROUTER_API_KEY

Saves results/api.json after every call, with its request; running it again
replays a saved call only if the request is the same, and stops otherwise.
Each call records its id and cost.
"""

import json
import os
from datetime import date

from dotenv import load_dotenv
from openai import OpenAI

from cases import CASES, HERE, PROMPTS, messages, report

MODELS = ["anthropic/claude-haiku-5.5", "openai/gpt-6-luna"]
REASONING = False
RESULTS = HERE / "results" / "api.json"


def request_for(model: str, prompt: str, case: str) -> dict:
    return {
        "model": model,
        "max_tokens": 400,
        "messages": messages(prompt, case),
        "extra_body": {"reasoning": {"enabled": REASONING}},
    }


def client() -> OpenAI:
    """Created only when a call is not saved yet, so replaying the saved calls needs no key."""
    load_dotenv(HERE / ".env")  # a key already in the environment wins
    return OpenAI(base_url="https://openrouter.ai/api/v1", api_key=os.environ["OPENROUTER_API_KEY"])


def saved_call(saved: dict, prompt: str, case: str, request: dict) -> dict | None:
    """The saved call for (model, prompt, case), checked against the request; None if there is none yet."""
    call = next(
        (c for c in saved["calls"] if (c["model"], c["prompt"], c["case"]) == (request["model"], prompt, case)), None
    )
    if call is not None and call.get("request") != json.loads(json.dumps(request)):
        raise SystemExit(
            f"saved call {request['model']} {prompt} {case} was made with a different request; "
            f"delete {RESULTS.name} to call the model again"
        )
    return call


def save_call(saved: dict, prompt: str, case: str, request: dict, resp) -> dict:
    """Turns the API response into a plain dict, with a copy of the request, and saves it right away."""
    call = {
        "id": resp.id,
        "model": request["model"],
        "prompt": prompt,
        "case": case,
        "answer": (resp.choices[0].message.content or "").strip().replace("\n", " "),
        "input_tokens": resp.usage.prompt_tokens,
        "output_tokens": resp.usage.completion_tokens,
        "cost": resp.usage.model_extra["cost"],
        "date": date.today().isoformat(),
        "request": json.loads(json.dumps(request)),
    }
    saved["calls"].append(call)
    RESULTS.write_text(json.dumps(saved, indent=2))  # save after every call
    return call


def main() -> None:
    saved = (
        json.loads(RESULTS.read_text())
        if RESULTS.exists()
        else {"date": date.today().isoformat(), "reasoning": REASONING, "calls": []}
    )
    for model in MODELS:
        for prompt in PROMPTS:
            for case in CASES:
                request = request_for(model, prompt, case)
                if saved_call(saved, prompt, case, request) is None:
                    save_call(saved, prompt, case, request, client().chat.completions.create(**request))

    print(f"Reasoning {'on' if REASONING else 'off'} ({saved['date']})")
    for model in MODELS:
        print(f"\n{model}")
        print("\n".join(report([c for c in saved["calls"] if c["model"] == model])))
    print(f"\nTotal cost: US$ {sum(c['cost'] for c in saved['calls']):.4f}")


if __name__ == "__main__":
    main()
