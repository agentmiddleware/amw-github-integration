import hashlib
import hmac
import unittest

from amw_github.webhook import verify_signature


class SignatureTests(unittest.TestCase):
    def setUp(self):
        self.secret = "test-secret"
        self.body = b'{"action":"opened"}'
        mac = hmac.new(self.secret.encode(), self.body, hashlib.sha256).hexdigest()
        self.good = "sha256=" + mac

    def test_valid(self):
        self.assertTrue(verify_signature(self.secret, self.body, self.good))

    def test_tampered_body(self):
        self.assertFalse(verify_signature(self.secret, self.body + b" ", self.good))

    def test_missing_and_malformed(self):
        self.assertFalse(verify_signature(self.secret, self.body, None))
        self.assertFalse(verify_signature(self.secret, self.body, "md5=abc"))
        self.assertFalse(verify_signature("", self.body, self.good))


if __name__ == "__main__":
    unittest.main()
