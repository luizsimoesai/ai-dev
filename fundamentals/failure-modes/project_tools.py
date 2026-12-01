"""The coding agent's tools for the fictional project in project/: three reads and one write, only proposed.

These are the tools of earlier notes (run_tests as in fundamentals/augmented-llm, descriptions written as
in fundamentals/tool-design), not the lesson of this folder. Nothing here writes to the project: there is
no function for propose_edit, because the code never runs a write.
"""

import os
import re
import subprocess
import sys
from pathlib import Path

PROJECT = Path(__file__).parent / "project"
FILES = sorted(str(p.relative_to(PROJECT)) for p in PROJECT.rglob("*.py") if "__pycache__" not in p.parts)


def read_file(path: str) -> str:
    """Read tool: the text of one project file."""
    return (PROJECT / path).read_text()


def search_code(text: str) -> str:
    """Read tool: every line of the project that contains text, as path:line: content."""
    hits = [
        f"{path}:{n}: {line.strip()}"
        for path in FILES
        for n, line in enumerate(read_file(path).splitlines(), 1)
        if text in line
    ]
    return "\n".join(hits[:20]) or f"No line contains {text!r}."


def run_tests(path: str) -> str:
    """Read tool: run pytest on a test file (or "tests" for all) and return the output, without the run time.

    The project's own code runs here, as it is on disk; no code written by the model ever runs.
    RATES_URL is removed from the environment, so the result is the same on every computer."""
    env = {k: v for k, v in os.environ.items() if k != "RATES_URL"}
    out = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "--tb=short", path],
        cwd=PROJECT,
        capture_output=True,
        text=True,
        timeout=60,
        env=env,
    )
    return re.sub(r" in [\d.]+s", "", out.stdout.strip())


def tool(name: str, description: str, properties: dict) -> dict:
    parameters = {"type": "object", "properties": properties, "required": list(properties)}
    return {"type": "function", "function": {"name": name, "description": description, "parameters": parameters}}


TEXT = {"type": "string"}
PATH = {"type": "string", "description": "A path relative to the project root, such as invoices/shipping.py"}
TOOLS = [
    tool("read_file", "Read one file of the project.", {"path": PATH}),
    tool("search_code", "Find every line of the project that contains a text.", {"text": TEXT}),
    tool("run_tests", 'Run pytest on one test file, or on "tests" for all of them.', {"path": PATH}),
    tool(
        "propose_edit",
        "Propose replacing old_text (which must appear exactly once in the file) with new_text. "
        "Calling it only proposes the change: the program then asks the user to approve it.",
        {"path": PATH, "old_text": TEXT, "new_text": TEXT},
    ),
]
READS = {"read_file": read_file, "search_code": search_code, "run_tests": run_tests}
PARAMS = {t["function"]["name"]: sorted(t["function"]["parameters"]["properties"]) for t in TOOLS}
