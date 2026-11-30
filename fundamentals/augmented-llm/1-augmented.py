"""The augmented LLM: one model with retrieval, a tool and memory, each one added by your code."""

import os
import re
import subprocess
import sys
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

from assistant import PROJECT, project_files  # the fictional shortlinks project and its files (data only)

load_dotenv()
client = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=os.environ["OPENROUTER_API_KEY"])
MODEL = "anthropic/claude-haiku-5.5"
NO_REASONING = {"reasoning": {"enabled": False}}  # set explicitly, never the provider default
system = "You are a coding assistant for the shortlinks project. Be brief."


def ask(messages: list) -> str:
    response = client.chat.completions.create(model=MODEL, messages=messages, extra_body=NO_REASONING)
    return response.choices[0].message.content


# 1. Retrieval: the code finds the file with the most words of the question and puts it in the request
question = "What is the maximum length of a custom slug, and which function checks it?"
files = project_files()
words = set(re.findall(r"[a-z]+", question.lower()))
best = max(files, key=lambda path: len(words & set(re.findall(r"[a-z]+", files[path].lower()))))
print("Retrieved:", best)
context = f"File {best}:\n{files[best]}\n\n{question}"  # the retrieved file goes in with the question
print("Answer:", ask([{"role": "system", "content": system}, {"role": "user", "content": context}]))

# 2. A tool: the model can ask for the tests; the code runs them and sends the output back
messages = [
    {"role": "system", "content": f"{system} To run the project's tests, reply exactly: run_tests"},
    {"role": "user", "content": "Do the shortlinks tests pass? If not, which test fails?"},
]
reply = ask(messages)
print("\nThe model replies:", reply)
if reply.strip() == "run_tests":
    tests = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "--tb=no"], cwd=PROJECT, capture_output=True, text=True
    )
    messages += [{"role": "assistant", "content": reply}, {"role": "user", "content": f"Test output:\n{tests.stdout}"}]
    print("Answer:", ask(messages))

# 3. Memory: the code saves a note in one conversation and puts it back in the next one
memory = Path("memory.txt")
memory.write_text("Every new function name starts with the prefix sl_, as in sl_new_slug.")  # session 1
request = "Write a function that removes the expired links from a list, using is_expired from shortlinks.expiry."
remembered = f"{system}\n\nWhat you remember about this project: {memory.read_text()}"  # session 2, a new conversation
print("\nAnswer:", ask([{"role": "system", "content": remembered}, {"role": "user", "content": request}]))
