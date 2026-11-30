"""Shared pieces for the experiments: the lesson's prompts, schemas and code check, the models and Results.

1-refine.py, the lesson, doesn't import this file. The prompts, the schemas and
code_check() are the lesson's, moved here so 2-checks.py and 3-loop.py use the
same ones. Results saves each call with its request and replays it only if the
request is the same.
"""

import json
import os
import re
import time
from datetime import date
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

HERE = Path(__file__).parent
MODELS = ["anthropic/claude-haiku-5.5", "openai/gpt-6-luna"]
REASONING = False  # set explicitly, never the provider default
MAX_ROUNDS = 3

WRITE_PROMPT = (
    "You answer support tickets for an online store, following its returns policy. "
    "Cite only dates and amounts from the order record: dates as YYYY-MM-DD, amounts as 0.00 dollars. "
    "At most 120 words. The last line starts with 'Next step:' and says what happens next."
)
DECISIONS = ["full_refund", "store_credit", "replacement_or_refund", "no_refund"]
REPLY = {"decision": {"type": "string", "enum": DECISIONS}, "reply": {"type": "string"}}
REVIEW_PROMPT = (
    "You review a support reply before it is sent. For each criterion, say if the reply passes and, if not, "
    "what to change. dates: only dates from the order record, the delivery date included. amounts: only the "
    "item price, the shipping fee or their sum. length: at most 120 words. next_step: the last line starts "
    "with 'Next step:'. tone: polite and clear, no blame. policy: the decision and everything the reply "
    "offers follow the policy for this order."
)
VERDICT = {
    "type": "object",
    "properties": {"pass": {"type": "boolean"}, "feedback": {"type": "string"}},
    "required": ["pass", "feedback"],
    "additionalProperties": False,
}
CRITERIA = ["dates", "amounts", "length", "next_step", "tone", "policy"]
CODE_CRITERIA = CRITERIA[:4]  # what the code checks; tone and policy are left to the evaluator


def code_check(text: str, record: dict) -> dict[str, str]:
    """What's wrong, by criterion; empty if the reply passes."""
    problems = {}
    dates = set(re.findall(r"\d{4}-\d{2}-\d{2}", text))
    if record["delivered"] not in dates or dates - {record["ordered"], record["delivered"]}:
        problems["dates"] = f"Cite the delivery date, {record['delivered']}, and no date outside the order record."
    price, shipping = float(record["price"]), float(record["shipping"])
    money = r"\$ ?(\d+(?:\.\d+)?)|(\d+(?:\.\d+)?) ?dollars?\b|(\d+\.\d{2})\b"  # $49, 49 dollar(s), 49.00
    amounts = {float(next(g for g in m if g)) for m in re.findall(money, text)}
    if amounts - {price, shipping, round(price + shipping, 2)}:
        problems["amounts"] = "Cite only the item price, the shipping fee or their sum."
    if len(text.split()) > 120:
        problems["length"] = f"Cut the reply to 120 words; it has {len(text.split())}."
    last = text.strip().splitlines()[-1] if text.strip() else ""
    if not last.startswith("Next step:") or len(last.split()) < 4:
        problems["next_step"] = "End with a line that starts with 'Next step:' and says what happens next."
    return problems


def wrong_facts(text: str, record: dict) -> list[str]:
    """Dates and amounts in the reply that aren't in the order record: errors of fact, not of format or omission.

    The same patterns as code_check(); a date written out, such as "November 5", isn't seen.
    """
    dates = set(re.findall(r"\d{4}-\d{2}-\d{2}", text)) - {record["ordered"], record["delivered"]}
    price, shipping = float(record["price"]), float(record["shipping"])
    money = r"\$ ?(\d+(?:\.\d+)?)|(\d+(?:\.\d+)?) ?dollars?\b|(\d+\.\d{2})\b"
    amounts = {float(next(g for g in m if g)) for m in re.findall(money, text)}
    amounts -= {price, shipping, round(price + shipping, 2)}
    return sorted(dates) + [f"{a:.2f}" for a in sorted(amounts)]


def case_for(ticket: dict, policy: str) -> str:
    return f"Policy:\n{policy}\n\nOrder record: {json.dumps(ticket['record'])}\n\nCustomer: {ticket['message']}"


def request_for(model: str, system: str, messages: list, name: str, properties: dict) -> dict:
    schema = {"type": "object", "properties": properties, "required": list(properties), "additionalProperties": False}
    return {
        "model": model,
        "max_tokens": 1000,
        "messages": [{"role": "system", "content": system}, *messages],
        "response_format": {"type": "json_schema", "json_schema": {"name": name, "strict": True, "schema": schema}},
        "extra_body": {"reasoning": {"enabled": REASONING}, "provider": {"require_parameters": True}},
    }


def client() -> OpenAI:
    load_dotenv(HERE / ".env")  # a key already in the environment wins
    return OpenAI(base_url="https://openrouter.ai/api/v1", api_key=os.environ["OPENROUTER_API_KEY"])


class Results:
    """Saves every call to results/<name>.json and replays saved calls, so a stopped run resumes.

    Each saved call keeps a copy of its request. A saved call is replayed only if the request is the same,
    so a change to the prompt, the schema or a parameter can't reuse an old answer by mistake.
    """

    def __init__(self, name: str):
        self.path = HERE / "results" / f"{name}.json"
        self.path.parent.mkdir(exist_ok=True)
        self.data = (
            json.loads(self.path.read_text())
            if self.path.exists()
            else {"date": date.today().isoformat(), "reasoning": REASONING, "calls": []}
        )

    def ask(self, step: str, request: dict) -> dict:
        """The saved call for (model, step) if its request is the same, or a new call to the model, saved right away."""
        request = json.loads(json.dumps(request))  # a copy
        saved = next((c for c in self.data["calls"] if (c["model"], c["step"]) == (request["model"], step)), None)
        if saved is not None:
            if saved.get("request") != request:
                raise SystemExit(
                    f"saved call {request['model']} {step} was made with a different request; "
                    f"delete {self.path.name} to call the model again"
                )
            return saved
        start = time.perf_counter()
        resp = client().chat.completions.create(**request)
        call = {
            "id": resp.id,
            "model": request["model"],
            "provider": resp.model_extra.get("provider"),
            "step": step,
            "reply": (resp.choices[0].message.content or "").strip(),
            "input_tokens": resp.usage.prompt_tokens,
            "output_tokens": resp.usage.completion_tokens,
            "cost": resp.usage.model_extra["cost"],
            "seconds": round(time.perf_counter() - start, 2),
            "date": date.today().isoformat(),
            "request": request,
        }
        self.data["calls"].append(call)
        self.path.write_text(json.dumps(self.data, indent=2))  # save after every call
        return call
