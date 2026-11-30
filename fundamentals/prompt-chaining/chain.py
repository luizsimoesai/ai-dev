"""Shared pieces: the report, the checks and the saved results.

The report is fictional (report.md): a quarterly report of a library network.
It has a trap on purpose: section 2 gives a preliminary figure (digital loans
grew 18%), and Appendix A corrects it (14%).

1-chain.py, the lesson, imports only REPORT. The experiments, 2-one-call.py
and 3-chain.py, each hold their instructions, their calls and, in the chain,
the gate. Here are the data
(REPORT), the checks the summaries are graded with, and the infrastructure:
client() reads the key, and Results saves each call with its request and
replays it only if the request is the same (otherwise the script stops).
"""

import json
import os
import re
import time
from datetime import date
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

HERE = Path(__file__).parent
MODELS = ["anthropic/claude-haiku-5.5", "openai/gpt-6-luna"]
REASONING = False  # set explicitly, never the provider default (same as the earlier notes)
REPORT = (HERE / "report.md").read_text()


# ---------------------------------------------------------------- the checks (written before the first run)
#
# Criterion 1: every number in the final summary appears in the report, with
#   thousands separators removed on both sides (48,200 = 48200). A number that
#   is not in the report is NOT counted as an automatic error: it goes to a
#   separate list, reviewed by hand and reported apart, because it may be
#   derived (a percentage, a difference, a rounding) rather than made up.
# Criterion 2: if the summary mentions the growth in digital loans, it uses
#   the corrected figure (14%), not the preliminary one (18%). Mentioning 18%
#   is an error; mentioning neither is reported as "not mentioned"; mentioning
#   both goes to review by hand (it may be explaining the correction).
# Criterion 3 (chain only): the gate's decisions are reported (kept and
#   dropped points), and every dropped point is reviewed by hand: a paraphrase
#   of the report, or something the report does not say.


def numbers(text: str) -> list[str]:
    """Numbers in a text, thousands separators removed: '48,200' -> '48200', '14%' -> '14', '21:00' -> '21', '00'."""
    found = re.findall(r"\d+(?:,\d{3})*(?:\.\d+)?", text)
    return [n.replace(",", "") for n in found]


REPORT_NUMBERS = set(numbers(REPORT))


def check_numbers(summary: str) -> list[str]:
    """Criterion 1: the numbers of the summary that are not in the report (to review by hand)."""
    return sorted({n for n in numbers(summary) if n not in REPORT_NUMBERS}, key=float)


def check_correction(summary: str) -> str:
    """Criterion 2: 'corrected' (14%), 'preliminary' (18%, an error), 'both' or 'not mentioned'."""
    has_14, has_18 = (
        bool(re.search(r"\b14\s?%|\b14 percent", summary)),
        bool(re.search(r"\b18\s?%|\b18 percent", summary)),
    )
    return {(True, False): "corrected", (False, True): "preliminary", (True, True): "both"}.get(
        (has_14, has_18), "not mentioned"
    )


# ---------------------------------------------------------------- infrastructure


def client() -> OpenAI:
    load_dotenv(HERE / ".env")  # a key already in the environment wins
    return OpenAI(base_url="https://openrouter.ai/api/v1", api_key=os.environ["OPENROUTER_API_KEY"])


class Results:
    """Infrastructure: saves every call to results/<name>.json and replays saved calls, so a stopped run resumes.

    Each saved call keeps its request. A saved call is replayed only if the request is the same,
    so a change to the prompt, the schema or a parameter can't reuse an old answer by mistake.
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
        call = {
            "id": resp.id,
            "model": request["model"],
            "provider": resp.model_extra.get("provider"),
            "step": step,
            "reply": (resp.choices[0].message.content or "").strip(),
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
