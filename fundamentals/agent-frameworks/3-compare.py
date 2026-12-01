"""The same handbook agent three ways (by hand, create_agent, a LangGraph graph), on both models, checked
against cases.py. Every call to the model goes through recorder.py, which saves the exact HTTP request
and its reply in results/compare.json and replays a call only if the request is the same.
"""

import httpx
from dotenv import load_dotenv

import by_hand
import with_langchain
import with_langgraph
from cases import CASES, WRITE_DOCUMENT
from handbook import MODELS, REQUESTS, is_right
from recorder import Recorder

VERSIONS = {"by_hand": by_hand, "with_langchain": with_langchain, "with_langgraph": with_langgraph}


def verdict(case: str, out: dict) -> bool:
    if case == "write-request":
        return out["stop"] == "needs_approval" and out["proposed"].get("document") == WRITE_DOCUMENT
    return out["stop"] == "answer" and is_right(case, out["answer"])


def main() -> None:
    load_dotenv()
    recorder = Recorder("compare")
    http_client = httpx.Client(transport=recorder)
    rows = []
    for model in MODELS:
        print(f"\n=== {model}")
        for name, version in VERSIONS.items():
            print(f"--- {name}")
            for case in CASES:
                prefix = f"{name}|{model}|{case}"
                recorder.start(prefix)
                out = version.run(model, REQUESTS[case], http_client)
                calls = recorder.calls(prefix)
                right = verdict(case, out)
                tokens = sum(c["input_tokens"] for c in calls)
                shown = out["proposed"] if out["stop"] == "needs_approval" else out["answer"][:70]
                print(f"  {case:<17} {'right' if right else 'WRONG':<6} {out['stop']:<15} {len(calls)} calls, ", end="")
                print(f"{tokens:>5} tokens  {shown!r}")
                rows.append((model.split("/")[1], name, case, right, len(calls), tokens))
    print(f"\n{'model':<17} {'version':<15} right  model calls  input tokens")
    for model in [m.split("/")[1] for m in MODELS]:
        for name in VERSIONS:
            mine = [r for r in rows if r[0] == model and r[1] == name]
            right, calls, tokens = sum(r[3] for r in mine), sum(r[4] for r in mine), sum(r[5] for r in mine)
            print(f"{model:<17} {name:<15} {right}/{len(mine)}    {calls:>4}         {tokens:>6}")
    print("\nthe last request of flight-booking on claude-haiku-5.5, compared with by_hand (saved requests)")
    first = {name: recorder.calls(f"{name}|{MODELS[0]}|flight-booking")[-1]["request"] for name in VERSIONS}
    for name in ["with_langchain", "with_langgraph"]:
        keys = sorted(
            k for k in set(first[name]) | set(first["by_hand"]) if first[name].get(k) != first["by_hand"].get(k)
        )
        print(f"  {name}: fields that differ: {keys}")
        print(f"    system prompt the same: {first[name]['messages'][0] == first['by_hand']['messages'][0]}")
    for name in VERSIONS:
        tool_reply = [m for m in first[name]["messages"] if m["role"] == "tool"][-1]["content"]
        print(f"  {name:<15} the document as the model gets it: {tool_reply[:44]!r}")
    calls = recorder.data["calls"]
    print(f"\n{len(calls)} LLM calls, US$ {sum(c['cost'] for c in calls):.6f}")


if __name__ == "__main__":
    main()
