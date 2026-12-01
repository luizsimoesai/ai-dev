"""Before any LLM call: the request each version sends, and the lines of code of each version.

1. The three versions run on a fake OpenRouter (an httpx.MockTransport that answers "ok" without calling
   anything), so the script sees the exact request body each one would send: the model, reasoning off,
   require_parameters, the system prompt and the tools. No key needed: a placeholder is set if none exists.
2. The lines of code of each version file and of the installed packages behind it, with the rule in cases.py.
"""

import ast
import importlib.util
import io
import json
import os
import tokenize
from pathlib import Path

import httpx

import by_hand
import with_langchain
import with_langgraph
from handbook import MODELS, PROVIDER, REASONING, REQUESTS, SYSTEM

HERE = Path(__file__).parent
VERSIONS = {"by_hand": by_hand, "with_langchain": with_langchain, "with_langgraph": with_langgraph}
PACKAGES = {  # the installed packages behind each version (httpx and pydantic, used by all three, left out)
    "by_hand": ["openai"],
    "with_langchain": ["langchain", "langchain_core", "langgraph", "langchain_openrouter", "openrouter"],
    "with_langgraph": ["langchain", "langchain_core", "langgraph", "langchain_openrouter", "openrouter"],
}
SKIP = {tokenize.COMMENT, tokenize.NL, tokenize.NEWLINE, tokenize.INDENT, tokenize.DEDENT, tokenize.ENDMARKER}


def count_lines(source: str) -> int:
    """Lines with code: no blank lines, no comment-only lines, no docstrings (the rule in cases.py)."""
    lines = set()
    for tok in tokenize.generate_tokens(io.StringIO(source).readline):
        if tok.type not in SKIP:
            lines.update(range(tok.start[0], tok.end[0] + 1))
    for node in ast.walk(ast.parse(source)):
        body = getattr(node, "body", None)
        if isinstance(body, list) and body and isinstance(body[0], ast.Expr):
            value = body[0].value
            if isinstance(value, ast.Constant) and isinstance(value.value, str):
                lines -= set(range(body[0].lineno, body[0].end_lineno + 1))
    return len(lines)


def package_lines(name: str) -> tuple[int, int]:
    """(Python files, lines of code) of one installed package, with the same rule."""
    root = Path(importlib.util.find_spec(name).submodule_search_locations[0])
    files = list(root.rglob("*.py"))
    return len(files), sum(count_lines(f.read_text(encoding="utf-8")) for f in files)


def fake_openrouter(seen: list) -> httpx.Client:
    """An httpx client whose transport keeps each request body and answers "ok", with no tool call."""

    def answer(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        seen.append(body)
        message = {"role": "assistant", "content": "ok"}
        return httpx.Response(
            200,
            json={
                "id": "gen-fake",
                "object": "chat.completion",
                "created": 0,
                "model": body["model"],
                "choices": [{"index": 0, "finish_reason": "stop", "message": message}],
                "system_fingerprint": None,
                "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
            },
        )

    return httpx.Client(transport=httpx.MockTransport(answer))


def tools_of(body: dict) -> list:
    return [(t["function"]["name"], t["function"]["description"], t["function"]["parameters"]) for t in body["tools"]]


def main() -> None:
    os.environ.setdefault("OPENROUTER_API_KEY", "placeholder")  # the fake transport never sends it anywhere
    bodies = {}
    for name, version in VERSIONS.items():
        seen = []
        out = version.run(MODELS[0], REQUESTS["flight-booking"], fake_openrouter(seen))
        bodies[name] = seen[0]
        body = seen[0]
        print(f"{name}: {len(seen)} request(s), stop {out['stop']}, answer {out['answer']!r}")
        print(f"  keys: {sorted(body)}")
        print(f"  reasoning {body.get('reasoning')}, provider {body.get('provider')}")
        ok = body.get("reasoning") == REASONING and body.get("provider") == PROVIDER and body["model"] == MODELS[0]
        system = body["messages"][0]
        print(f"  model, reasoning and provider as set: {ok}")
        print(f"  first message is our system prompt, unchanged: {system == {'role': 'system', 'content': SYSTEM}}")
        print(f"  messages: {[m['role'] for m in body['messages']]}")
    print()
    for name in ["with_langchain", "with_langgraph"]:
        same = tools_of(bodies[name]) == tools_of(bodies["by_hand"])
        print(f"{name}: tools the same as by_hand (names, descriptions, parameters): {same}")
        if not same:
            for mine, theirs in zip(tools_of(bodies["by_hand"]), tools_of(bodies[name]), strict=True):
                if mine != theirs:
                    print(f"  by_hand: {json.dumps(mine)}\n  {name}: {json.dumps(theirs)}")
    print("\nlines of code (no blank lines, comments or docstrings)")
    for name in VERSIONS:
        mine = count_lines((HERE / f"{name}.py").read_text())
        counts = [package_lines(p) for p in PACKAGES[name]]
        files, lines = sum(c[0] for c in counts), sum(c[1] for c in counts)
        print(f"{name + '.py':<18} {mine:>4} lines; installed packages behind it: {lines:>7} lines in {files} files")
        print(f"{'':<18} ({', '.join(PACKAGES[name])})")


if __name__ == "__main__":
    main()
