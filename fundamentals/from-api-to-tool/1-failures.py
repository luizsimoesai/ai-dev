"""
1. Every way it can fail: expected and observed, with no LLM call
=================================================================

The cases of cases.py, whose expected layer, kind and number of attempts were written before the run.
Each case starts a fresh service and a fresh record, so both counters start at zero. The time limit is
short and sleep() does nothing, so the script takes a few seconds. No key needed.

    uv run --with-requirements requirements.txt 1-failures.py
"""

import json
import socket

from cases import FAILURES, Case
from rooms_service import DEMO_KEY, HOST, start_server
from rooms_tool import FIRST_DAY, LAST_DAY, get_room_availability

TO_MODEL = {  # input errors: the model can fix the request, or ask the user
    "bad_room": "Missing room name. Pass the name as text, or ask the user for it.",
    "bad_date": "Invalid date. Use a real calendar date as YYYY-MM-DD, or ask the user for it.",
    "out_of_range": f"Date out of range. Use a date from {FIRST_DAY} to {LAST_DAY}, or ask the user for one.",
}
TO_USER = {  # fixed messages: there is no evidence to write from, so the model is not called
    "not_found": "I couldn't find that room. Please check the name and try again.",
    "forbidden": "This assistant isn't allowed to see that room's schedule.",
    "setup": "I can't check rooms right now because of a setup problem on our side.",
    "unavailable": "The room service isn't available right now, so I can't tell if the room is free. Try again later.",
    "long_wait": "The room service asked for a wait of {retry_after_s} seconds, so I stopped trying. "
    "I can't tell if the room is free.",
    "bad_response": "The room service sent an answer I can't rely on, so I can't tell if the room is free.",
    "invalid_input": "I couldn't get a valid room and date for this request. "
    f"Please give the room name and a date from {FIRST_DAY} to {LAST_DAY}.",  # a second input error in a row
}


def fixed_message(record: dict) -> str:
    return TO_USER[record["kind"]].format(**record)


def closed_address() -> str:
    """An address where nothing listens: take a free port and give it back."""
    with socket.socket() as probe:
        probe.bind((HOST, 0))
        return f"http://{HOST}:{probe.getsockname()[1]}"


def run(case: Case) -> tuple[dict, int]:
    server = start_server()  # fresh counters for every case
    base_url = closed_address() if case.setup == "no service" else server.base_url
    key = "wrong-key" if case.setup == "bad key" else DEMO_KEY
    result = get_room_availability(case.room, case.day, base_url, key, timeout=0.2, sleep=lambda seconds: None)
    return result["record"], server.received


def main() -> None:
    right, records = 0, {}
    print(f"     {'case':<20} {'layer':<8} {'kind':<13} attempts  reached")
    for case in FAILURES:
        record, received = run(case)
        observed = (record["layer"], record["kind"], record["attempts"], received)
        ok = observed == (case.layer, case.kind, case.attempts, case.received)
        right += ok
        records[case.name] = record
        line = f"{case.name:<20} {observed[0] or '-':<8} {observed[1]:<13} {observed[2]:>8}  {observed[3]:>7}"
        print(f"{'ok  ' if ok else 'DIFF'} {line}")
        if not ok:
            print(f"     expected: {case.layer} {case.kind} {case.attempts} {case.received}")
    print(f"\n{right} of {len(FAILURES)} cases as expected.")
    print("\nOne record, written by the code:")
    print(json.dumps(records["503 every time"], indent=2))
    print("\nWhat the user reads:", fixed_message(records["503 every time"]))


if __name__ == "__main__":
    main()
