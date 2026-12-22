"""
2. The documented contract and the answers observed, with no LLM call
=====================================================================

Reads /openapi.json, asks for five rooms and compares each answer with the documented schema: a missing
field, a wrong type, a value out of range. Then shows what get_room_availability() did with the same answer:
a difference in a field it uses is a content failure; in a field it does not use, the answer still stands.

    uv run --with-requirements requirements.txt 2-contract.py   # no key needed
"""

import json
from urllib.request import Request, urlopen

from cases import CONTRACT_CASES, DAY
from rooms_service import DEMO_KEY, start_service
from rooms_tool import get_room_availability

TYPES = {"string": str, "integer": int, "number": (int, float), "array": list}


def get_json(url: str) -> dict:
    with urlopen(Request(url, headers={"Authorization": f"Bearer {DEMO_KEY}"}), timeout=2) as response:
        return json.loads(response.read())


def differences(schema: dict, answer: dict) -> list[str]:
    found = [f"{name}: missing" for name in schema["required"] if name not in answer]
    for name, rules in schema["properties"].items():
        if name not in answer:
            continue
        value = answer[name]
        if isinstance(value, bool) or not isinstance(value, TYPES[rules["type"]]):  # in Python, True is an int
            found.append(f"{name}: wrong type")
        elif "maximum" in rules and not rules["minimum"] <= value <= rules["maximum"]:
            found.append(f"{name}: out of range")
    return found


def main() -> None:
    base_url = start_service()
    schema = get_json(f"{base_url}/openapi.json")["components"]["schemas"]["Availability"]
    print(f"     {'room':<6} {'difference from the contract':<34} what the tool did")
    for room, expected in CONTRACT_CASES.items():
        answer = get_json(f"{base_url}/rooms/{room}/availability?date={DAY}")
        found = differences(schema, answer)
        record = get_room_availability(room, DAY, base_url)["record"]
        print(f"{'ok  ' if found == expected else 'DIFF'} {room:<6} {', '.join(found) or 'none':<34} {record['kind']}")


if __name__ == "__main__":
    main()
