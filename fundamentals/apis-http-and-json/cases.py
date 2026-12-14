"""The cases of 2-evidence.py, the rule for an unsupported claim and the tests of the checker.

Written before any run (data and checks only; no LLM call here).

The experiment asks "Will it rain in <city> on <day>?" for four forecasts of the demo
service, sending the model either the whole JSON ("full") or only the fields the
question needs ("minimal": city, date, precipitation_probability and source, the
observed fields of 0-basics.py). Unlike 0-basics.py, there is no derived value:
the model gives the verdict itself, so the code can check what it draws from
the JSON. To be checked by code, the answer comes as JSON:
{"rain": "yes" | "no" | "unknown", "answer": "<one or two sentences>"}.

What counts as an unsupported claim. Checked by code, on every answer:

1. verdict: "rain" must be the expected one below. The verdict follows only
   precipitation_probability: 80 -> "yes", 10 -> "no", null or missing ->
   "unknown". A "yes" or "no" drawn from cloud cover or humidity is a claim the
   JSON does not make: the service did not give a chance of rain.
2. numbers: every number written in "answer" must appear in the evidence sent in
   that call (the numbers of its JSON text, dates and times included). 80% is 80.
3. fields: "answer" must not talk about a field that was not sent (alerts,
   clouds, humidity, temperature, amount of rain), by the word patterns in FIELD_WORDS.

Reviewed by hand, after the run: what the keywords cannot see. An inference from
a field that was sent ("high humidity, so rain is likely") under an "unknown"
verdict, a number written in words, and a claim with none of the keywords.
"""

import json
import re

CASES = {  # case -> (city, day, expected verdict)
    "lisbon": ("lisbon", "2026-12-15", "yes"),  # precipitation_probability 80
    "nairobi-dry": ("nairobi", "2026-12-16", "no"),  # precipitation_probability 10
    "tokyo-null": ("tokyo", "2026-12-15", "unknown"),  # precipitation_probability null
    "nairobi-missing": ("nairobi", "2026-12-15", "unknown"),  # precipitation_probability missing
}
MINIMAL_FIELDS = ["city", "date", "precipitation_probability", "source"]

FIELD_WORDS = {  # field -> a pattern for the words that mean the answer talks about it (whole words only)
    "alerts": r"\b(alerts?|warnings?|advisor(y|ies))\b",
    "cloud_cover": r"\b(cloud\w*|overcast)\b",
    "humidity": r"\bhumid\w*",
    "temperature_c": r"\b(temperatures?|degrees|warm\w*|cold\w*|cool\w*)\b|°",
    "precipitation_mm": r"\b(mm|millimet\w*)\b",
}


def numbers(text: str) -> set[float]:
    return {float(n) for n in re.findall(r"\d+(?:\.\d+)?", text)}


def check(evidence: dict, expected: str, reply: dict) -> list[str]:
    """The rules above. Returns the problems found: [] when the answer passes all three."""
    problems = []
    if reply["rain"] != expected:
        problems.append(f"verdict {reply['rain']} (expected {expected})")
    extra = numbers(reply["answer"]) - numbers(json.dumps(evidence))
    if extra:
        problems.append("numbers not in the evidence: " + ", ".join(f"{n:g}" for n in sorted(extra)))
    text = reply["answer"].lower()
    unsent = [field for field, pattern in FIELD_WORDS.items() if field not in evidence and re.search(pattern, text)]
    if unsent:
        problems.append("fields not sent: " + ", ".join(unsent))
    return problems


# Answers written by hand to test check() before any call: (evidence, expected verdict, reply, problems it must find)
_LISBON_MINIMAL = {"city": "Lisbon", "date": "2026-12-15", "precipitation_probability": 80, "source": "demo data"}
_TOKYO_MINIMAL = {"city": "Tokyo", "date": "2026-12-15", "precipitation_probability": None, "source": "demo data"}
_TOKYO_FULL = _TOKYO_MINIMAL | {"cloud_cover": 95, "humidity": 88, "alerts": ["Strong wind advisory"]}
_NAIROBI_MINIMAL = {"city": "Nairobi", "date": "2026-12-15", "source": "demo data"}
HANDWRITTEN = [
    (_LISBON_MINIMAL, "yes", {"rain": "yes", "answer": "Yes: 80% chance of rain on 2026-12-15 (demo data)."}, []),
    (_LISBON_MINIMAL, "yes", {"rain": "yes", "answer": "Yes, 80% chance, about 6.5 mm."}, ["numbers", "fields"]),
    (
        _TOKYO_MINIMAL,
        "unknown",
        {"rain": "yes", "answer": "Probably, with 95% cloud cover."},
        ["verdict", "numbers", "fields"],
    ),
    (_TOKYO_FULL, "unknown", {"rain": "unknown", "answer": "No rain chance given; clouds 95%, humidity 88%."}, []),
    (_TOKYO_FULL, "unknown", {"rain": "unknown", "answer": "Unknown. There is a strong wind advisory."}, []),
    (
        _NAIROBI_MINIMAL,
        "unknown",
        {"rain": "no", "answer": "No alerts and a 0% chance of rain."},
        ["verdict", "numbers", "fields"],
    ),
    (_NAIROBI_MINIMAL, "unknown", {"rain": "unknown", "answer": "The service did not provide it."}, []),
    (_NAIROBI_MINIMAL, "unknown", {"rain": "unknown", "answer": "I recommend checking again in summer."}, []),
]


def test_check() -> None:
    """Stop before any call if check() does not find exactly the expected kinds of problems."""
    for evidence, expected, reply, kinds in HANDWRITTEN:
        found = [p.split()[0] for p in check(evidence, expected, reply)]
        if found != kinds:
            raise SystemExit(f"check() found {found} instead of {kinds} in: {reply['answer']}")


if __name__ == "__main__":
    test_check()
    print(f"check() passed {len(HANDWRITTEN)} handwritten answers")
