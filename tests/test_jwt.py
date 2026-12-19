import base64
import json
import subprocess
import tempfile
import unittest

from amw_github.github_auth import create_jwt, get_installation_token


def _decode(segment: str) -> dict:
    return json.loads(base64.urlsafe_b64decode(segment + "=" * (-len(segment) % 4)))


class JwtTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.NamedTemporaryFile(suffix=".pem", delete=False)
        cls.tmp.close()
        subprocess.run(["openssl", "genpkey", "-algorithm", "RSA",
                        "-pkeyopt", "rsa_keygen_bits:2048",
                        "-out", cls.tmp.name], check=True, capture_output=True)
        with open(cls.tmp.name) as fh:
            cls.pem = fh.read()

    def test_claims_and_lifetime(self):
        token = create_jwt("6298109", self.pem, now=1_700_000_000)
        header, payload, _sig = token.split(".")
        self.assertEqual(_decode(header)["alg"], "RS256")
        claims = _decode(payload)
        self.assertEqual(claims["iss"], "6298109")
        self.assertLessEqual(claims["exp"] - claims["iat"], 600)

    def test_signature_verifies(self):
        token = create_jwt("6298109", self.pem, now=1_700_000_000)
        head, payload, sig = token.split(".")
        pub = tempfile.NamedTemporaryFile(suffix=".pem", delete=False)
        pub.close()
        subprocess.run(["openssl", "pkey", "-in", self.tmp.name, "-pubout",
                        "-out", pub.name], check=True, capture_output=True)
        sig_file = tempfile.NamedTemporaryFile(delete=False)
        sig_file.write(base64.urlsafe_b64decode(sig + "=" * (-len(sig) % 4)))
        sig_file.close()
        proc = subprocess.run(
            ["openssl", "dgst", "-sha256", "-verify", pub.name,
             "-signature", sig_file.name],
            input=f"{head}.{payload}".encode(), capture_output=True)
        self.assertIn(b"Verified OK", proc.stdout)

    def test_installation_token_exchange(self):
        seen = {}

        def fake_post(url, body, headers):
            seen.update(url=url, headers=headers)
            return {"token": "installation-token"}

        token = get_installation_token("jwt-value", 42, post=fake_post)
        self.assertEqual(token, "installation-token")
        self.assertIn("/app/installations/42/access_tokens", seen["url"])
        self.assertEqual(seen["headers"]["Authorization"], "Bearer jwt-value")


if __name__ == "__main__":
    unittest.main()
