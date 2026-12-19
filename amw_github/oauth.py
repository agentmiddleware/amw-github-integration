"""GitHub OAuth App flow helpers (sign-in), separate from the GitHub App."""
from __future__ import annotations

import json
import urllib.parse
import urllib.request


def build_authorize_url(client_id: str, redirect_uri: str, state: str,
                        scope: str = "read:user user:email") -> str:
    params = urllib.parse.urlencode({
        "client_id": client_id, "redirect_uri": redirect_uri,
        "state": state, "scope": scope,
    })
    return f"https://github.com/login/oauth/authorize?{params}"


def exchange_code(client_id: str, client_secret: str, code: str, post=None) -> dict:
    """Exchange an OAuth callback code for an access token.

    The client secret comes from the environment only; it is never logged
    or returned.
    """
    def default_post(url: str, body: dict) -> dict:
        req = urllib.request.Request(
            url, data=urllib.parse.urlencode(body).encode(), method="POST",
            headers={"Accept": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode())

    return (post or default_post)(
        "https://github.com/login/oauth/access_token",
        {"client_id": client_id, "client_secret": client_secret, "code": code},
    )
