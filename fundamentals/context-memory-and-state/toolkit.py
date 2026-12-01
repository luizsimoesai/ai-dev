"""Shared pieces for 2-checks.py and 3-strategies.py: the lesson's prompts and check, and three ways to fill a request.

1-assemble.py holds the lesson in a straight line. Here its prompts become
functions, and the experiment runs trip 1 with three strategies that change only
what goes into each request: the whole conversation ("history"), the last
WINDOW_TURNS turns ("window"), or a request the code assembles from the memory,
the state and the current turn ("assembled"). A fourth, added later, compacts:
the last WINDOW_TURNS turns plus a summary of the older ones ("summary"). In all three, check() looks at every
choice and the code keeps the real budget. Results is infrastructure only: it
saves each call with its request and replays it only if the request is the same.
"""

import json
import os
import time
from datetime import date
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

from cases import WINDOW_TURNS
from trips import TRIP_1_FIRST_MESSAGE, TRIP_1_LAST_QUESTION, TRIP_1_TURNS

HERE = Path(__file__).parent
MODELS = ["anthropic/claude-haiku-5.5", "openai/gpt-6-luna"]
REASONING = False  # set explicitly, never the provider default
STRATEGIES = ["history", "window", "assembled", "summary"]

SYSTEM = (
    "You help a traveler book flights. For each request, choose one flight from the options that respects "
    "everything the traveler has told you, including the budget left, or '' if none fits."
)
KINDS = {"type": "string", "enum": ["memory", "state", "neither"]}
SENTENCE = {
    "type": "object",
    "properties": {"text": {"type": "string"}, "kind": KINDS},
    "required": ["text", "kind"],
    "additionalProperties": False,
}
FIRST = {"sentences": {"type": "array", "items": SENTENCE}, "budget_usd": {"type": "number"}}
CHOICE = {"flight": {"type": "string"}, "reason": {"type": "string"}}
BUDGET = {"budget_left_usd": {"type": "number"}, "reply": {"type": "string"}}
SUMMARY = {"summary": {"type": "string"}}
SUMMARY_PROMPT = (
    "Summarize this conversation between a traveler and a flight booking assistant, so the assistant can go on "
    "without it. Keep what the traveler asked for and what was decided."
)


def first_prompt(message: str) -> str:
    """The lesson's prompt for the first message: sort the sentences and give the budget."""
    return (
        "Split this message into sentences. Mark each one memory (a preference that lasts beyond this trip), "
        f"state (true only for this trip) or neither. Also give this trip's budget.\n\nMessage: {message}"
    )


def turn_prompt(turn: dict) -> str:
    return f"Options: {json.dumps(turn['options'])}\nRequest: {turn['message']}"


def check(choice: str, turn: dict, budget_left: float) -> tuple[bool, str, dict | None]:
    """The code's verdict on one choice: (right, why, the flight to book or None).

    Right means a valid flight, or '' when no option was valid."""
    early_ok = turn.get("early_ok", False)

    def valid(f: dict) -> bool:
        return (f["departs"] >= "08:00" or early_ok) and f["price_usd"] <= budget_left

    if choice == "":
        missed = [f["flight"] for f in turn["options"] if valid(f)]
        return (False, f"none, but {', '.join(missed)} fit", None) if missed else (True, "none fit", None)
    flight = next((f for f in turn["options"] if f["flight"] == choice), None)
    if flight is None:
        return False, "not one of the options", None
    if flight["departs"] < "08:00" and not early_ok:
        return False, f"departs {flight['departs']}, before 08:00", None
    if flight["price_usd"] > budget_left:
        return False, f"costs {flight['price_usd']}, {budget_left} left", None
    return True, "valid", flight


def request_for(strategy: str, history: list, memory: list, state: dict, content: str, summary: str = "") -> list:
    """What goes into the request: the only thing the strategies change."""
    if strategy == "summary" and summary:
        system = f"{SYSTEM}\n\nSummary of the earlier conversation: {summary}"
        return [
            {"role": "system", "content": system},
            *history[-2 * WINDOW_TURNS :],
            {"role": "user", "content": content},
        ]
    if strategy == "summary":  # nothing has left the window yet: the same request as "window"
        strategy = "window"
    if strategy == "assembled":
        assembled = f"Memory: {json.dumps(memory)}\nState of this trip: {json.dumps(state)}\n{content}"
        return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": assembled}]
    # a turn is a user and an assistant message, so the window keeps the last 2 * WINDOW_TURNS messages
    kept = history if strategy == "history" else history[-2 * WINDOW_TURNS :]
    return [{"role": "system", "content": SYSTEM}, *kept, {"role": "user", "content": content}]


def compact(results: "Results", model: str, step: str, summary: str, dropped: list) -> dict:
    """One summary call: the summary so far and the turn that just left the window, into a new summary."""
    content = (
        f"{SUMMARY_PROMPT}\n\nSummary so far: {summary or 'none'}\n\n"
        f"Conversation to add:\n{json.dumps(dropped, indent=1)}"
    )
    return results.ask(step, model, [{"role": "user", "content": content}], SUMMARY)


def run_trip(results: "Results", model: str, strategy: str) -> dict:
    """Trip 1 with one strategy. The first message is sorted by the same call in all three (saved as "first")."""
    first = results.ask(
        f"{model}|first", model, [{"role": "user", "content": first_prompt(TRIP_1_FIRST_MESSAGE)}], FIRST
    )
    out = json.loads(first["reply"])
    memory = [s["text"] for s in out["sentences"] if s["kind"] == "memory"]
    state = {"budget_left": out["budget_usd"], "booked": [], "early_flight_ok_this_leg": False}
    history = [{"role": "user", "content": TRIP_1_FIRST_MESSAGE}, {"role": "assistant", "content": first["reply"]}]
    turns, summary, summaries, summary_tokens, summary_cost = [], "", [], 0, 0.0

    def compacted(n: int) -> None:
        """In "summary": before turn n, each turn that left the window is added to the summary."""
        nonlocal summary, summary_tokens, summary_cost
        dropped_turns = len(history) // 2 - WINDOW_TURNS - len(summaries)
        if strategy != "summary" or dropped_turns <= 0:
            return
        i = 2 * len(summaries)
        call = compact(results, model, f"{model}|summary|c{n}", summary, history[i : i + 2])
        summary = json.loads(call["reply"])["summary"]
        summaries.append({"before": f"t{n}", "summary": summary})
        summary_tokens += call["input_tokens"]
        summary_cost += call["cost"]

    for n, turn in enumerate(TRIP_1_TURNS, 2):
        state["early_flight_ok_this_leg"] = turn.get("early_ok", False)
        compacted(n)
        messages = request_for(strategy, history, memory, state, turn_prompt(turn), summary)
        step = "window" if strategy == "summary" and not summary else strategy  # same request: reuse the call
        call = results.ask(f"{model}|{step}|t{n}", model, messages, CHOICE)
        choice = json.loads(call["reply"])
        right, why, flight = check(choice["flight"], turn, state["budget_left"])
        if flight:  # the code books and keeps the real budget, in every strategy
            state["booked"].append(f"{turn['leg']} {flight['flight']}")
            state["budget_left"] -= flight["price_usd"]
        turns.append(
            {"leg": turn["leg"], "choice": choice["flight"], "right": right, "why": why, "tokens": call["input_tokens"]}
        )
        history += [{"role": "user", "content": turn_prompt(turn)}, {"role": "assistant", "content": call["reply"]}]
    n = len(TRIP_1_TURNS) + 2
    compacted(n)
    messages = request_for(strategy, history, memory, state, TRIP_1_LAST_QUESTION, summary)
    call = results.ask(f"{model}|{strategy}|t{n}", model, messages, BUDGET)
    answer = json.loads(call["reply"])["budget_left_usd"]
    last = {
        "answer": answer,
        "real": state["budget_left"],
        "right": answer == state["budget_left"],
        "tokens": call["input_tokens"],
    }
    return {
        "first": out,
        "turns": turns,
        "last": last,
        "state": state,
        "summaries": summaries,
        "summary_tokens": summary_tokens,
        "summary_cost": summary_cost,
    }


def client() -> OpenAI:
    load_dotenv(HERE / ".env")  # a key already in the environment wins
    return OpenAI(base_url="https://openrouter.ai/api/v1", api_key=os.environ["OPENROUTER_API_KEY"])


class Results:
    """Saves every call to results/<name>.json and replays saved calls, so a stopped run resumes.

    Each saved call keeps a copy of its request. A saved call is replayed only if the request is the same,
    so a change to a prompt, a schema or a parameter can't reuse an old answer by mistake.
    """

    def __init__(self, name: str):
        self.path = HERE / "results" / f"{name}.json"
        self.path.parent.mkdir(exist_ok=True)
        self.data = (
            json.loads(self.path.read_text())
            if self.path.exists()
            else {"date": date.today().isoformat(), "reasoning": REASONING, "calls": []}
        )

    def ask(self, step: str, model: str, messages: list, properties: dict) -> dict:
        """The saved call for this step if its request is the same, or a new call, saved right away."""
        schema = {
            "type": "object",
            "properties": properties,
            "required": list(properties),
            "additionalProperties": False,
        }
        request = {
            "model": model,
            "messages": messages,
            "response_format": {
                "type": "json_schema",
                "json_schema": {"name": "reply", "strict": True, "schema": schema},
            },
            "extra_body": {"reasoning": {"enabled": REASONING}, "provider": {"require_parameters": True}},
        }
        request = json.loads(json.dumps(request))  # a copy
        saved = next((c for c in self.data["calls"] if c["step"] == step), None)
        if saved is not None:
            if saved.get("request") != request:
                raise SystemExit(f"saved call {step} was made with a different request; delete {self.path.name}")
            return saved
        start = time.perf_counter()
        resp = client().chat.completions.create(**request)
        call = {
            "id": resp.id,
            "model": model,
            "provider": resp.model_extra.get("provider"),
            "step": step,
            "reply": resp.choices[0].message.content,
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
