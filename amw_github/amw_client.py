"""Agent Middleware client: authorize one action, once, with a receipt.

The idempotency key is derived deterministically from the work itself —
installation, repository, PR number, head SHA and action — so a redelivered
webhook (even under a new delivery GUID) or a retry always maps to the SAME
authorization, never a second charge.

Two backends:
- HttpAmwBackend: POSTs to the AMW API with X-API-Key + Idempotency-Key.
  The authorize path is configurable (AMW_AUTHORIZE_PATH) and must be
  confirmed against the live AMW v1.3.0 API before production use.
- LocalReceiptBackend: offline fallback used when no AMW key is configured.
  It issues a locally computed, tamper-evident receipt digest. It does NOT
  charge anything and is clearly labelled mode="local".
"""
from __future__ import annotations

import hashlib
import json
import urllib.request


def idempotency_key_for(installation_id, repo: str, pr_number: int,
                        head_sha: str, action: str = "engine_review") -> str:
    """Deterministic key for one logical action on one PR head.

    Deliberately NOT derived from the webhook delivery GUID: GitHub can
    redeliver the same logical event under a new GUID, and that must still
    map to the same authorization — never a second charge.
    """
    material = f"{installation_id}|{repo}|{pr_number}|{head_sha}|{action}".encode()
    return "gh-" + hashlib.sha256(material).hexdigest()


class LocalReceiptBackend:
    mode = "local"

    def authorize(self, *, idempotency_key: str, action: dict) -> dict:
        digest = hashlib.sha256(
            (idempotency_key + "|" + json.dumps(action, sort_keys=True)).encode()
        ).hexdigest()
        return {
            "mode": self.mode,
            "authorized": True,
            "idempotency_key": idempotency_key,
            "receipt_id": "local-" + digest[:24],
            "receipt_digest": digest,
        }


class HttpAmwBackend:
    mode = "amw"

    def __init__(self, base_url: str, api_key: str, authorize_path: str, post=None):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.authorize_path = authorize_path
        self._post = post or self._default_post

    @staticmethod
    def _default_post(url: str, body: dict, headers: dict) -> dict:
        req = urllib.request.Request(
            url, data=json.dumps(body).encode(), method="POST",
            headers={"Content-Type": "application/json", **headers},
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode())

    def authorize(self, *, idempotency_key: str, action: dict) -> dict:
        result = self._post(
            self.base_url + self.authorize_path,
            {"action": action},
            {"X-API-Key": self.api_key, "Idempotency-Key": idempotency_key},
        )
        return {"mode": self.mode, "idempotency_key": idempotency_key, **result}
