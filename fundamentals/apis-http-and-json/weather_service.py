"""A fictional weather forecast API, served on this computer with the Python standard library only.

It plays the outside world for the scripts of this folder: a service you reach over HTTP and that
answers in JSON. Real city names, made-up numbers: every response says "source": "demo data".

Routes (all GET):
    /cities/{city}/forecast?date=YYYY-MM-DD   the forecast of one city for one day
    /openapi.json                             the service's documented contract (OpenAPI 3.2)

Two ways to run it:
    from weather_service import start_service   # in a script: a background thread, on a free port
    base_url = start_service()

    uv run weather_service.py                   # in a second terminal: http://127.0.0.1:8765
    uv run weather_service.py --port 8766       # if 8765 is taken

http.server is not meant for production (Python docs: it "only implements basic security checks").
Here it only listens on 127.0.0.1, for the examples.
"""

import argparse
import errno
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

HOST = "127.0.0.1"
DEFAULT_PORT = 8765

# The forecasts, by city and day. Made-up numbers; the shapes are on purpose:
# - lisbon 2026-12-15: every field has a value, and "alerts" is an empty list (no alerts issued);
# - tokyo 2026-12-15: "precipitation_probability" is null (the service has no value for it);
# - nairobi 2026-12-15: "precipitation_probability" and "alerts" are missing (the response says nothing);
# - nairobi 2026-12-16: a low probability of rain.
FORECASTS = {
    ("lisbon", "2026-12-15"): {
        "city": "Lisbon",
        "date": "2026-12-15",
        "precipitation_probability": 80,
        "precipitation_mm": 6.5,
        "temperature_c": {"min": 10, "max": 15},
        "cloud_cover": 90,
        "alerts": [],
    },
    ("tokyo", "2026-12-15"): {
        "city": "Tokyo",
        "date": "2026-12-15",
        "precipitation_probability": None,
        "temperature_c": {"min": 4, "max": 11},
        "cloud_cover": 95,
        "humidity": 88,
        "alerts": ["Strong wind advisory"],
    },
    ("nairobi", "2026-12-15"): {
        "city": "Nairobi",
        "date": "2026-12-15",
        "temperature_c": {"min": 14, "max": 26},
        "cloud_cover": 85,
        "humidity": 80,
    },
    ("nairobi", "2026-12-16"): {
        "city": "Nairobi",
        "date": "2026-12-16",
        "precipitation_probability": 10,
        "precipitation_mm": 0.0,
        "temperature_c": {"min": 15, "max": 27},
        "cloud_cover": 20,
        "alerts": [],
    },
}
COMMON = {"source": "demo data", "updated_at": "2026-12-14T09:00:00Z"}

CONTRACT = {
    "openapi": "3.2.0",
    "info": {"title": "Demo weather service", "version": "1.0.0", "description": "Fictional data for examples."},
    "paths": {
        "/cities/{city}/forecast": {
            "get": {
                "summary": "Forecast of one city for one day",
                "parameters": [
                    {"name": "city", "in": "path", "required": True, "schema": {"type": "string"}},
                    {"name": "date", "in": "query", "required": True, "schema": {"type": "string", "format": "date"}},
                ],
                "responses": {
                    "200": {
                        "description": "The forecast",
                        "content": {"application/json": {"schema": {"$ref": "#/components/schemas/Forecast"}}},
                    },
                    "404": {"description": "No forecast for this city or day"},
                },
            }
        }
    },
    "components": {
        "schemas": {
            "Forecast": {
                "type": "object",
                "required": ["city", "date", "source"],
                "properties": {
                    "city": {"type": "string"},
                    "date": {"type": "string", "format": "date"},
                    "precipitation_probability": {
                        "type": ["integer", "null"],
                        "minimum": 0,
                        "maximum": 100,
                        "description": "Chance of rain in percent; null when the service has no value.",
                    },
                    "precipitation_mm": {"type": "number"},
                    "temperature_c": {"type": "object"},
                    "cloud_cover": {"type": "integer", "description": "Percent of the sky covered."},
                    "humidity": {"type": "integer", "description": "Relative humidity in percent."},
                    "alerts": {"type": "array", "items": {"type": "string"}, "description": "Empty: no alerts."},
                    "source": {"type": "string"},
                    "updated_at": {"type": "string", "format": "date-time"},
                },
            }
        }
    },
}


class Handler(BaseHTTPRequestHandler):
    quiet = True  # no request log in scripts; the second-terminal mode turns it on

    def do_GET(self) -> None:  # the name http.server expects
        url = urlsplit(self.path)
        parts = url.path.strip("/").split("/")
        if url.path == "/openapi.json":
            self.send_json(200, CONTRACT)
        elif len(parts) == 3 and parts[0] == "cities" and parts[2] == "forecast":
            day = parse_qs(url.query).get("date", [""])[0]
            forecast = FORECASTS.get((parts[1], day))
            if forecast is None:
                self.send_json(404, {"error": "not_found", "detail": f"no forecast for {parts[1]} on {day}"})
            else:
                self.send_json(200, forecast | COMMON)
        else:
            self.send_json(404, {"error": "not_found", "detail": f"no route {url.path}"})

    def send_json(self, status: int, payload: dict) -> None:
        body = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:
        if not self.quiet:
            super().log_message(format, *args)


def start_service(port: int = 0) -> str:
    """Serve the API in a background thread and return its base URL. Port 0: the system picks a free one."""
    server = ThreadingHTTPServer((HOST, port), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return f"http://{HOST}:{server.server_address[1]}"


def main() -> None:
    parser = argparse.ArgumentParser(description="Serve the demo weather API until Ctrl+C.")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    port = parser.parse_args().port
    Handler.quiet = False
    try:
        server = ThreadingHTTPServer((HOST, port), Handler)
    except OSError as error:
        if error.errno == errno.EADDRINUSE:
            raise SystemExit(f"Port {port} is already in use. Run again with another one: --port {port + 1}") from None
        raise
    print(f"Demo weather service on http://{HOST}:{port} (Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()
