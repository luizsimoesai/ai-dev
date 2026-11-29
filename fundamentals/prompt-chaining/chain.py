"""Shared pieces: the report, the instructions, the gate, the checks, one LLM call and the saved results.

The report is fictional (report.md): a quarterly report of a library network.
It has a trap on purpose: section 2 gives a preliminary figure (digital loans
grew 18%), and Appendix A corrects it (14%).

Both versions, one call and the chain, get the same instructions about the
report (INSTRUCTIONS); only the structure changes.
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
MIN_POINTS = 3     # the gate stops the chain if fewer supported points survive

INSTRUCTIONS = ("You work for the board of a library network and you read its quarterly report. "
                "Use only facts stated in the report.")


# ---------------------------------------------------------------- the gate

def normalize(text: str) -> str:
    """Spaces, curly quotes and apostrophes, and dashes made uniform, so a faithful quote still matches."""
    text = (text.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
                .replace("–", "-").replace("—", "-"))
    return re.sub(r"\s+", " ", text).strip()


def gate(points: list[dict]) -> tuple[list[dict], list[dict]]:
    """Keep the points whose quote appears word for word in the report; drop the others."""
    report = normalize(REPORT)
    kept = [p for p in points if p["quote"].strip() and normalize(p["quote"]) in report]
    dropped = [p for p in points if p not in kept]
    return kept, dropped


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
    has_14, has_18 = bool(re.search(r"\b14\s?%|\b14 percent", summary)), bool(re.search(r"\b18\s?%|\b18 percent", summary))
    return {(True, False): "corrected", (False, True): "preliminary", (True, True): "both"}.get(
        (has_14, has_18), "not mentioned")


# ---------------------------------------------------------------- one LLM call, saved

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

    def ask(self, model: str, step: str, messages: list, schema: dict | None = None) -> dict:
        """The saved call for (model, step), or a new call to the model, saved right away."""
        saved = next((c for c in self.data["calls"] if (c["model"], c["step"]) == (model, step)), None)
        if saved:
            return saved
        self.api = self.api or client()
        extra = {"response_format": {"type": "json_schema", "json_schema": {"name": "points", "strict": True,
                                                                            "schema": schema}}} if schema else {}
        start = time.perf_counter()
        resp = self.api.chat.completions.create(
            model=model, max_tokens=900, messages=messages, **extra,
            extra_body={"reasoning": {"enabled": REASONING}, "provider": {"require_parameters": True}})
        call = {"id": resp.id, "model": model, "provider": resp.model_extra.get("provider"), "step": step,
                "reply": (resp.choices[0].message.content or "").strip(),
                "input_tokens": resp.usage.prompt_tokens, "output_tokens": resp.usage.completion_tokens,
                "cost": resp.usage.model_extra["cost"], "seconds": round(time.perf_counter() - start, 2),
                "date": date.today().isoformat()}
        self.data["calls"].append(call)
        self.path.write_text(json.dumps(self.data, indent=2))  # save after every call
        return call
