# Architecture

```
GitHub (pull_request event)
        |  X-GitHub-Delivery, X-Hub-Signature-256
        v
  server.py  ── verify_signature() ── reject on mismatch (401)
        |
        v
  handlers.handle_pull_request()
        |
        ├─ 1. DeliveryStore.claim(delivery_id)   [SQLite, exactly once]
        |        duplicate -> {"status": "duplicate"}, stop
        |
        ├─ 2. AMW authorize                      [exactly once, economically]
        |        idempotency_key = sha256(installation|repo|pr|head_sha|action)
        |        HttpAmwBackend: POST AMW_API_BASE + AMW_AUTHORIZE_PATH
        |                        headers X-API-Key, Idempotency-Key
        |        LocalReceiptBackend (no AMW key): local receipt digest,
        |                        mode="local", nothing charged
        |
        ├─ 3. ReviewEngine.review()              [pluggable; default Null
        |                                          engine -> neutral, never
        |                                          a fabricated PASS]
        |
        └─ 4. GitHubClient: create + complete check run (needs Checks: write)
                 |
                 v
        response: {status, conclusion, receipt}
```

## Components

| Module | Responsibility |
|---|---|
| `amw_github/server.py` | HTTP endpoints: `/health`, `/webhook`, `/auth/github/callback` |
| `amw_github/webhook.py` | HMAC-SHA256 webhook signature verification |
| `amw_github/dedupe.py` | Exactly-once delivery claims (SQLite, persistent) |
| `amw_github/amw_client.py` | Idempotency keys + AMW authorization + receipts |
| `amw_github/github_auth.py` | GitHub App JWT (RS256 via openssl) -> installation token |
| `amw_github/github_client.py` | Check runs and PR comments via the GitHub REST API |
| `amw_github/oauth.py` | OAuth App sign-in: authorize URL + code exchange |
| `amw_github/handlers.py` | The claim -> authorize -> review -> receipt pipeline |
| `amw_github/config.py` | Environment-only configuration; no hard-coded secrets |

## Why two exactly-once gates

GitHub delivers webhooks at-least-once, and HTTP retries happen at every hop.
Gate 1 (delivery claim) stops the same delivery from running twice locally.
Gate 2 (deterministic AMW idempotency key) stops two *different* deliveries
for the same PR head — or a crash between authorize and record — from becoming
two charges: the key is a pure function of the work, so AMW sees one action.
