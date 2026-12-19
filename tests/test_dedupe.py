import tempfile
import unittest

from amw_github.dedupe import DeliveryStore


class DedupeTests(unittest.TestCase):
    def test_claim_exactly_once(self):
        store = DeliveryStore()
        self.assertTrue(store.claim("delivery-1"))
        self.assertFalse(store.claim("delivery-1"))
        self.assertTrue(store.claim("delivery-2"))

    def test_claim_persists(self):
        with tempfile.NamedTemporaryFile(suffix=".sqlite3") as fh:
            path = fh.name
        first = DeliveryStore(path)
        self.assertTrue(first.claim("delivery-9"))
        second = DeliveryStore(path)
        self.assertFalse(second.claim("delivery-9"))
        self.assertTrue(second.seen("delivery-9"))

    def test_empty_delivery_rejected(self):
        with self.assertRaises(ValueError):
            DeliveryStore().claim("")


if __name__ == "__main__":
    unittest.main()
