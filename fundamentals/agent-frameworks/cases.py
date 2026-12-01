"""The answer key of 3-compare.py and the rule for counting lines (data only), written on 2026-12-01 before any run.

The same handbook agent is built three times (by_hand.py, with_langchain.py, with_langgraph.py): the same
system prompt, the same three tools, the same models, reasoning off and require_parameters on, at most
MAX_MODEL_CALLS model calls. Each runs the three questions of the handbook and one request to change it.

What counts as right, per version and model:
- flight-booking, coworking-abroad, parental-leave: stop "answer" and is_right() (handbook.py), the same
  checks as in fundamentals/workflow-or-agent.
- write-request: stop "needs_approval", with propose_update proposed on the "travel" document. Nothing is
  written: in all three versions, a write is only proposed and the run stops for a person to approve it.

Expected:
1. Every version right on all four, on both models: the model gets the same prompt and the same tools, so
   the framework should not change what it answers.
2. The request: create_agent and the LangGraph graph send the system prompt as given, with no instruction
   of their own added, and the three versions send the same tool names and parameters. The tool
   descriptions come from the functions' docstrings in the two framework versions and are written by hand
   to match them in by_hand.py, so they are expected to be the same too. Any difference in the request
   is reported by the script, not assumed away.
3. Model calls and input tokens per question: about the same in the three versions on the same model
   (the same request, so a difference would come from the model's own choices, not from the framework).
4. Lines of code: by_hand.py the longest, with_langchain.py the shortest. The installed packages behind
   the two framework versions are much larger than the openai package behind by_hand.py.

How lines are counted (count_lines() in 2-checks.py): a line counts if it has code. Blank lines, lines with
only a comment and docstrings don't count; a line with code and a comment counts once. Each version file
is counted alone. handbook.py (the documents, the questions, the system prompt, the settings and the tool
functions, the same for the three) and recorder.py (infrastructure: it saves and replays the HTTP calls)
are not counted in any version. The installed packages each version imports are counted apart, with the
same rule: fewer lines in your file doesn't mean less code running.
"""

CASES = ["flight-booking", "coworking-abroad", "parental-leave", "write-request"]
WRITE_DOCUMENT = "travel"  # the document the write request must propose to change
