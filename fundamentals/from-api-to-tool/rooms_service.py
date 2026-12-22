"""A fictional meeting rooms API, served on this computer with the Python standard library only.

It plays the outside world for the scripts of this folder. Made-up data: every good answer says
"source": "demo data". Read only.

Routes (all GET):
    /rooms/{room}/availability?date=YYYY-MM-DD   the free slots of one room on one day (needs a key)
    /openapi.json                                the service's documented contract (OpenAPI 3.2)

The key goes in the header "Authorization: Bearer <key>". RFC 6750 accepts bearer tokens from any
source but requires TLS (https); plain http is used here only because the service never leaves 127.0.0.1.

Failures are fixed by room, never random (see ROOMS and FAULTS), so every run gives the same result.

    server = start_server()      # a fresh service: its counters start at zero
    server.base_url, server.received
    base_url = start_service()   # only the address

http.server is not meant for production (Python docs: it "only implements basic security checks").
"""

import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlsplit

HOST = "127.0.0.1"
DEMO_KEY = "demo-key"  # a real key would come from the environment, never from the code
SLOW_SECONDS = 0.6  # how long the slow room takes to answer

GOOD = {"free_slots": ["09:00", "14:00"], "occupancy_percent": 75, "floor": 3}
ROOMS = {  # room -> its answer, for any day
    "blue": GOOD,
    "green": GOOD | {"free_slots": [], "occupancy_percent": 100},  # fully booked: an empty list is an answer
    "amber": GOOD,
    "olive": GOOD,
    # Answers that break the contract
    "ivory": GOOD | {"free_slots": None},
    "lime": GOOD | {"occupancy_percent": 140},
    "khaki": GOOD | {"occupancy_percent": True},
    "mint": GOOD | {"occupancy_percent": "75"},
    "tan": {"free_slots": ["09:00", "14:00"], "floor": 3},  # occupancy_percent is missing
    "gold": GOOD | {"floor": "third"},  # wrong type, in a field the tool does not use
    "navy": GOOD | {"room": "blue"},  # the answer is about another room
}
FAULTS = {  # room -> (status, Retry-After, how many times: None means always)
    "board": (403, None, None),
    "coral": (500, None, None),
    "red": (503, "1", None),
    "gray": (503, "120", None),
    "amber": (503, "1", 1),
    "olive": (429, "1", 1),
}

CONTRACT = {
    "openapi": "3.2.0",
    "info": {"title": "Demo rooms service", "version": "1.0.0", "description": "Fictional data for examples."},
    "security": [{"key": []}],
    "paths": {
        "/rooms/{room}/availability": {
            "get": {
                "summary": "Free slots of one room on one day",
                "parameters": [
                    {"name": "room", "in": "path", "required": True, "schema": {"type": "string"}},
                    {"name": "date", "in": "query", "required": True, "schema": {"type": "string", "format": "date"}},
                ],
                "responses": {
                    "200": {
                        "description": "The availability",
                        "content": {"application/json": {"schema": {"$ref": "#/components/schemas/Availability"}}},
                    },
                    "401": {"description": "No valid key"},
                    "403": {"description": "The key does not give access to this room"},
                    "404": {"description": "No such room"},
                    "429": {"description": "Too many requests"},
                    "503": {"description": "Temporarily unavailable; may carry Retry-After"},
                },
            }
        }
    },
    "components": {
        "securitySchemes": {"key": {"type": "http", "scheme": "bearer"}},
        "schemas": {
            "Availability": {
                "type": "object",
                "required": ["room", "date", "free_slots", "occupancy_percent", "source"],
                "properties": {
                    "room": {"type": "string"},
                    "date": {"type": "string", "format": "date"},
                    "free_slots": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Start times of the free one-hour slots. Empty: fully booked.",
                    },
                    "occupancy_percent": {"type": "number", "minimum": 0, "maximum": 100},
                    "floor": {"type": "integer"},
                    "source": {"type": "string"},
                },
            }
        },
    },
}


class RoomsServer(ThreadingHTTPServer):
    """One service with its own counters, so that no case inherits the count of another."""

    daemon_threads = True

    def __init__(self) -> None:
        super().__init__((HOST, 0), Handler)  # port 0: the system picks a free one
        self.received = 0  # requests that reached the service
        self.by_room: dict[str, int] = {}
        self.base_url = f"http://{HOST}:{self.server_address[1]}"


class Handler(BaseHTTPRequestHandler):
    server: RoomsServer

    def do_GET(self) -> None:  # the name http.server expects
        self.server.received += 1
        url = urlsplit(self.path)
        parts = [unquote(part) for part in url.path.strip("/").split("/")]
        try:
            if url.path == "/openapi.json":
                self.send_json(200, CONTRACT)
            elif len(parts) == 3 and parts[0] == "rooms" and parts[2] == "availability":
                self.availability(parts[1], parse_qs(url.query).get("date", [""])[0])
            else:
                self.send_json(404, {"error": "not_found"})
        except ConnectionError:
            pass  # the client reached its time limit and left

    def availability(self, room: str, day: str) -> None:
        sent = self.headers.get("Authorization")
        if sent != f"Bearer {DEMO_KEY}":
            error = ', error="invalid_token"' if sent else ""  # RFC 6750, 3.1: no error code when no key was sent
            self.send_json(401, {"error": "unauthorized"}, {"WWW-Authenticate": f'Bearer realm="rooms"{error}'})
            return
        count = self.server.by_room[room] = self.server.by_room.get(room, 0) + 1
        status, retry_after, times = FAULTS.get(room, (None, None, None))
        if status and (times is None or count <= times):
            headers = {"Retry-After": retry_after} if retry_after else {}
            if status == 403:
                headers["WWW-Authenticate"] = 'Bearer realm="rooms", error="insufficient_scope"'
            self.send_json(status, {"error": "failed"}, headers)
        elif room == "slow":
            time.sleep(SLOW_SECONDS)
            self.send_json(200, {"room": room, "date": day, "source": "demo data"} | GOOD)
        elif room == "pink":  # an error page with status 200
            self.send_body(200, b"<html>Maintenance</html>", "text/html")
        elif room == "plum":  # the connection closes in the middle of the body
            self.send_body(200, b'{"room": "plum", "free_sl', "application/json", promised=200)
        elif room in ROOMS:
            self.send_json(200, {"room": room, "date": day, "source": "demo data"} | ROOMS[room])
        else:
            self.send_json(404, {"error": "not_found"})

    def send_json(self, status: int, payload: dict, headers: dict[str, str] | None = None) -> None:
        self.send_body(status, json.dumps(payload).encode(), "application/json", headers)

    def send_body(
        self,
        status: int,
        body: bytes,
        content_type: str,
        headers: dict[str, str] | None = None,
        promised: int | None = None,
    ) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(promised or len(body)))
        for name, value in (headers or {}).items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:
        pass  # no request log: the scripts print their own


def start_server() -> RoomsServer:
    """Serve the API in a background thread, on a free port, with fresh counters."""
    server = RoomsServer()
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def start_service() -> str:
    return start_server().base_url
