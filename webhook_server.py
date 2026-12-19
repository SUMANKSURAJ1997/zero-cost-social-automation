"""Lightweight local HTTP webhook server replacing Zapier WebHookCLIAPI."""

import json
import os
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Any, Dict

from dotenv import load_dotenv

from jobs import run_reaction_webhook_job

load_dotenv()


class WebhookHandler(BaseHTTPRequestHandler):
    """Handle POST /webhook/reaction requests."""

    def _send_json(self, status: int, payload: Dict[str, Any]) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802
        if self.path == "/health":
            self._send_json(200, {"status": "ok"})
            return
        self._send_json(404, {"error": "Not found"})

    def do_POST(self) -> None:  # noqa: N802
        if self.path != "/webhook/reaction":
            self._send_json(404, {"error": "Not found"})
            return

        expected_secret = os.getenv("WEBHOOK_SECRET", "").strip()
        if expected_secret:
            provided = self.headers.get("X-Webhook-Secret", "").strip()
            if provided != expected_secret:
                self._send_json(401, {"error": "Unauthorized"})
                return

        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length)
        try:
            data = json.loads(raw.decode("utf-8"))
        except json.JSONDecodeError:
            self._send_json(400, {"error": "Invalid JSON body"})
            return

        video_url = (data.get("videoUrl") or "").strip()
        title = (data.get("title") or "").strip()
        if not video_url or not title:
            self._send_json(400, {"error": "videoUrl and title are required"})
            return

        try:
            result = run_reaction_webhook_job(
                video_url=video_url,
                title=title,
                description=data.get("description"),
                tags=data.get("tags"),
            )
            self._send_json(200, result)
        except Exception as exc:  # noqa: BLE001
            self._send_json(500, {"error": str(exc)})


def main() -> None:
    host = os.getenv("WEBHOOK_HOST", "0.0.0.0")
    port = int(os.getenv("WEBHOOK_PORT", "8787"))
    server = HTTPServer((host, port), WebhookHandler)
    print(f"Reaction webhook server listening on http://{host}:{port}/webhook/reaction")
    server.serve_forever()


if __name__ == "__main__":
    main()
