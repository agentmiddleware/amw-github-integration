"""Webhook + OAuth callback server (stdlib http.server, no dependencies).

Endpoints:
  GET  /health                 -> {"ok": true, "version": ...}
  POST /webhook                -> GitHub App webhooks (signature verified)
  GET  /auth/github/callback   -> OAuth App callback (code exchange)

Run:  python -m amw_github.server
"""
from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from . import __version__
from .amw_client import HttpAmwBackend, LocalReceiptBackend
from .config import Config
from .dedupe import DeliveryStore
from .handlers import handle_pull_request
from .oauth import exchange_code
from .webhook import verify_signature


def make_handler(config: Config, store: DeliveryStore, amw_backend):
    class Handler(BaseHTTPRequestHandler):
        def _json(self, code: int, obj: dict):
            body = json.dumps(obj).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            parsed = urlparse(self.path)
            if parsed.path == "/health":
                return self._json(200, {"ok": True, "version": __version__})
            if parsed.path == "/auth/github/callback":
                qs = parse_qs(parsed.query)
                code = (qs.get("code") or [""])[0]
                if not code:
                    return self._json(400, {"error": "missing code"})
                if not config.github_oauth_client_secret:
                    return self._json(501, {
                        "error": "OAuth exchange not configured: set "
                                 "GITHUB_OAUTH_CLIENT_ID and GITHUB_OAUTH_CLIENT_SECRET"})
                result = exchange_code(config.github_oauth_client_id,
                                       config.github_oauth_client_secret, code)
                # Never return the access token itself to the browser.
                return self._json(200, {"ok": "access_token" in result,
                                        "scope": result.get("scope", "")})
            return self._json(404, {"error": "not found"})

        def do_POST(self):
            parsed = urlparse(self.path)
            if parsed.path != "/webhook":
                return self._json(404, {"error": "not found"})
            length = int(self.headers.get("Content-Length") or 0)
            body = self.rfile.read(length)
            signature = self.headers.get("X-Hub-Signature-256")
            if not verify_signature(config.github_webhook_secret, body, signature):
                return self._json(401, {"error": "bad signature"})
            event = self.headers.get("X-GitHub-Event", "")
            delivery = self.headers.get("X-GitHub-Delivery", "")
            try:
                payload = json.loads(body.decode() or "{}")
            except json.JSONDecodeError:
                return self._json(400, {"error": "invalid json"})
            if event == "ping":
                return self._json(200, {"ok": True, "ping": payload.get("zen", "")})
            if event == "pull_request":
                result = handle_pull_request(payload, delivery, store, amw_backend)
                return self._json(200, result)
            return self._json(200, {"status": "ignored", "event": event})

        def log_message(self, *args):  # keep logs free of headers/secrets
            pass

    return Handler


def main():
    config = Config.from_env()
    store = DeliveryStore(config.delivery_store_path)
    if config.amw_api_key:
        backend = HttpAmwBackend(config.amw_api_base, config.amw_api_key,
                                 config.amw_authorize_path)
    else:
        backend = LocalReceiptBackend()
    server = ThreadingHTTPServer((config.host, config.port),
                                 make_handler(config, store, backend))
    print(f"amw-github-integration {__version__} listening on "
          f"{config.host}:{config.port} (AMW mode: {backend.mode})")
    server.serve_forever()


if __name__ == "__main__":
    main()
