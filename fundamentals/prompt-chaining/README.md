# Prompt chaining

The same report, the same instructions, two structures: **one call** that
writes the summary, and a **chain** of two calls with a check in code (a
gate) between them. The code checks every summary against criteria written
before the first run.

The report is fictional (`report.md`): the quarterly report of a library
network with three branches, with made-up figures. It has a trap on purpose:
section 2 gives a preliminary figure (digital loans grew 18%), and Appendix A
corrects it (14%).

`1-chain.py` is the lesson in a straight line: the chain on one model
(`anthropic/claude-haiku-5.5`, reasoning off), with the same instructions as
the experiments, steps numbered, no saved calls and no checks. The scripts
after it are the experiments: `2-one-call.py` and `3-chain.py` each hold their
instructions and calls on both models, and the chain holds the gate.
`chain.py` is the module: the report, the checks and the infrastructure.

| File | What it shows |
|---|---|
| `chain.py` | The report, the checks (written before the first run) and the infrastructure: `client()` and `Results`, which saves each call with its request and replays it only if the request is the same (it stops with an error otherwise). |
| `1-chain.py` | The lesson: call 1 extracts the points with quotes (strict schema), the gate keeps the points whose quote is in the report and stops below 3, call 2 writes the summary from the kept points only. Imports only `REPORT` from `chain.py`. |
| `2-one-call.py` | The report in, the summary out, in one call; the instructions and the call are in the file. Saves `results/one-call.json`. |
| `3-chain.py` | The whole chain in one file: call 1 extracts 6 to 8 points as JSON (strict schema), each with a quote copied from the report; the gate (`normalize`, `gate`) keeps the points whose quote is in the report and stops the chain if fewer than 3 are left; call 2 writes the summary from the kept points only (not the quotes, not the report). Saves `results/chain.json`. |
| `4-gate.py` | The gate (loaded from `3-chain.py` itself) and the checks on hand-written input. No LLM call, no key needed. |

The gate compares text after making spaces, curly quotes and apostrophes,
and dashes uniform. It checks that a quote **exists** in the report, not that
it **supports** the point.

The criteria, written before the first run (in `chain.py`):
1. every number in the summary appears in the report, with thousands
   separators removed (48,200 = 48200). A number that is not in the report
   is not an automatic error: it goes to a list reviewed by hand, because it
   may be derived (a percentage, a difference, a rounding);
2. if the summary mentions the growth in digital loans, it uses the
   corrected 14%, not the preliminary 18%. Both together go to review by hand;
3. in the chain, the gate's decisions are reported and every dropped point is
   reviewed by hand.

Results saved on 2026-11-29 (reasoning off):
- The automatic checks passed for all four summaries: no number outside the
  report; Luna used only 14%, and Haiku cited both, explaining the correction
  (reviewed by hand). The gate kept all 8 points for both models.
- Reviewed by hand, Haiku's one-call summary has a factual error the checks
  don't catch, because criterion 1 reads only digits: "two adult coding
  workshops were canceled" (the report says the workshop was canceled twice).
  One run is not enough to say the chain avoids this kind of error.
- The gate let through points its quote doesn't support: Haiku's "Programs
  were strong" (the quote only says the workshop was canceled) and Luna's
  "final growth of 14%" on a quote that says 18% (preliminary). Luna also
  quoted whole paragraphs.
- Both chain summaries say visits rose without the 48,200: call 2 gets only
  the points, and neither point carried the number (the quote did).
- Input tokens: Haiku 866 (one call) and 1,458 (chain); Luna 579 and 866.

All scripts use `anthropic/claude-haiku-5.5` and `openai/gpt-6-luna` via
OpenRouter, with reasoning off (as in `fundamentals/tool-calling`) and
`provider.require_parameters`.

## Run

```bash
cd fundamentals/prompt-chaining/
cp .env.example .env            # add your OpenRouter key
uv run --with-requirements requirements.txt 1-chain.py
uv run --with-requirements requirements.txt 2-one-call.py
uv run --with-requirements requirements.txt 3-chain.py
uv run --with-requirements requirements.txt 4-gate.py
```

To run a script again from scratch, delete its file in `results/`. If you
change a prompt, the schema or a parameter, the script stops at the first
saved call made with a different request: delete that script's file in
`results/` to call the model again. The saved results are from 2026-11-29:
6 calls, US$ 0.0013 in total. The answers can
change from run to run.

**Without OpenRouter** (not tested here): the scripts use the `openai` SDK, so
another OpenAI-compatible API needs a different `base_url`, key and model
names (in `chain.py`, and `MODEL` in `1-chain.py`), and the OpenRouter-only fields in `extra_body`
(`reasoning`, `provider`, in the requests of `1-chain.py`, `2-one-call.py` and
`3-chain.py`) removed or replaced by that API's own setting. That applies to the
OpenAI API, the Anthropic API (through its OpenAI-compatible endpoint) and
Ollama on your computer (`http://localhost:11434/v1`, with a model such as
`qwen3:8b`).
