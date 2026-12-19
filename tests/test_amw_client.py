import unittest

from amw_github.amw_client import (
    GovernedAmwBackend,
    IDEMPOTENCY_META_KEY,
    LocalReceiptBackend,
    PERMIT_META_KEY,
    idempotency_key_for,
)

ACTION = {"type": "engine_review", "repo": "owner/repo", "pr": 7,
          "head_sha": "abc123", "installation_id": 99}


class IdempotencyKeyTests(unittest.TestCase):
    def test_stable_for_same_inputs(self):
        a = idempotency_key_for(99, "owner/repo", 7, "abc123")
        b = idempotency_key_for(99, "owner/repo", 7, "abc123")
        self.assertEqual(a, b)
        self.assertTrue(a.startswith("gh-"))

    def test_changes_with_head(self):
        a = idempotency_key_for(99, "owner/repo", 7, "abc123")
        b = idempotency_key_for(99, "owner/repo", 7, "def456")
        self.assertNotEqual(a, b)

    def test_changes_with_installation(self):
        a = idempotency_key_for(99, "owner/repo", 7, "abc123")
        b = idempotency_key_for(100, "owner/repo", 7, "abc123")
        self.assertNotEqual(a, b)


def governed(fake_post):
    return GovernedAmwBackend("https://api.example.test", "secret-key",
                              "permit-1", "github.engine_review", post=fake_post)


class GovernedBackendTests(unittest.TestCase):
    def test_payload_shape_is_a_governed_tool_call(self):
        seen = {}

        def fake_post(url, body, headers):
            seen.update(url=url, body=body, headers=headers)
            return {"result": {"isError": False,
                               "receipt": {"receipt_id": "rcpt-1",
                                           "outcome": "dispatched",
                                           "credits_charged": 1},
                               "structuredContent": {"conclusion": "success"}}}

        out = governed(fake_post).authorize(idempotency_key="gh-x", action=ACTION)
        self.assertEqual(seen["url"], "https://api.example.test/mcp")
        self.assertEqual(seen["headers"]["X-API-Key"], "secret-key")
        body = seen["body"]
        self.assertEqual(body["method"], "tools/call")
        self.assertEqual(body["params"]["name"], "github.engine_review")
        self.assertEqual(body["params"]["arguments"],
                         {"repo": "owner/repo", "pr": 7,
                          "head_sha": "abc123", "installation_id": 99})
        meta = body["params"]["_meta"]
        self.assertEqual(meta[PERMIT_META_KEY], "permit-1")
        self.assertEqual(meta[IDEMPOTENCY_META_KEY], "gh-x")
        self.assertTrue(out["authorized"])
        self.assertEqual(out["receipt_id"], "rcpt-1")
        self.assertEqual(out["credits_charged"], 1)
        self.assertEqual(out["mode"], "amw")

    def test_jsonrpc_error_is_a_denial(self):
        backend = governed(lambda url, body, headers:
                           {"error": {"code": -32000, "message": "permit denied"}})
        out = backend.authorize(idempotency_key="gh-x", action=ACTION)
        self.assertFalse(out["authorized"])
        self.assertTrue(out["denied"])

    def test_tool_error_is_a_denial(self):
        backend = governed(lambda url, body, headers:
                           {"result": {"isError": True,
                                       "content": [{"type": "text", "text": "no"}]}})
        out = backend.authorize(idempotency_key="gh-x", action=ACTION)
        self.assertFalse(out["authorized"])
        self.assertTrue(out["denied"])

    def test_local_backend_receipt_is_deterministic(self):
        backend = LocalReceiptBackend()
        a = backend.authorize(idempotency_key="gh-x", action=ACTION)
        b = backend.authorize(idempotency_key="gh-x", action=ACTION)
        self.assertEqual(a["receipt_digest"], b["receipt_digest"])
        self.assertEqual(a["mode"], "local")
        self.assertTrue(a["authorized"])


if __name__ == "__main__":
    unittest.main()
