"""The function between an API and a tool: it checks the input, sends the request, checks the answer,
and returns either evidence or the layer and kind of the failure, with a record. No LLM call here."""

import json
from datetime import date
from http.client import HTTPException
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request, urlopen

from rooms_service import DEMO_KEY, start_service  # the fictional rooms API, on this computer

base_url = start_service()
FIRST_DAY, LAST_DAY = date(2027, 1, 1), date(2027, 3, 31)  # the days this function accepts
FIELDS = ["room", "date", "free_slots", "occupancy_percent", "source"]  # all the model will ever see
STATUS_KIND = {400: "setup", 401: "setup", 403: "forbidden", 404: "not_found", 422: "setup"}  # others: unavailable


def get_room_availability(room: str, day: str) -> dict:
    record = {"input": {"room": room, "day": day}, "sent": None, "url": None, "attempts": 0, "statuses": []}

    def finish(layer: str | None, kind: str, evidence: dict | None = None) -> dict:
        return {"evidence": evidence, "record": record | {"layer": layer, "kind": kind, "fields": list(evidence or [])}}

    # 1. Input: checked before the network
    if not isinstance(room, str) or not room.strip():
        return finish("input", "bad_room")
    try:
        valid_day = date.fromisoformat(day)
    except (TypeError, ValueError):  # not text, or not a real date
        return finish("input", "bad_date")
    if not FIRST_DAY <= valid_day <= LAST_DAY:
        return finish("input", "out_of_range")

    # 2. Request: one attempt, with a time limit; the key goes in a header and never in the record
    sent = {"room": room.strip().lower().removesuffix(" room"), "date": str(valid_day)}
    url = f"{base_url}/rooms/{quote(sent['room'], safe='')}/availability?date={sent['date']}"
    record |= {"sent": sent, "url": url, "attempts": 1}
    try:
        with urlopen(Request(url, headers={"Authorization": f"Bearer {DEMO_KEY}"}), timeout=2) as response:
            record["statuses"].append(response.status)
            body = response.read()
    except HTTPError as error:  # a complete answer, with an error status
        record["statuses"].append(error.code)
        return finish("http", STATUS_KIND.get(error.code, "unavailable"))
    except (OSError, HTTPException):  # no complete answer: refused, too slow, cut short or malformed
        return finish("network", "unavailable")

    # 3. Content: JSON, about what was asked, with values that make sense; [] is valid (fully booked)
    try:
        data = json.loads(body)
        evidence = {name: data[name] for name in FIELDS}
    except (ValueError, KeyError, TypeError):  # not JSON, or a field is missing
        return finish("content", "bad_response")
    slots_ok = isinstance(data["free_slots"], list) and all(isinstance(slot, str) for slot in data["free_slots"])
    occupancy_ok = type(n := data["occupancy_percent"]) in (int, float) and 0 <= n <= 100  # type(): refuses True
    if not slots_ok or not occupancy_ok or sent != {"room": data["room"], "date": data["date"]}:
        return finish("content", "bad_response")

    return finish(None, "ok", evidence)  # 4. Evidence: only the fields the question needs


for room, day in [("Blue Room", "2027-01-12"), ("Blue Room", "2027-02-30"), ("Violet Room", "2027-01-12")]:
    print(json.dumps(get_room_availability(room, day)))
