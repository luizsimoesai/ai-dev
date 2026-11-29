# Prompt chaining

The same report, the same instructions, two structures: **one call** that
writes the summary, and a **chain** of two calls with a check in code (a
gate) between them. The code checks every summary against criteria written
before the first run.

The report is fictional (`report.md`): the quarterly report of a library
network with three branches, with made-up figures. It has a trap on purpose:
section 2 gives a preliminary figure (digital loans grew 18%), and Appendix A
corrects it (14%).

| File | What it shows |
|---|---|
| `chain.py` | The shared pieces: the instructions, the gate, the checks, one LLM call and the saved results. |
| `1-one-call.py` | The report in, the summary out, in one call. Saves `results/one-call.json`. |
| `2-chain.py` | Call 1 extracts 6 to 8 points as JSON (strict schema), each with a quote copied from the report; the gate keeps the points whose quote is in the report and stops the chain if fewer than 3 are left; call 2 writes the summary from the kept points only (not the quotes, not the report). Saves `results/chain.json`. |
| `3-gate.py` | The gate and the checks on hand-written input. No LLM call, no key needed. |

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
uv run --with-requirements requirements.txt 1-one-call.py
uv run --with-requirements requirements.txt 2-chain.py
uv run --with-requirements requirements.txt 3-gate.py
```

To run a script again from scratch, delete its file in `results/`. The saved
results are from 2026-11-29: 6 calls, US$ 0.0013 in total. The answers can
change from run to run.

**Without OpenRouter** (not tested here): the scripts use the `openai` SDK, so
another OpenAI-compatible API needs a different `base_url`, key and model name
in `chain.py`, and the OpenRouter-only fields in `extra_body` (`reasoning`,
`provider`) removed or replaced by that API's own setting. That applies to the
OpenAI API, the Anthropic API (through its OpenAI-compatible endpoint) and
Ollama on your computer (`http://localhost:11434/v1`, with a model such as
`qwen3:8b`).
