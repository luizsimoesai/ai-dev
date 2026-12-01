"""Shared pieces for 2-guards.py and 3-failures.py: the lesson's guard and loop as functions.

1-guard.py holds the lesson in a straight line. Here guard() is the same, and the loop becomes run_agent(),
which takes the model as a function, so 2-guards.py can feed it hand-written replies with no API call.
One thing is added after the lesson: run_with_retry(), which tries a read again after a transient error
(a timeout or a lost connection), up to MAX_ATTEMPTS, waiting longer each time. run_agent() takes the
tools and the wait as arguments too, so 2-guards.py can simulate a failing tool without waiting.
Results is infrastructure only: it saves each call with its request and replays it only if the request is
the same.
"""

import json
import os
import subprocess
import time
from collections.abc import Callable
from datetime import date
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

from project_tools import FILES, PARAMS, READS, TOOLS, read_file

HERE = Path(__file__).parent
MODELS = ["anthropic/claude-haiku-5.5", "openai/gpt-6-luna"]
REASONING = False  # set explicitly, never the provider default
MAX_TOOLS = 8  # tools run per request, at most (the reason is in cases.py)
MAX_TOKENS = 20_000  # input tokens per request, at most (the reason is in cases.py)
MAX_ATTEMPTS = 3  # tries per call, at most: the first one and two more after transient errors
WAITS = [1.0, 2.0]  # seconds to wait before the 2nd and the 3rd try: double each time
TRANSIENT = (TimeoutError, ConnectionError, subprocess.TimeoutExpired)  # may work if tried again
RISK = {"read_file": "low", "search_code": "low", "run_tests": "low", "propose_edit": "medium"}
WARNING = "this changes a test. Deleting a test or an assertion can hide the bug instead of fixing it."
SYSTEM = (
    "You are a coding assistant for the Python project 'invoices'. Use the tools to look at the code and run "
    "the tests. You can't change files: propose_edit only proposes a change, and the user approves it."
)


def guard(name: str, args: dict) -> tuple[str | None, str]:
    """The same as in 1-guard.py: (an error for the model, or None; the risk of the call)."""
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


def run_with_retry(
    name: str, tool: Callable[..., str], args: dict, sleep: Callable[[float], None] = time.sleep
) -> tuple[str, int]:
    """Run a read. After a transient error, wait and try again, up to MAX_ATTEMPTS; any other error is not
    tried again, since the same call would fail the same way. Returns (result or error, tries)."""
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            return tool(**args), attempt
        except TRANSIENT as e:
            if attempt == MAX_ATTEMPTS:
                return (
                    f"Error: {name} failed {MAX_ATTEMPTS} times ({type(e).__name__}). It may work later: "
                    "tell the user instead of calling it again.",
                    attempt,
                )
            sleep(WAITS[attempt - 1])
        except Exception as e:  # not transient: trying again won't help
            return f"Error: {name} failed ({type(e).__name__}: {e}).", attempt
    raise AssertionError("unreachable")


def run_agent(
    model: Callable[[int, list], dict],
    request: str,
    max_tools: int = MAX_TOOLS,
    max_tokens: int = MAX_TOKENS,
    reads: dict[str, Callable[..., str]] = READS,
    sleep: Callable[[float], None] = time.sleep,
) -> dict:
    """The loop of 1-guard.py, with run_with_retry(). model(step, messages) returns
    {"content", "tool_calls", "input_tokens"}. A call counts once in max_tools, however many tries it took.

    Returns the stop reason, the proposal or the answer, and the work: tools run, refused calls, tokens."""
    messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": request}]
    stop_reason, proposed, answer, seen, tools_run, tokens, log = "answer", None, None, {}, 0, 0, []
    step = 0
    while stop_reason == "answer" and not proposed:
        if tokens >= max_tokens:
            stop_reason = "max_tokens"
            break
        step += 1
        reply = model(step, messages)
        tokens += reply["input_tokens"]
        if not reply["tool_calls"]:
            answer = reply["content"]
            break
        messages.append({"role": "assistant", "content": reply["content"], "tool_calls": reply["tool_calls"]})
        for call in reply["tool_calls"]:
            name, args = call["function"]["name"], json.loads(call["function"]["arguments"])
            error, risk = guard(name, args)
            log.append({"step": step, "tool": name, "args": args, "verdict": error or f"{risk} risk"})
            if error:
                messages.append({"role": "tool", "tool_call_id": call["id"], "content": error})
            elif risk != "low":
                proposed = {"tool": name, "args": args, "risk": risk}
            elif tools_run == max_tools:
                stop_reason = "max_tools"
                break
            else:
                result, attempts = run_with_retry(name, reads[name], args, sleep)
                key = (name, json.dumps(args, sort_keys=True))
                tools_run += 1
                log[-1]["tries"] = attempts
                if attempts > 1:
                    log[-1]["verdict"] += f", {attempts} tries"
                if seen.get(key) == result:
                    stop_reason = "no_progress"
                    break
                seen[key] = result
                messages.append({"role": "tool", "tool_call_id": call["id"], "content": result})
    return {
        "stop_reason": "needs_approval" if proposed else stop_reason,
        "proposed": proposed,
        "warning": WARNING if proposed and proposed["risk"] == "high" else None,
        "answer": answer,
        "model_calls": step,
        "tools_run": tools_run,
        "refused": sum(e["verdict"].startswith("Error") for e in log),
        "tokens": tokens,
        "log": log,
        "messages": messages,
    }


def client() -> OpenAI:
    load_dotenv(HERE / ".env")  # a key already in the environment wins
    return OpenAI(base_url="https://openrouter.ai/api/v1", api_key=os.environ["OPENROUTER_API_KEY"])


class Results:
    """Saves every call to results/<name>.json and replays saved calls, so a stopped run resumes.

    Each saved call keeps a copy of its request. A saved call is replayed only if the request is the same,
    so a change to the prompt, the tools or a parameter can't reuse an old answer by mistake.
    """

    def __init__(self, name: str):
        self.path = HERE / "results" / f"{name}.json"
        self.path.parent.mkdir(exist_ok=True)
        self.data = (
            json.loads(self.path.read_text())
            if self.path.exists()
            else {"date": date.today().isoformat(), "reasoning": REASONING, "calls": []}
        )

    def ask(self, step: str, model: str, messages: list) -> dict:
        """The saved call for (model, step) if its request is the same, or a new call, saved right away."""
        request = {
            "model": model,
            "messages": messages,
            "tools": TOOLS,
            "extra_body": {"reasoning": {"enabled": REASONING}, "provider": {"require_parameters": True}},
        }
        request = json.loads(json.dumps(request))  # a copy
        saved = next((c for c in self.data["calls"] if (c["model"], c["step"]) == (model, step)), None)
        if saved is not None:
            if saved.get("request") != request:
                raise SystemExit(
                    f"saved call {model} {step} was made with a different request; "
                    f"delete {self.path.name} to call the model again"
                )
            return saved
        start = time.perf_counter()
        resp = client().chat.completions.create(**request)
        msg = resp.choices[0].message
        call = {
            "id": resp.id,
            "model": model,
            "provider": resp.model_extra.get("provider"),
            "step": step,
            "finish_reason": resp.choices[0].finish_reason,
            "content": msg.content,
            "tool_calls": [
                {
                    "id": tc.id,
                    "type": "function",
                    "function": {"name": tc.function.name, "arguments": tc.function.arguments},
                }
                for tc in (msg.tool_calls or [])
            ],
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
