"""
3. The gate and the checks, on hand-written input (no LLM call)
===============================================================

Four hand-written points go through the gate: a quote copied word for word,
a quote with a curly apostrophe, an en dash and a double space, a paraphrase
and a made-up quote. Then the two checks run on three hand-written summaries.
This shows what each piece lets through, whatever a real run happens to do.
The gate is loaded from 2-chain.py itself; the checks come from chain.py.

    uv run --with-requirements requirements.txt 3-gate.py   # no API key needed
"""

import importlib.util
from pathlib import Path
from types import ModuleType

from chain import check_correction, check_numbers


def load(script: str) -> ModuleType:
    """Loads a numbered script as a module (its name can't be imported); main() doesn't run."""
    spec = importlib.util.spec_from_file_location(script.replace("-", "_"), Path(__file__).parent / f"{script}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


gate = load("2-chain").gate  # the gate as it runs in the chain

POINTS = [
    {"point": "Visits grew", "quote": "The network recorded 48,200 visits in the third quarter"},
    {
        "point": "Wi-Fi outages",
        "quote": "Wi–Fi outages at Northside on 2026-08-12 and 2026-08-13 cut that branch’s  sessions",
    },
    {"point": "Harbor closed (paraphrase)", "quote": "Harbor was shut for nine days in August to fix the roof"},
    {"point": "A new branch", "quote": "A fourth branch will open in Eastgate next year"},
]


def main() -> None:
    kept, dropped = gate(POINTS)
    print("Gate:")
    for p in POINTS:
        print(f"  {'kept   ' if p in kept else 'dropped'}  {p['point']}: {p['quote']}")

    SUMMARIES = [
        "Visits rose to 48,200 and digital loans grew 14% after the correction.",
        "Visits rose by 3,300 (about 7%) and digital loans grew 18%.",
        "Visits rose to 48200; the Harbor branch closed for 9 days.",
        "Digital loans grew 14%, revised from a preliminary 18%.",
    ]
    print("\nChecks:")
    for s in SUMMARIES:
        print(
            f"  {s}\n    numbers not in the report (review by hand): {check_numbers(s) or 'none'}"
            f"\n    digital loans growth: {check_correction(s)}"
        )


if __name__ == "__main__":
    main()
