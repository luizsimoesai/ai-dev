"""The cost and the wait of one call: tokens x price, the cost the API reports, and the time."""

import os
import time

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()
client = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=os.environ["OPENROUTER_API_KEY"])
MODEL = "anthropic/claude-haiku-5.5"
NO_REASONING = {"reasoning": {"enabled": False}}  # set explicitly, never the provider default
PRICE_IN, PRICE_OUT = 0.10, 0.50  # US$ per million tokens, list price on 2026-12-02 (1-prices.py)

# 1. The request: the whole 3-month statement (199 made-up transactions) goes in with the question
statement = open("statement-3m.csv").read()
question = "How much did I spend on groceries in October 2026? Reply with the number only."
messages = [{"role": "user", "content": f"My bank statement (CSV):\n\n{statement}\n\n{question}"}]

# 2. The call, timed from the request to the full answer
start = time.perf_counter()
response = client.chat.completions.create(model=MODEL, messages=messages, extra_body=NO_REASONING)
seconds = time.perf_counter() - start
print("Answer:", response.choices[0].message.content)

# 3. The bill is in the tokens: what went in and what came out
usage = response.usage
print(f"Tokens: {usage.prompt_tokens:,} in, {usage.completion_tokens:,} out")

# 4. Cost by hand: input tokens x input price + output tokens x output price
estimate = (usage.prompt_tokens * PRICE_IN + usage.completion_tokens * PRICE_OUT) / 1_000_000
print(f"List price x tokens: US$ {estimate:.5f}")

# 5. The cost the API reports for this call (OpenRouter's usage.cost), and the wait
print(f"Cost reported:       US$ {usage.model_extra['cost']:.5f}")
print(f"Time: {seconds:.1f} s")
