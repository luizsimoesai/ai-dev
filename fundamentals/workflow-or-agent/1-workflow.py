"""A workflow: the code decides every step; the model only writes the answer, in one call."""

import os
import re

from dotenv import load_dotenv
from openai import OpenAI

from handbook import DOCS  # the fictional handbook: four documents, each with its topics (data only)

load_dotenv()
client = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=os.environ["OPENROUTER_API_KEY"])
MODEL = "anthropic/claude-haiku-5.5"
NO_REASONING = {"reasoning": {"enabled": False}}  # set explicitly, never the provider default

not_covered = "The handbook does not cover this."
system = (
    "You answer employees' questions using only the handbook document below. Answer in at most "
    f"3 sentences. If the document does not answer the question, reply exactly: {not_covered}"
)
question = (
    "I'll work from Lisbon for two weeks next month. Can I get my coworking space reimbursed, and up to how much?"
)

# 1. Match (code): count the words of the question that are topics of each document
words = set(re.findall(r"[a-z]+", question.lower()))
scores = {name: len(words & doc["topics"]) for name, doc in DOCS.items()}
best = max(scores, key=scores.get)
print("Matches:", scores)

# 2. Gate (code): if no document matches, stop with the fixed reply, without calling the model
if scores[best] == 0:
    print("Answer:", not_covered)
else:
    # 3. Read (code): only the best-matching document
    document = DOCS[best]["text"]
    print("Reads:", best)

    # 4. Draft (the model): one call writes the answer from that document
    messages = [
        {"role": "system", "content": system},
        {"role": "user", "content": f"{document}\n\nQuestion: {question}"},
    ]
    response = client.chat.completions.create(model=MODEL, messages=messages, extra_body=NO_REASONING)
    print("Answer:", response.choices[0].message.content)
