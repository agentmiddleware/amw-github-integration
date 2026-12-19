import unittest

from amw_github.amw_client import HttpAmwBackend, LocalReceiptBackend, idempotency_key_for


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


class BackendTests(unittest.TestCase):
    def test_http_backend_sends_key_headers(self):
        seen = {}

        def fake_post(url, body, headers):
            seen.update(url=url, body=body, headers=headers)
            return {"authorized": True, "receipt_id": "rcpt-1"}

        backend = HttpAmwBackend("https://api.example.test", "secret-key",
                                 "/v1/actions/authorize", post=fake_post)
        out = backend.authorize(idempotency_key="gh-x", action={"type": "engine_review"})
        self.assertEqual(seen["headers"]["X-API-Key"], "secret-key")
        self.assertEqual(seen["headers"]["Idempotency-Key"], "gh-x")
        self.assertEqual(out["receipt_id"], "rcpt-1")
        self.assertEqual(out["mode"], "amw")

    def test_local_backend_receipt_is_deterministic(self):
        backend = LocalReceiptBackend()
        a = backend.authorize(idempotency_key="gh-x", action={"type": "engine_review"})
        b = backend.authorize(idempotency_key="gh-x", action={"type": "engine_review"})
        self.assertEqual(a["receipt_digest"], b["receipt_digest"])
        self.assertEqual(a["mode"], "local")


if __name__ == "__main__":
    unittest.main()
