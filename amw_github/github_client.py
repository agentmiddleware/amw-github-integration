"""Minimal GitHub REST client used by the integration (stdlib only).

Posting check runs requires the GitHub App to have Checks: Read & write;
posting PR comments requires Pull requests: Read & write. With the current
read-only permissions these calls return 403 — see docs/setup.md.
"""
from __future__ import annotations

import json
import urllib.request

API = "https://api.github.com"


def _request(method: str, url: str, token: str, body: dict | None = None) -> dict:
    req = urllib.request.Request(
        url,
        data=json.dumps(body).encode() if body is not None else None,
        method=method,
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "Content-Type": "application/json",
            "X-GitHub-Api-Version": "2022-11-28",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        raw = resp.read().decode()
        return json.loads(raw) if raw else {}


class GitHubClient:
    """token_provider: callable returning a fresh installation token."""

    def __init__(self, token_provider, request=_request):
        self._token_provider = token_provider
        self._request = request

    def create_check_run(self, repo: str, head_sha: str, name: str = "AMW Engine Review") -> dict:
        return self._request(
            "POST", f"{API}/repos/{repo}/check-runs", self._token_provider(),
            {"name": name, "head_sha": head_sha, "status": "in_progress"},
        )

    def complete_check_run(self, repo: str, check_run_id: int, conclusion: str, summary: str) -> dict:
        return self._request(
            "PATCH", f"{API}/repos/{repo}/check-runs/{check_run_id}", self._token_provider(),
            {"status": "completed", "conclusion": conclusion,
             "output": {"title": "AMW Engine Review", "summary": summary}},
        )

    def create_issue_comment(self, repo: str, issue_number: int, body: str) -> dict:
        return self._request(
            "POST", f"{API}/repos/{repo}/issues/{issue_number}/comments",
            self._token_provider(), {"body": body},
        )
