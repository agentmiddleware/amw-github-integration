import unittest

from amw_github.amw_client import LocalReceiptBackend
from amw_github.dedupe import DeliveryStore
from amw_github.handlers import handle_pull_request

PAYLOAD = {
    "action": "opened",
    "number": 7,
    "pull_request": {"number": 7, "head": {"sha": "abc123"}},
    "repository": {"full_name": "owner/repo"},
}


class CountingBackend(LocalReceiptBackend):
    def __init__(self):
        self.calls = 0

    def authorize(self, **kwargs):
        self.calls += 1
        return super().authorize(**kwargs)


class HandlerTests(unittest.TestCase):
    def test_first_delivery_reviews_and_receipts(self):
        backend = CountingBackend()
        out = handle_pull_request(PAYLOAD, "d1", DeliveryStore(), backend)
        self.assertEqual(out["status"], "reviewed")
        self.assertEqual(out["conclusion"], "neutral")
        self.assertIn("receipt", out)
        self.assertEqual(backend.calls, 1)

    def test_duplicate_delivery_never_reauthorizes(self):
        backend = CountingBackend()
        store = DeliveryStore()
        handle_pull_request(PAYLOAD, "d1", store, backend)
        out = handle_pull_request(PAYLOAD, "d1", store, backend)
        self.assertEqual(out["status"], "duplicate")
        self.assertEqual(backend.calls, 1)  # still exactly one authorization

    def test_non_trigger_action_ignored(self):
        backend = CountingBackend()
        payload = dict(PAYLOAD, action="closed")
        out = handle_pull_request(payload, "d2", DeliveryStore(), backend)
        self.assertEqual(out["status"], "ignored")
        self.assertEqual(backend.calls, 0)


class DenyingBackend:
    mode = "amw"

    def authorize(self, **kwargs):
        return {"mode": "amw", "authorized": False, "denied": True,
                "error": {"message": "permit denied"}}


class GovernedBackend:
    mode = "amw"

    def authorize(self, **kwargs):
        return {"mode": "amw", "authorized": True, "receipt_id": "rcpt-9",
                "dispatch": {"structuredContent": {
                    "conclusion": "success", "summary": "REVIEW: PASS",
                    "check_run_id": 42}}}


class ExplodingEngine:
    def review(self, *args):
        raise AssertionError("local engine must not run in this path")


class GovernedHandlerTests(unittest.TestCase):
    def test_denial_posts_nothing(self):
        out = handle_pull_request(PAYLOAD, "d3", DeliveryStore(),
                                  DenyingBackend(), engine=ExplodingEngine())
        self.assertEqual(out["status"], "denied")
        self.assertNotIn("conclusion", out)

    def test_governed_dispatch_skips_local_engine(self):
        out = handle_pull_request(PAYLOAD, "d4", DeliveryStore(),
                                  GovernedBackend(), engine=ExplodingEngine())
        self.assertEqual(out["status"], "reviewed")
        self.assertTrue(out["dispatched"])
        self.assertEqual(out["conclusion"], "success")
        self.assertEqual(out["check_run_id"], 42)

if __name__ == "__main__":
    unittest.main()
