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
"""

SENTENCE_KIND = {
    "before 08:00": "memory",
    "400 dollars": "state",
    "lisbon to paris": "state",
    "window seat": "memory",
    "tired": "neither",
}
BUDGET_USD = 400
WINDOW_TURNS = 2  # the turns kept before the current one in the "window" strategy
