"""Agent Middleware client: authorize one action, once, with a receipt.

AMW does not authorize arbitrary actions — it governs a tool call: a scoped
permit, a metered debit, one dispatch to a registered upstream MCP tool,
and a receipt. The governed backend therefore speaks MCP:

  POST {AMW_API_BASE}/mcp            (Streamable HTTP, JSON-RPC)
  header: X-API-Key: <AMW_API_KEY>
  body:   tools/call for AMW_TOOL_NAME, with the permit id and the
          idempotency key carried in params._meta as
          io.agentmiddleware/permit_id and io.agentmiddleware/idempotency_key

The idempotency key is a deterministic function of the work itself —
installation, repository, PR number, head SHA and action — never of the
webhook delivery GUID (GitHub can redeliver the same logical event under a
new GUID). A retry always maps to the SAME authorization, never a second
charge.

Two backends:
- GovernedAmwBackend: the real AMW path above. A JSON-RPC error or a
  tools/call result with isError=true is a DENIAL: authorized=False, and
  the caller must not post anything.
- LocalReceiptBackend: offline fallback used when AMW is not fully
  configured. It issues a locally computed, tamper-evident receipt digest.
  It does NOT charge anything and is clearly labelled mode="local".
"""
from __future__ import annotations

import hashlib
import json
import urllib.request

PERMIT_META_KEY = "io.agentmiddleware/permit_id"
IDEMPOTENCY_META_KEY = "io.agentmiddleware/idempotency_key"


def idempotency_key_for(installation_id, repo: str, pr_number: int,
                        head_sha: str, action: str = "engine_review") -> str:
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


class GovernedAmwBackend:
    mode = "amw"

    def __init__(self, base_url: str, api_key: str, permit_id: str,
                 tool_name: str, post=None):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.permit_id = permit_id
        self.tool_name = tool_name
        self._post = post or self._default_post

    @staticmethod
    def _default_post(url: str, body: dict, headers: dict) -> dict:
        req = urllib.request.Request(
            url, data=json.dumps(body).encode(), method="POST",
            headers={"Content-Type": "application/json", **headers},
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode())

    def build_payload(self, *, idempotency_key: str, action: dict) -> dict:
        return {
            "jsonrpc": "2.0",
            "id": idempotency_key,
            "method": "tools/call",
            "params": {
                "name": self.tool_name,
                "arguments": {
                    "repo": action.get("repo", ""),
                    "pr": action.get("pr", 0),
                    "head_sha": action.get("head_sha", ""),
                    "installation_id": action.get("installation_id", 0),
                },
                "_meta": {
                    PERMIT_META_KEY: self.permit_id,
                    IDEMPOTENCY_META_KEY: idempotency_key,
                },
            },
        }

    def authorize(self, *, idempotency_key: str, action: dict) -> dict:
        payload = self.build_payload(idempotency_key=idempotency_key, action=action)
        response = self._post(self.base_url + "/mcp", payload,
                              {"X-API-Key": self.api_key})
        base = {"mode": self.mode, "idempotency_key": idempotency_key}

        # JSON-RPC level error (bad permit, unknown tool, ...) = denial.
        if "error" in response:
            return {**base, "authorized": False, "denied": True,
                    "error": response["error"]}

        result = response.get("result") or {}
        # Tool-level error = denial. Post nothing.
        if result.get("isError"):
            return {**base, "authorized": False, "denied": True,
                    "error": result.get("content") or result}

        receipt = result.get("receipt") or {}
        return {
            **base,
            "authorized": True,
            "receipt_id": receipt.get("receipt_id"),
            "outcome": receipt.get("outcome"),
            "credits_charged": receipt.get("credits_charged"),
            "receipt": receipt,
            "dispatch": result,
        }
