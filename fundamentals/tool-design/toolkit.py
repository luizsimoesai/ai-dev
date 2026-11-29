"""Shared pieces: the models, the tool calling loop and the saved results.

The loop is the one from fundamentals/tool-calling: the request carries
`tools`, the model replies with `tool_calls`, the code runs each one and sends
the result back as a "tool" message with the same tool_call_id.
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
MAX_STEPS = 6      # LLM calls per request, at most

SYSTEM = ("You are a travel assistant. You search flights with the tools; you never book. "
          "Prices are in US dollars. Only mention flights that the tools returned. "
          "Answer in two or three sentences.")


def client() -> OpenAI:
    load_dotenv(HERE / ".env")  # a key already in the environment wins
    return OpenAI(base_url="https://openrouter.ai/api/v1", api_key=os.environ["OPENROUTER_API_KEY"])


class Results:
    """Saves every call to results/<name>.json and replays saved calls, so a stopped run resumes."""

    def __init__(self, name: str):
        self.path = HERE / "results" / f"{name}.json"
        self.path.parent.mkdir(exist_ok=True)
        self.data = (json.loads(self.path.read_text()) if self.path.exists()
                     else {"date": date.today().isoformat(), "reasoning": REASONING, "calls": []})
        self.api = None

    def ask(self, model: str, step: str, messages: list, tools: list) -> dict:
        """The saved call for (model, step), or a new call to the model, saved right away."""
        saved = next((c for c in self.data["calls"] if (c["model"], c["step"]) == (model, step)), None)
        if saved:
            return saved
        self.api = self.api or client()
        start = time.perf_counter()
        resp = self.api.chat.completions.create(
            model=model, max_tokens=600, messages=messages, tools=tools,
            extra_body={"reasoning": {"enabled": REASONING}, "provider": {"require_parameters": True}})
        seconds = time.perf_counter() - start
        msg, choice = resp.choices[0].message, resp.choices[0]
        call = {"id": resp.id, "model": model, "provider": resp.model_extra.get("provider"), "step": step,
                "finish_reason": choice.finish_reason, "content": msg.content,
                "tool_calls": [{"id": tc.id, "type": "function",
                                "function": {"name": tc.function.name, "arguments": tc.function.arguments}}
                               for tc in (msg.tool_calls or [])],
                "input_tokens": resp.usage.prompt_tokens, "output_tokens": resp.usage.completion_tokens,
                "cost": resp.usage.model_extra["cost"], "seconds": round(seconds, 2),
                "date": date.today().isoformat()}
        self.data["calls"].append(call)
        self.path.write_text(json.dumps(self.data, indent=2))  # save after every call
        return call


def ask_with_tools(results: Results, model: str, label: str, request: str, tools: list, run_tool) -> dict:
    """The tool calling loop. Returns the answer, the tool calls made and the LLM calls used."""
    messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": request}]
    used, tool_log = [], []
    for step in range(1, MAX_STEPS + 1):
        call = results.ask(model, f"{label}-{step}", messages, tools)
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
