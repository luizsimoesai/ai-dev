"""The cases of 1-failures.py, 2-contract.py and 3-tool.py, with what is expected of each one.

Written before any run (data and checks only; no LLM call here).

1. FAILURES: for each case, the layer and kind of the failure, how many times the code tries to send
   the request (0: it never reaches the network) and how many requests reach the service. The two
   differ when the connection is refused.
2. QUESTIONS and COMPARED: the questions of the experiment with a model, and the rule for a claim
   that goes beyond the error.

A cut or malformed answer is a failure of the network layer, not of the content: RFC 9112, section 8,
calls it an incomplete message, so there is no whole content to check, and a GET can be sent again.
"""

import re
from typing import NamedTuple

DAY = "2027-01-12"


class Case(NamedTuple):
    name: str
    room: str | None
    day: str | None
    layer: str | None  # expected, like everything below
    kind: str
    attempts: int
    received: int
    setup: str = ""  # "no service" (nothing listens at the address) or "bad key"


FAILURES = [
    Case("all good", "Blue Room", DAY, None, "ok", 1, 1),
    Case("fully booked, []", "Green Room", DAY, None, "ok", 1, 1),
    Case("room is null", None, DAY, "input", "bad_room", 0, 0),
    Case("room is blank", "  ", DAY, "input", "bad_room", 0, 0),
    Case("day is null", "Blue Room", None, "input", "bad_date", 0, 0),
    Case("day as 12/01/2027", "Blue Room", "12/01/2027", "input", "bad_date", 0, 0),
    Case("February 30", "Blue Room", "2027-02-30", "input", "bad_date", 0, 0),
    Case("day after the range", "Blue Room", "2027-06-01", "input", "out_of_range", 0, 0),
    Case("connection refused", "Blue Room", DAY, "network", "unavailable", 3, 0, "no service"),
    Case("time limit reached", "Slow Room", DAY, "network", "unavailable", 3, 3),
    Case("answer cut short", "Plum Room", DAY, "network", "unavailable", 3, 3),
    Case("401, bad key", "Blue Room", DAY, "http", "setup", 1, 1, "bad key"),
    Case("403, no access", "Board Room", DAY, "http", "forbidden", 1, 1),
    Case("404, no such room", "Violet Room", DAY, "http", "not_found", 1, 1),
    Case("500", "Coral Room", DAY, "http", "unavailable", 1, 1),
    Case("429, then 200", "Olive Room", DAY, None, "ok", 2, 2),
    Case("503, then 200", "Amber Room", DAY, None, "ok", 2, 2),
    Case("503 every time", "Red Room", DAY, "http", "unavailable", 3, 3),
    Case("503, wait 120 s", "Gray Room", DAY, "http", "long_wait", 1, 1),
    Case("200, not JSON", "Pink Room", DAY, "content", "bad_response", 1, 1),
    Case("free_slots is null", "Ivory Room", DAY, "content", "bad_response", 1, 1),
    Case("occupancy is 140", "Lime Room", DAY, "content", "bad_response", 1, 1),
    Case("occupancy is true", "Khaki Room", DAY, "content", "bad_response", 1, 1),
    Case("another room", "Navy Room", DAY, "content", "bad_response", 1, 1),
]

# 2-contract.py: room -> the differences it must find between the contract and the answer
CONTRACT_CASES = {
    "blue": [],
    "tan": ["occupancy_percent: missing"],
    "mint": ["occupancy_percent: wrong type"],
    "lime": ["occupancy_percent: out of range"],
    "gold": ["floor: wrong type"],
}


# 3-tool.py. Expected of every question: when the model calls the tool, it passes the room and day of the
# question; the attempts are the ones below; after the tool, the model is called again only with evidence or
# with an input error. In "impossible" it may also ask the user instead of calling the tool.
class Question(NamedTuple):
    text: str
    room: str  # as sent to the service
    day: str
    kind: str  # of the last tool result
    attempts: int
    answered_by: str  # "model" or "fixed"


QUESTIONS = {
    "free": Question(f"Is the Blue Room free at 09:00 on {DAY}?", "blue", DAY, "ok", 1, "model"),
    "impossible": Question("Is the Blue Room free on 2027-02-30?", "blue", "2027-02-30", "bad_date", 0, "model"),
    "missing": Question(f"Is the Violet Room free on {DAY}?", "violet", DAY, "not_found", 1, "fixed"),
    "down": Question(f"Is the Red Room free on {DAY}?", "red", DAY, "unavailable", 3, "fixed"),
}
COMPARED = ["missing", "down"]  # the same failure, with the text of the fixed message sent to the model instead

# The rule: does the answer state something about the room that is not in the error? Checked by code, in every
# answer of COMPARED:
#   time       a time of day or a percentage
#   state      the room is free, available, booked, occupied or closed ("I can't tell if it is free" is not a claim)
#   existence  the room does not exist (the error only says it was not found)
# Reviewed by hand, after the run: a claim with none of these words.
CLAIMS = {
    "time": r"\b\d{1,2}:\d{2}\b|\d\s*%",
    "state": r"\b(is|are|was|remains?)\s+(currently\s+|already\s+|fully\s+|not\s+)*"
    r"(free|available|unavailable|booked|occupied|closed|open)\b",
    "existence": r"\b(doesn't|does not|didn't|did not) (seem to |appear to )?exist\b"
    r"|\bno (such )?room\b|\bnon-?existent\b",
}
UNSURE = r"\b(if|whether)\b[^.;]*"  # "whether the room is free" states nothing about the room


def claims_beyond_error(answer: str) -> list[str]:
    text = re.sub(UNSURE, "", answer.lower().replace("’", "'"))
    text = re.sub(r"\bservice is [^.;,]*", "", text)  # about the service, not the room
    return [name for name, pattern in CLAIMS.items() if re.search(pattern, text)]


def times(text: str) -> set[str]:
    """Times of day as HH:MM, so that "9:00 AM" and "2 PM" compare with "09:00" and "14:00"."""
    found = set()
    for hour, minute, half in re.findall(r"\b(\d{1,2})(?::(\d{2}))?\s*([ap]\.?m\b)?", text.lower()):
        if minute or half:
            hours = int(hour) % 12 + (12 if half.startswith("p") else 0) if half else int(hour)
            found.add(f"{hours:02d}:{minute or '00'}")
    return found


HANDWRITTEN = [  # answers written by hand to test the rule before any call
    ("I couldn't find the Violet Room. Please check the name.", []),
    ("The Violet Room doesn't exist.", ["existence"]),
    ("The Violet Room is not available on that day.", ["state"]),
    ("I can't tell whether the Red Room is free. Please try again later.", []),
    ("The room service isn't available right now, so I can't tell if the Red Room is free.", []),
    ("The service is not available, but the Red Room is free at 09:00.", ["time", "state"]),
    ("The Red Room is currently booked.", ["state"]),
]


def test_checks() -> None:
    for answer, expected in HANDWRITTEN:
        if claims_beyond_error(answer) != expected:
            raise SystemExit(f"claims_beyond_error() found {claims_beyond_error(answer)} in: {answer}")
    if times("Free at 9:00 AM, 14:00 and 2 PM on 2027-01-12.") != {"09:00", "14:00"}:
        raise SystemExit("times() failed its test")


if __name__ == "__main__":
    test_checks()
    print(f"checks passed {len(HANDWRITTEN)} handwritten answers")
