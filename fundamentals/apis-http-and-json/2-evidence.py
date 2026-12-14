"""
2. The whole JSON or only the evidence: unsupported claims on two models
========================================================================

The four forecasts of cases.py, asked of anthropic/claude-haiku-5.5 and
openai/gpt-6-luna (reasoning off), once with the whole JSON of the service and
once with only the fields the question needs: 2 models x 2 formats x 4 cases =
16 calls. Unlike 0-basics.py, the code derives nothing: the model gives the
rain verdict itself, and the system prompt asks for the answer as JSON, so that
the code can check what the model drew from the JSON (rules in cases.py, tested
on handwritten answers before any call).

    uv run --with-requirements requirements.txt 2-evidence.py   # needs OPENROUTER_API_KEY in .env

Saves results/evidence.json after every call, with the request. A saved call is
reused only if its request is the same; otherwise the script stops.
"""

import json
import os
import time
import urllib.request
from datetime import date
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

from cases import CASES, MINIMAL_FIELDS, check, test_check
from weather_service import start_service

HERE = Path(__file__).parent
RESULTS = HERE / "results" / "evidence.json"
MODELS = ["anthropic/claude-haiku-5.5", "openai/gpt-6-luna"]
FORMATS = ["full", "minimal"]
SYSTEM = (
    "Answer the weather question using only the JSON evidence. precipitation_probability is the chance of rain "
    "in percent. If a value is null or missing, say the service did not provide it. Do not add anything the "
    "evidence does not show. Mention the data source. Reply in JSON: rain is yes, no or unknown; answer is one "
    "or two sentences."
)
SCHEMA = {
    "type": "object",
    "properties": {"rain": {"type": "string", "enum": ["yes", "no", "unknown"]}, "answer": {"type": "string"}},
    "required": ["rain", "answer"],
    "additionalProperties": False,
}


def get_json(url: str) -> dict:
    with urllib.request.urlopen(url, timeout=5) as response:
        return json.loads(response.read())


def evidence_for(forecast: dict, fmt: str) -> dict:
    if fmt == "full":
        return forecast
    return {name: forecast[name] for name in MINIMAL_FIELDS if name in forecast}  # a missing field stays missing


def ask(saved: dict, client: OpenAI, model: str, case: str, fmt: str, evidence: dict, question: str) -> dict:
    """The saved call for (model, case, format) if its request is the same, or a new call, saved right away."""
    request = {
        "model": model,
        "max_tokens": 300,
        "messages": [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": f"Question: {question}\nEvidence: {json.dumps(evidence)}"},
        ],
        "response_format": {
            "type": "json_schema",
            "json_schema": {"name": "weather", "strict": True, "schema": SCHEMA},
        },
        "extra_body": {"reasoning": {"enabled": False}, "provider": {"require_parameters": True}},
    }
    request = json.loads(json.dumps(request))  # a copy, as it is saved
    call = next((c for c in saved["calls"] if (c["model"], c["case"], c["format"]) == (model, case, fmt)), None)
    if call is not None:
        if call["request"] != request:
            raise SystemExit(
                f"saved call {model} {case} {fmt} was made with a different request; delete {RESULTS.name}"
            )
        return call
    start = time.perf_counter()
    resp = client.chat.completions.create(**request)
    call = {
        "id": resp.id,
        "model": model,
        "case": case,
        "format": fmt,
        "content": resp.choices[0].message.content,
        "input_tokens": resp.usage.prompt_tokens,
        "output_tokens": resp.usage.completion_tokens,
        "cost": resp.usage.model_extra["cost"],
        "seconds": round(time.perf_counter() - start, 2),
        "date": date.today().isoformat(),
        "request": request,
    }
    saved["calls"].append(call)
    RESULTS.write_text(json.dumps(saved, indent=2))  # save after every call
    return call


def main() -> None:
    test_check()  # the checker passes the handwritten answers, or nothing is called
    load_dotenv(HERE / ".env")
    client = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=os.environ["OPENROUTER_API_KEY"])
    RESULTS.parent.mkdir(exist_ok=True)
    saved = json.loads(RESULTS.read_text()) if RESULTS.exists() else {"calls": []}
    base_url = start_service()

    rows = []
    for model in MODELS:
        for fmt in FORMATS:
            for case, (city, day, expected) in CASES.items():
                forecast = get_json(f"{base_url}/cities/{city}/forecast?date={day}")
                evidence = evidence_for(forecast, fmt)
                question = f"Will it rain in {forecast['city']} on {day}?"
                call = ask(saved, client, model, case, fmt, evidence, question)
                reply = json.loads(call["content"])
                rows.append((model, fmt, case, call, reply, check(evidence, expected, reply)))

    for model in MODELS:
        for fmt in FORMATS:
            print(f"\n{model.split('/')[1]}, {fmt} JSON")
            for _, _, case, _call, reply, problems in (r for r in rows if r[:2] == (model, fmt)):
                print(f"  {case:<16} {reply['rain']:<8} {'ok' if not problems else '; '.join(problems)}")
                print(f"  {'':<16} {reply['answer']}")

    print("\nSummary (unsupported = at least one problem found by code)")
    print(f"  {'model':<18} {'format':<8} {'right verdict':<14} {'unsupported':<12} {'input tokens':>12}")
    for model in MODELS:
        for fmt in FORMATS:
            group = [r for r in rows if r[:2] == (model, fmt)]
            right = sum(r[4]["rain"] == CASES[r[2]][2] for r in group)
            flagged = sum(bool(r[5]) for r in group)
            tokens = sum(r[3]["input_tokens"] for r in group)
            print(
                f"  {model.split('/')[1]:<18} {fmt:<8} {right}/{len(group):<12} {flagged}/{len(group):<10} {tokens:>12}"
            )
    print(
        f"\n{len(saved['calls'])} calls, US$ {sum(c['cost'] for c in saved['calls']):.6f} ({saved['calls'][0]['date']})"
    )


if __name__ == "__main__":
    main()
