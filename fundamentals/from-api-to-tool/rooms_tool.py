"""The function of 0-basics.py, with what the experiments need: retries, waits and the time taken.

New here: up to MAX_ATTEMPTS tries for a failure that may pass, Retry-After in place of the fixed wait,
a longest wait (MAX_WAIT), and `timeout` and `sleep` as parameters, so that 1-failures.py runs fast.
Three fields of the record exist only here: waited_s, retry_after_s and elapsed_ms.
"""

import json
import time
from collections.abc import Callable
from datetime import date
from http.client import HTTPException
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request, urlopen

from rooms_service import DEMO_KEY

FIRST_DAY, LAST_DAY = date(2027, 1, 1), date(2027, 3, 31)
FIELDS = ["room", "date", "free_slots", "occupancy_percent", "source"]
STATUS_KIND = {400: "setup", 401: "setup", 403: "forbidden", 404: "not_found", 422: "setup"}  # others: unavailable
RETRY_STATUS = {429, 502, 503, 504}  # may pass by itself; 500 is left out by choice
MAX_ATTEMPTS = 3
WAITS = [1, 2]  # seconds before the second and the third attempts, when the service gives no Retry-After
MAX_WAIT = 5  # seconds; if the service asks for more, stop at once: someone is waiting for the answer


def get_room_availability(
    room: str,
    day: str,
    base_url: str,
    key: str = DEMO_KEY,
    timeout: float = 2,
    sleep: Callable[[float], None] = time.sleep,
) -> dict:
    start = time.perf_counter()
    record = {"input": {"room": room, "day": day}, "sent": None, "url": None, "attempts": 0, "statuses": []}
    record |= {"waited_s": [], "retry_after_s": None}

    def finish(layer: str | None, kind: str, evidence: dict | None = None) -> dict:
        elapsed = {"elapsed_ms": round((time.perf_counter() - start) * 1000)}
        result = {"layer": layer, "kind": kind, "fields": list(evidence or [])}
        return {"evidence": evidence, "record": record | elapsed | result}

    # 1. Input
    if not isinstance(room, str) or not room.strip():
        return finish("input", "bad_room")
    try:
        valid_day = date.fromisoformat(day)
    except (TypeError, ValueError):
        return finish("input", "bad_date")
    if not FIRST_DAY <= valid_day <= LAST_DAY:
        return finish("input", "out_of_range")

    # 2. Request, with retries
    sent = {"room": room.strip().lower().removesuffix(" room"), "date": str(valid_day)}
    url = f"{base_url}/rooms/{quote(sent['room'], safe='')}/availability?date={sent['date']}"
    record |= {"sent": sent, "url": url}
    for attempt in range(1, MAX_ATTEMPTS + 1):
        record["attempts"] = attempt
        wait = WAITS[attempt - 1] if attempt < MAX_ATTEMPTS else 0
        try:
            with urlopen(Request(url, headers={"Authorization": f"Bearer {key}"}), timeout=timeout) as response:
                record["statuses"].append(response.status)
                body = response.read()
            break
        except HTTPError as error:
            error.close()
            record["statuses"].append(error.code)
            if error.code not in RETRY_STATUS:
                return finish("http", STATUS_KIND.get(error.code, "unavailable"))
            layer, asked = "http", error.headers.get("Retry-After", "")
            if asked.isdecimal():  # seconds; the other form, a date, falls back to WAITS
                record["retry_after_s"] = wait = int(asked)
        except (OSError, HTTPException):
            layer = "network"
        if wait > MAX_WAIT:
            return finish(layer, "long_wait")
        if attempt == MAX_ATTEMPTS:
            return finish(layer, "unavailable")
        record["waited_s"].append(wait)
        sleep(wait)

    # 3. Content
    try:
        data = json.loads(body)
        evidence = {name: data[name] for name in FIELDS}
    except (ValueError, KeyError, TypeError):
        return finish("content", "bad_response")
    slots, occupancy = data["free_slots"], data["occupancy_percent"]
    slots_ok = isinstance(slots, list) and all(isinstance(slot, str) for slot in slots)
    occupancy_ok = type(occupancy) in (int, float) and 0 <= occupancy <= 100
    if not slots_ok or not occupancy_ok or sent != {"room": data["room"], "date": data["date"]}:
        return finish("content", "bad_response")

    # 4. Evidence
    return finish(None, "ok", evidence)
