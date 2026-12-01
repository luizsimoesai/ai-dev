"""Infrastructure: an httpx transport that saves every call to the model and replays it, with its exact request.

The three versions build their clients on an httpx.Client with this transport, so the recorder sees the HTTP
request as it leaves for OpenRouter: what the framework really sends, not what the code asked it to send.
Each call is saved with its request body; a saved call is replayed only if the request body is the same,
and the script stops otherwise. The API key travels in a header and is never saved.
"""

import json
import time
from datetime import date
from pathlib import Path

import httpx

HERE = Path(__file__).parent


class Recorder(httpx.BaseTransport):
    def __init__(self, name: str):
        self.path = HERE / "results" / f"{name}.json"
        self.path.parent.mkdir(exist_ok=True)
        self.data = json.loads(self.path.read_text()) if self.path.exists() else {"calls": []}
        self.real = httpx.HTTPTransport()
        self.prefix, self.n = "", 0

    def start(self, prefix: str) -> None:
        """Name the next run's calls: prefix|1, prefix|2, ..."""
        self.prefix, self.n = prefix, 0

    def calls(self, prefix: str) -> list[dict]:
        return [c for c in self.data["calls"] if c["step"].rsplit("|", 1)[0] == prefix]

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        self.n += 1
        step, body = f"{self.prefix}|{self.n}", json.loads(request.content)
        saved = next((c for c in self.data["calls"] if c["step"] == step), None)
        if saved is not None:
            if saved["request"] != body:
                raise SystemExit(f"saved call {step} was made with a different request; delete {self.path.name}")
        else:
            start = time.perf_counter()
            response = self.real.handle_request(request)
            content = response.read()
            reply = json.loads(content)
            usage = reply.get("usage") or {}
            saved = {
                "step": step,
                "status": response.status_code,
                "date": date.today().isoformat(),
                "seconds": round(time.perf_counter() - start, 2),
                "input_tokens": usage.get("prompt_tokens"),
                "output_tokens": usage.get("completion_tokens"),
                "cost": usage.get("cost"),
                "request": body,
                "response": reply,
            }
            self.data["calls"].append(saved)
            self.path.write_text(json.dumps(self.data, indent=2))  # save after every call
        return httpx.Response(saved["status"], json=saved["response"])
