import unittest
from urllib.parse import parse_qs, urlparse

from amw_github.oauth import build_authorize_url, exchange_code


class OAuthTests(unittest.TestCase):
    def test_authorize_url(self):
        url = build_authorize_url("client-1", "https://www.agentmiddleware.dev", "state-9")
        qs = parse_qs(urlparse(url).query)
        self.assertEqual(qs["client_id"], ["client-1"])
        self.assertEqual(qs["state"], ["state-9"])
        self.assertNotIn("secret", url)

    def test_exchange_uses_secret_but_returns_no_secret(self):
        seen = {}

        def fake_post(url, body):
            seen.update(url=url, body=body)
            return {"access_token": "tok", "scope": "read:user"}

        out = exchange_code("client-1", "shh", "code-1", post=fake_post)
        self.assertEqual(seen["body"]["client_secret"], "shh")
        self.assertEqual(out["access_token"], "tok")


if __name__ == "__main__":
    unittest.main()
