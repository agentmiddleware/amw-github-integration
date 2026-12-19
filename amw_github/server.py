"""Webhook + OAuth callback + MCP upstream server (stdlib http.server).

Endpoints:
  GET  /health                 -> {"ok": true, "version": ..., "amw_mode": ...}
  POST /webhook                -> GitHub App webhooks (signature verified)
  POST /mcp                    -> AMW upstream MCP endpoint: when AMW
                                  dispatches the governed tool
                                  github.engine_review, it lands here and
                                  the review actually runs.
  GET  /auth/github/callback   -> OAuth App callback (code exchange)

Run:  python -m amw_github.server
"""
from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from . import __version__
from .amw_client import GovernedAmwBackend, LocalReceiptBackend
from .config import Config
from .dedupe import DeliveryStore
from .handlers import NullReviewEngine, handle_pull_request
from .mcp_server import handle_mcp
from .oauth import exchange_code
from .webhook import verify_signature


def make_handler(config: Config, store: DeliveryStore, amw_backend):
    engine = NullReviewEngine()

    class Handler(BaseHTTPRequestHandler):
        def _json(self, code: int, obj):
            body = json.dumps(obj).encode() if obj is not None else b""
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            if body:
                self.wfile.write(body)

        def do_GET(self):
            parsed = urlparse(self.path)
            if parsed.path == "/health":
                return self._json(200, {"ok": True, "version": __version__,
                                        "amw_mode": amw_backend.mode})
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
            if parsed.path == "/mcp":
                length = int(self.headers.get("Content-Length") or 0)
                raw = self.rfile.read(length)
                try:
                    payload = json.loads(raw.decode() or "{}")
                except json.JSONDecodeError:
                    return self._json(400, {"error": "invalid json"})
                response = handle_mcp(payload, engine)
                if response is None:  # notification: acknowledge, no body
                    return self._json(202, None)
                return self._json(200, response)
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


def select_backend(config: Config):
    """Governed only when fully configured (key + permit + tool name);
    otherwise the local receipt backend. A half-configured live path must
    never happen silently."""
    if config.amw_governed_configured:
        return GovernedAmwBackend(config.amw_api_base, config.amw_api_key,
                                  config.amw_permit_id, config.amw_tool_name)
    return LocalReceiptBackend()


def main():
    config = Config.from_env()
    store = DeliveryStore(config.delivery_store_path)
    backend = select_backend(config)
    server = ThreadingHTTPServer((config.host, config.port),
                                 make_handler(config, store, backend))
    print(f"amw-github-integration {__version__} listening on "
          f"{config.host}:{config.port} (AMW mode: {backend.mode})")
    server.serve_forever()


if __name__ == "__main__":
    main()
