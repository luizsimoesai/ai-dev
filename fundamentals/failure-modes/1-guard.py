"""Failure modes and safeguards: the code checks every tool call before it runs, and stops the loop with a reason."""

import json
import os

from dotenv import load_dotenv
from openai import OpenAI

from project_tools import FILES, PARAMS, READS, TOOLS, read_file  # the tools of earlier notes, for project/

load_dotenv()
client = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=os.environ["OPENROUTER_API_KEY"])
MODEL = "anthropic/claude-haiku-5.5"
NO_REASONING = {"reasoning": {"enabled": False}}  # set explicitly, never the provider default
MAX_TOOLS = 8  # tools run per request, at most: work, not only model calls
MAX_TOKENS = 20_000  # input tokens per request, at most: cost
RISK = {"read_file": "low", "search_code": "low", "run_tests": "low", "propose_edit": "medium"}


# 1. The guard: before any tool runs, the code checks the call and rates its risk, by tool and by argument
def guard(name: str, args: dict) -> tuple[str | None, str]:
    if name not in RISK:
        return f"Error: no tool {name!r}. Tools: {sorted(RISK)}.", ""
    if sorted(args) != PARAMS[name]:
        return f"Error: {name} takes exactly {PARAMS[name]}.", ""
    if "path" in args and args["path"] not in FILES and not (name == "run_tests" and args["path"] == "tests"):
        return f"Error: no file {args['path']!r} in the project. Files: {FILES}.", ""
    if name == "propose_edit" and read_file(args["path"]).count(args["old_text"]) != 1:
        return "Error: old_text must appear exactly once in the file.", ""
    if name == "propose_edit" and args["path"].startswith("tests/"):
        return None, "high"  # deleting a test or changing an assertion can hide the bug instead of fixing it
    return None, RISK[name]


system = (
    "You are a coding assistant for the Python project 'invoices'. Use the tools to look at the code and run "
    "the tests. You can't change files: propose_edit only proposes a change, and the user approves it."
)
messages = [{"role": "system", "content": system}]
messages.append({"role": "user", "content": "tests/test_shipping.py fails. Find the cause and propose a fix."})

# 2. The loop of the agent-loop note, with three limits: tools run, input tokens and calls that repeat
stop_reason, proposed, seen, tools_run, tokens = "answer", None, {}, 0, 0
while stop_reason == "answer" and not proposed:
    if tokens >= MAX_TOKENS:
        stop_reason = "max_tokens"
        break
    response = client.chat.completions.create(model=MODEL, messages=messages, tools=TOOLS, extra_body=NO_REASONING)
    tokens += response.usage.prompt_tokens
    message = response.choices[0].message
    if not message.tool_calls:
        break
    messages.append(message)
    for call in message.tool_calls:
        name, args = call.function.name, json.loads(call.function.arguments)
        error, risk = guard(name, args)
        print(f"{name}({args}) -> {error or risk + ' risk'}")
        if error:  # refused: the model gets an error that says what is valid
            messages.append({"role": "tool", "tool_call_id": call.id, "content": error})
        elif risk != "low":  # a write: proposed, never run
            proposed = {"tool": name, "args": args, "risk": risk}
        elif tools_run == MAX_TOOLS:
            stop_reason = "max_tools"
            break
        else:
            result, key = READS[name](**args), (name, json.dumps(args, sort_keys=True))
            tools_run += 1
            if seen.get(key) == result:  # nothing was written, so the same call can't bring anything new
                stop_reason = "no_progress"
                break
            seen[key] = result
            messages.append({"role": "tool", "tool_call_id": call.id, "content": result})

# 3. Stop: the reason, the work and the cost, as data; a high-risk proposal carries an explicit warning
print(f"Stop reason: {'needs_approval' if proposed else stop_reason}; {tools_run} tools run, {tokens} input tokens")
if proposed:
    print("Proposed, not run:", proposed)
    if proposed["risk"] == "high":
        print("WARNING: this changes a test. Deleting a test or an assertion can hide the bug instead of fixing it.")
elif stop_reason == "answer":
    print("Answer:", message.content)
