"""Evaluator-optimizer: one LLM writes a reply, your code and a second LLM check it, and the loop repeats."""

import json
import os
import re

from dotenv import load_dotenv
from openai import OpenAI

from tickets import POLICY, TICKETS  # the store's returns policy and fictional support tickets (data only)

load_dotenv()
client = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=os.environ["OPENROUTER_API_KEY"])
MODEL = "anthropic/claude-haiku-5.5"
NO_REASONING = {"reasoning": {"enabled": False}}  # set explicitly, never the provider default
MAX_ROUNDS = 3  # the loop's limit lives in code
ticket = TICKETS["wrong_date"]
record = ticket["record"]
case = f"Policy:\n{POLICY}\n\nOrder record: {json.dumps(record)}\n\nCustomer: {ticket['message']}"


def ask(system: str, messages: list, name: str, properties: dict) -> dict:
    schema = {"type": "object", "properties": properties, "required": list(properties), "additionalProperties": False}
    response = client.chat.completions.create(
        model=MODEL,
        messages=[{"role": "system", "content": system}, *messages],
        response_format={"type": "json_schema", "json_schema": {"name": name, "strict": True, "schema": schema}},
        extra_body={**NO_REASONING, "provider": {"require_parameters": True}},  # only providers that honor the schema
    )
    return json.loads(response.choices[0].message.content)


# 1. The generator: a reply under clear rules, and the decision it takes
write_prompt = (
    "You answer support tickets for an online store, following its returns policy. "
    "Cite only dates and amounts from the order record: dates as YYYY-MM-DD, amounts as 0.00 dollars. "
    "At most 120 words. The last line starts with 'Next step:' and says what happens next."
)
DECISIONS = ["full_refund", "store_credit", "replacement_or_refund", "no_refund"]
reply = {"decision": {"type": "string", "enum": DECISIONS}, "reply": {"type": "string"}}


# 2. The code checks what it can: dates, amounts, length and the next step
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


# 3. The evaluator: a verdict on every criterion, the code's four included; only tone and policy count
review_prompt = (
    "You review a support reply before it is sent. For each criterion, say if the reply passes and, if not, "
    "what to change. dates: only dates from the order record, the delivery date included. amounts: only the "
    "item price, the shipping fee or their sum. length: at most 120 words. next_step: the last line starts "
    "with 'Next step:'. tone: polite and clear, no blame. policy: the decision and everything the reply "
    "offers follow the policy for this order."
)
verdict = {
    "type": "object",
    "properties": {"pass": {"type": "boolean"}, "feedback": {"type": "string"}},
    "required": ["pass", "feedback"],
    "additionalProperties": False,
}
CRITERIA = ["dates", "amounts", "length", "next_step", "tone", "policy"]

# 4. The loop: it stops when the code and the evaluator both approve, or after MAX_ROUNDS
messages = [{"role": "user", "content": case}]
for n in range(1, MAX_ROUNDS + 1):
    draft = ask(write_prompt, messages, "reply", reply)
    problems = code_check(draft["reply"], record)
    shown = f"{case}\n\nDecision: {draft['decision']}\nReply:\n{draft['reply']}"
    review = ask(review_prompt, [{"role": "user", "content": shown}], "review", {c: verdict for c in CRITERIA})
    print(f"\nRound {n}, decision {draft['decision']}:\n{draft['reply']}")
    print(f"  code failed: {sorted(problems) or 'nothing'}")
    print(f"  evaluator failed: {[c for c in CRITERIA if not review[c]['pass']] or 'nothing'}")
    problems |= {c: review[c]["feedback"] for c in ("tone", "policy") if not review[c]["pass"]}
    if not problems:
        print(f"\nPassed in round {n}.")
        break
    revise = f"Revise the reply. Fix these problems: {json.dumps(problems)}"
    messages += [{"role": "assistant", "content": json.dumps(draft)}, {"role": "user", "content": revise}]
else:
    print(f"\nStopped after {MAX_ROUNDS} rounds without passing.")
