"""
3. The controller on hand-written router choices (no LLM call)
==============================================================

The schema keeps the route inside the closed list, but it can't tell whether
the category and the month make sense together with the route. These choices
are written by hand, as a router could return them, and go through the
controller loaded from 2-router.py itself. This shows what the check lets
through, whatever a real run happens to do.

    uv run --with-requirements requirements.txt 3-controller.py   # no API key needed
"""

import importlib.util
from pathlib import Path
from types import ModuleType


def load(script: str) -> ModuleType:
    """Loads a numbered script as a module (its name can't be imported); main() doesn't run."""
    spec = importlib.util.spec_from_file_location(script.replace("-", "_"), Path(__file__).parent / f"{script}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


controller = load("2-router").controller  # the check as it runs on the battery

CHOICES = [
    {"route": "spending", "category": "groceries", "month": "2026-09"},
    {"route": "spending", "category": "", "month": "2026-09"},
    {"route": "spending", "category": "restaurants", "month": "2026-12"},
    {"route": "month_summary", "category": "", "month": "August"},
    {"route": "month_summary", "category": "rent", "month": "2026-08"},
    {"route": "out_of_scope", "category": "transfers", "month": "2026-10"},
    {"route": "unclear", "category": "", "month": ""},
]


def main() -> None:
    for choice in CHOICES:
        print(f"{choice}\n  -> {controller(choice)}")


if __name__ == "__main__":
    main()
