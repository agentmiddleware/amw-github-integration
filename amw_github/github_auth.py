"""GitHub App authentication: JWT (RS256) -> installation access token.

Stdlib-only: RS256 signing shells out to `openssl`, so the service has no
third-party runtime dependencies.
"""
from __future__ import annotations

import base64
import json
import subprocess
import tempfile
import time
import urllib.request


def b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _sign_rs256(signing_input: bytes, private_key_pem: str) -> bytes:
    with tempfile.NamedTemporaryFile("w", suffix=".pem", delete=True) as key_file:
        key_file.write(private_key_pem)
        key_file.flush()
        proc = subprocess.run(
            ["openssl", "dgst", "-sha256", "-sign", key_file.name],
            input=signing_input, capture_output=True, check=True,
        )
    return proc.stdout


def create_jwt(app_id: str, private_key_pem: str, now: int | None = None) -> str:
    """Create a GitHub App JWT. GitHub caps lifetime at 10 minutes; we use 9."""
    now = int(time.time()) if now is None else now
    header = {"alg": "RS256", "typ": "JWT"}
    payload = {"iat": now - 60, "exp": now + 540, "iss": str(app_id)}
    signing_input = (
        b64url(json.dumps(header, separators=(",", ":")).encode())
        + "."
        + b64url(json.dumps(payload, separators=(",", ":")).encode())
    ).encode("ascii")
    signature = _sign_rs256(signing_input, private_key_pem)
    return signing_input.decode("ascii") + "." + b64url(signature)


def http_post_json(url: str, body: dict, headers: dict) -> dict:
    req = urllib.request.Request(
        url, data=json.dumps(body).encode(), method="POST",
        headers={"Content-Type": "application/json", **headers},
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode())


def get_installation_token(jwt: str, installation_id: int, post=http_post_json) -> str:
    result = post(
        f"https://api.github.com/app/installations/{installation_id}/access_tokens",
        {},
        {"Authorization": f"Bearer {jwt}", "Accept": "application/vnd.github+json"},
    )
    return result["token"]
