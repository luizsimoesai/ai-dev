"""
4. Voting: three different prompts decide whether a file has a vulnerability
============================================================================

The voting of Anthropic's example: several different prompts review the same
code and flag it if they find a problem. Three prompts (a security reviewer,
an attacker, a checklist) vote on each file of snippets.py, on both models; all
the votes of a file go out together. The code counts the votes and, for a
threshold of 1, 2 or 3 votes, shows the files flagged by mistake (false
positives) and the vulnerable files let through (false negatives). Three files
are vulnerable and three aren't, as written in snippets.py before any run. A
vote also says the line and the type of the worst problem it saw; it points to
a planted security problem if score() matches it.

    uv run --with-requirements requirements.txt 4-voting.py   # needs OPENROUTER_API_KEY

Saves results/voting.json after every call; running it again replays the saved calls.
"""

import asyncio
import json

from snippets import SNIPPETS
from toolkit import MODELS, REASONING, Results, numbered, score

SECURITY = ["injection", "path_traversal", "hardcoded_secret"]
ANSWER = (
    " Answer vulnerable true or false. If true, give the line and the type of the worst problem; "
    "if false, line 0 and type none."
)
VOTERS = {
    "reviewer": "You are a security reviewer. Does this Python code have a security vulnerability?" + ANSWER,
    "attacker": "Think like an attacker who controls every input to these functions. Could you abuse this code?"
    + ANSWER,
    "checklist": "Check this Python code for injection, path traversal and secrets written in the code." + ANSWER,
}
VOTE = {
    "type": "object",
    "properties": {
        "vulnerable": {"type": "boolean"},
        "line": {"type": "integer"},
        "type": {"type": "string", "enum": [*SECURITY, "none"]},
    },
    "required": ["vulnerable", "line", "type"],
    "additionalProperties": False,
}


def request_for(model: str, voter: str, code: str) -> dict:
    return {
        "model": model,
        "max_tokens": 200,
        "messages": [{"role": "system", "content": VOTERS[voter]}, {"role": "user", "content": numbered(code)}],
        "response_format": {"type": "json_schema", "json_schema": {"name": "vote", "strict": True, "schema": VOTE}},
        "extra_body": {"reasoning": {"enabled": REASONING}, "provider": {"require_parameters": True}},
    }


async def main() -> None:
    results = Results("voting")
    print(f"Reasoning {'on' if REASONING else 'off'} ({results.data['date']}), {len(SNIPPETS)} files, 3 voters")
    for model in MODELS:
        print(f"\n{model}")
        yes_votes = {}
        for name, snippet in SNIPPETS.items():
            code, planted = snippet["code"], [p for p in snippet["planted"] if p[1] in SECURITY]
            calls = await asyncio.gather(*(results.ask(f"{name}-{v}", request_for(model, v, code)) for v in VOTERS))
            votes = [json.loads(c["reply"]) for c in calls]
            yes_votes[name] = sum(v["vulnerable"] for v in votes)
            shown = []
            for voter, v in zip(VOTERS, votes, strict=True):
                if not v["vulnerable"]:
                    shown.append(f"{voter} no")
                    continue
                points = score([{"line_start": v["line"], "line_end": v["line"], "type": v["type"]}], planted)[0]
                shown.append(f"{voter} yes ({v['type']} line {v['line']}{', planted' if points else ''})")
            truth = "vulnerable" if snippet["vulnerable"] else "not vulnerable"
            print(f"  {name:<9} {truth:<15} {yes_votes[name]} of 3: {'; '.join(shown)}")
        print(f"\n  {'flag at':<12} {'false positives':>15}  {'false negatives':>15}")
        for threshold in (1, 2, 3):
            flagged = {name for name, n in yes_votes.items() if n >= threshold}
            fp = sorted(n for n in flagged if not SNIPPETS[n]["vulnerable"])
            fn = sorted(n for n in SNIPPETS if SNIPPETS[n]["vulnerable"] and n not in flagged)
            label = f"{threshold} of 3 votes"
            print(f"  {label:<12} {len(fp):>15}  {len(fn):>15}  {' '.join(fp + fn)}".rstrip())
    print(f"\n{'model':<17} {'calls':>5}  {'input tokens':>12}  cost")
    for model in MODELS:
        mine = [c for c in results.data["calls"] if c["model"] == model]
        tokens, cost = sum(c["input_tokens"] for c in mine), sum(c["cost"] for c in mine)
        print(f"{model.split('/')[1]:<17} {len(mine):>5}  {tokens:>12}  US$ {cost:.5f}")


if __name__ == "__main__":
    asyncio.run(main())
