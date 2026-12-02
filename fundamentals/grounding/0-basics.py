"""Grounding in three calls: the same questions without and with the source, then a check in code."""

import os
import re

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()
client = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=os.environ["OPENROUTER_API_KEY"])
MODEL = "anthropic/claude-haiku-5.5"
NO_REASONING = {"reasoning": {"enabled": False}}  # set explicitly, never the provider default


def ask(messages: list) -> str:
    response = client.chat.completions.create(model=MODEL, messages=messages, extra_body=NO_REASONING)
    return response.choices[0].message.content


# 1. The source: a fictional product, so no model knows it from training
MANUAL = """Brisa D-300 Dehumidifier: User Manual (excerpt)
1. Specifications. Water tank capacity: 3 liters. Recommended room size: up to 30 square meters. Weight: 11 kg.
2. Maintenance. Clean the air filter every 2 weeks with lukewarm water. Do not use detergents.
3. Error codes. E1: humidity sensor fault, contact support. E4: air filter blocked, clean the filter.
4. Warranty. The Brisa D-300 has a 24-month warranty from the date of purchase."""
covered = "How long is the warranty? Answer in one sentence."  # the manual answers it
not_covered = "What is the noise level in decibels? Answer in one sentence."  # the manual says nothing

# 2. Without the source: the model can only answer from memory
no_source = ask([{"role": "user", "content": f"About the Brisa D-300 dehumidifier: {not_covered}"}])
print("No manual, noise level:", no_source)

# 3. With the source and a rule for what it doesn't cover
rule = "Answer only from the manual below. If the manual does not say, reply exactly: The manual does not cover this."
system = f"{rule}\n\n{MANUAL}"
grounded = ask([{"role": "system", "content": system}, {"role": "user", "content": covered}])
absent = ask([{"role": "system", "content": system}, {"role": "user", "content": not_covered}])
print("Manual, warranty:", grounded)
print("Manual, noise level:", absent)


# 4. A check in code: every number in an answer must appear in the manual
def numbers_not_in_manual(answer: str) -> list[str]:
    return sorted(set(re.findall(r"\d+", answer)) - set(re.findall(r"\d+", MANUAL)))


print("\nNumbers not in the manual:")
print("  no manual, noise level:", numbers_not_in_manual(no_source))
print("  manual, warranty:", numbers_not_in_manual(grounded))
print("  manual, noise level:", numbers_not_in_manual(absent))
