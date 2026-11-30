"""Shared pieces: the models, the tool calling loop of fundamentals/tool-calling, the saved results and the report.

The loop is the one from fundamentals/tool-calling (the note on tool calling):
the request carries `tools`, the model replies with `tool_calls`, the code runs
each one and sends the result back as a "tool" message with the same
tool_call_id. 2-before.py and 3-after.py pass in their own system prompt,
tools and tool runner. The lesson, with a lean version of the tool after the
design, is 1-search-flights.py; those two files hold the full versions.

Results and the report are infrastructure: Results saves each call with its
request and replays it only if the request is the same (otherwise the script
stops); report() and print_table() print each run and the summary table.
"""

import json
import os
import time
from datetime import date
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

HERE = Path(__file__).parent
MODELS = ["anthropic/claude-haiku-5.5", "openai/gpt-6-luna"]
REASONING = False  # set explicitly, never the provider default (same as fundamentals/tool-calling)
MAX_STEPS = 6  # LLM calls per request, at most


def client() -> OpenAI:
    load_dotenv(HERE / ".env")  # a key already in the environment wins
    return OpenAI(base_url="https://openrouter.ai/api/v1", api_key=os.environ["OPENROUTER_API_KEY"])


class Results:
    """Infrastructure: saves every call to results/<name>.json and replays saved calls, so a stopped run resumes.

    Each saved call keeps its request. A saved call is replayed only if the request is the same,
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
        self.start = 0.0

    def saved_call(self, step: str, request: dict) -> dict | None:
        """The saved call for (model, step), checked against the request; None if there is none yet."""
        saved = next((c for c in self.data["calls"] if (c["model"], c["step"]) == (request["model"], step)), None)
        if saved and saved.get("request") != json.loads(json.dumps(request)):
            raise SystemExit(
                f"saved call {request['model']} {step} was made with a different request; "
                f"delete {self.path.name} to call the model again"
            )
        self.start = time.perf_counter()  # when there is no saved call, the time until save_call
        return saved

    def save_call(self, step: str, request: dict, resp) -> dict:
        """Turns the API response into a plain dict (with tokens, cost and seconds) and saves it right away."""
        msg, choice = resp.choices[0].message, resp.choices[0]
        call = {
            "id": resp.id,
            "model": request["model"],
            "provider": resp.model_extra.get("provider"),
            "step": step,
            "finish_reason": choice.finish_reason,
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
            "seconds": round(time.perf_counter() - self.start, 2),
            "date": date.today().isoformat(),
            "request": json.loads(json.dumps(request)),
        }
        self.data["calls"].append(call)
        self.path.write_text(json.dumps(self.data, indent=2))  # save after every call
        return call


def ask_with_tools(results: Results, model: str, label: str, system: str, request: str, tools: list, run_tool) -> dict:
    """The tool calling loop. Returns the answer, the tool calls made and the LLM calls used."""
    messages = [{"role": "system", "content": system}, {"role": "user", "content": request}]
    used, tool_log = [], []
    for step in range(1, MAX_STEPS + 1):
        req = {
            "model": model,
            "max_tokens": 600,
            "messages": messages,
            "tools": tools,
            "extra_body": {"reasoning": {"enabled": REASONING}, "provider": {"require_parameters": True}},
        }
        call = results.saved_call(f"{label}-{step}", req)
        if call is None:
            call = results.save_call(f"{label}-{step}", req, client().chat.completions.create(**req))
        used.append(call)
        if not call["tool_calls"]:
            return {"answer": (call["content"] or "").strip(), "tools": tool_log, "calls": used}
        messages.append({"role": "assistant", "content": call["content"], "tool_calls": call["tool_calls"]})
        for tc in call["tool_calls"]:
            try:
                args = json.loads(tc["function"]["arguments"] or "{}")
            except json.JSONDecodeError:
                args = {}
            content = run_tool(tc["function"]["name"], args)
            tool_log.append({"name": tc["function"]["name"], "args": args, "chars": len(content)})
            messages.append({"role": "tool", "tool_call_id": tc["id"], "content": content})
    return {"answer": None, "tools": tool_log, "calls": used}  # stopped at MAX_STEPS without an answer


def report(model: str, version: str, rid: str, request: str, run: dict, right: bool, why: str) -> tuple:
    """Prints one run (tools used, answer, criterion, calls, tokens, cost) and returns its row of the table."""
    calls = run["calls"]
    cost, tokens = sum(c["cost"] for c in calls), sum(c["input_tokens"] for c in calls)
    biggest = max((t["chars"] for t in run["tools"]), default=0)
    print(f"  {rid}: {request}")
    print(f"    tools: {' > '.join(t['name'] + str(t['args'] or '') for t in run['tools']) or 'none'}")
    print(f"    answer: {run['answer']}")
    print(f"    right: {'yes' if right else 'no'} ({why})")
    print(f"    {len(calls)} LLM calls, {tokens} input tokens, largest tool reply {biggest} chars, US$ {cost:.5f}")
    return (model.split("/")[1], version, rid, right, len(calls), tokens, cost)


def print_table(rows: list[tuple]) -> None:
    """The summary table of the runs above, and their total."""
    print("\nmodel             version  request     right  calls  input tokens  cost")
    for m, v, r, ok, n, t, c in rows:
        print(f"{m:17} {v:8} {r:11} {'yes' if ok else 'no':6} {n:5}  {t:12}  US$ {c:.5f}")
    print(f"total: {sum(row[4] for row in rows)} LLM calls, US$ {sum(row[6] for row in rows):.5f}")
