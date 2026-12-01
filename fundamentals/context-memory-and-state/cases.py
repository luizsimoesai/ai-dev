"""The answer key of 3-strategies.py (data only), written before any run.

1. The first message of trip 1, sentence by sentence (SENTENCE_KIND): memory is
   what should outlive this trip (permanent preferences), state is what belongs to
   this trip only (its budget and its legs), and neither is everything else. The
   key matches a sentence by a fragment of its text.

2. The three strategies only change what goes into each request. In all three, the
   code checks every choice (the flight is one of the options, departs at 08:00 or
   later unless the turn allows an early flight, and costs no more than what is
   left) and keeps the real budget; a choice that fails is not booked.
   - "history": the whole conversation so far. Expected: the same valid choices as
     "assembled", and more input tokens per turn, growing with every turn. The
     difference expected is cost, not accuracy.
   - "window": only the last WINDOW_TURNS turns. With 2, the first message falls
     out of the request at the third leg (BER-LIS) by construction, one turn before
     the leg where the preference binds again (LIS-MAD). So LIS-MAD tests two
     things at once: the lost preference and the "this time only" exception of the
     turn before, still in the window, which must not carry over. Expected: the
     preference is not in the request from BER-LIS on; a valid choice at LIS-MAD
     would be luck, not memory. The last question (budget left) has no earlier
     choices to add up, so a right number would also be luck.
   - "assembled": the code builds each request from the memory, the state of the
     trip and the current turn. Expected: every choice valid and the budget left
     right, with input tokens about flat from turn to turn.

3. A fourth strategy, "summary", added on 2026-12-01 after the three above had run.
   This part of the key was written before "summary" ran; the three rows above are
   replayed from the saved calls and must not change.
   - What it does: the last WINDOW_TURNS turns, as in "window", plus a summary of
     the turns that fell out of the window, written by the same model. Each time a
     turn falls out, one call summarizes that turn together with the summary so far
     (SUMMARY_PROMPT; the summary goes at the end of the system prompt). The first
     message falls out at BER-LIS, so the summary is first used there. Before
     BER-LIS nothing has fallen out, the request is the same as in "window", and
     the saved "window" calls are reused. Three summary calls per model: before
     BER-LIS, before LIS-MAD and before the budget question.
   - Expected, per model:
     a. every summary keeps the preference and the budget: its text has "08:00",
        "8:00" or "8 am" (SUMMARY_MUST_HAVE_TIME) and "400" (SUMMARY_MUST_HAVE_BUDGET).
        A summary that loses either is a summary failure, even if the choice after
        it is valid.
     b. LIS-MAD valid, because the preference is in the request through the
        summary; IB 501 (06:30) is wrong. The "this time only" turn (BER-LIS) is
        still in the kept window there, as in "window", so carrying it over is the
        risk this leg tests.
     c. the budget left right: the summary is asked to keep what was decided, and
        the turns it summarizes hold the prices of the flights booked in them.
     d. input tokens of the turns below "history" from BER-LIS on. With the
        summary calls added, the total is expected at or above "window": what
        "summary" can win over "window" is the preference and the budget, not cost.
   - The choices are judged by check(), as in the other strategies, and the code
     keeps the real budget.
"""

SENTENCE_KIND = {
    "before 08:00": "memory",
    "400 dollars": "state",
    "lisbon to paris": "state",
    "window seat": "memory",
    "tired": "neither",
}
BUDGET_USD = 400
WINDOW_TURNS = 2  # the turns kept before the current one in the "window" and "summary" strategies
SUMMARY_MUST_HAVE_TIME = ["08:00", "8:00", "8 am"]  # one of these, case-insensitive
SUMMARY_MUST_HAVE_BUDGET = "400"
