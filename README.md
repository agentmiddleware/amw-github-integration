# amw-github-integration

Agent Middleware GitHub integration — Engine Review Pass for PR review and verification.

**Authorize one agent action. Charge it once. Prove what happened.**

When a pull request opens or updates, this service:

1. Verifies the GitHub webhook signature (`X-Hub-Signature-256`).
2. Claims the delivery exactly once — GitHub webhooks are at-least-once, so a
   redelivery of the same `X-GitHub-Delivery` is a duplicate and never re-runs.
3. Asks Agent Middleware to authorize the review, with a deterministic
   idempotency key derived from installation + repo + PR + head SHA + action
   (never the delivery GUID — GitHub can redeliver the same event under a new
   GUID) — a retry maps to the *same* authorization, never a second charge.
4. Runs the review through a pluggable engine and completes a GitHub check run.
5. Returns the AMW receipt for the run, so what happened is provable.

No review engine is configured by default: the check completes as `neutral`
with an explanatory summary, never a fabricated PASS. Plug a real engine in by
implementing `review(repo, pr_number, head_sha)` (see `amw_github/handlers.py`).

## Status

Core built and tested (29 unit tests + live server smoke tests, including
the MCP upstream endpoint). **Not yet live.** The AMW endpoint question is
settled: AMW governs a tool call via `POST /mcp`, and this service both
calls it (governed backend) and serves as the registered upstream tool
`github.engine_review` (its own `/mcp` endpoint). Remaining activation
steps — private key generation, installation, webhook enablement, tool
registration on the gateway, and a scoped permit — are listed in
[docs/setup.md](docs/setup.md). Ownership and permissions are already fixed:
the GitHub App, OAuth app, and this repo all belong to the `agentmiddleware`
org, with Checks and Pull requests at Read & write. Nothing in this repo
contains secrets; all credentials come from environment variables.

## Quick start

```bash
python3 -m unittest discover -s tests -v   # run the tests (stdlib only)
cp .env.example .env                       # fill in your values, never commit it
python3 -m amw_github.server               # serve /health, /webhook, /auth/github/callback
```

Runtime requirements: Python 3.11+ and `openssl` (used for RS256 JWT signing).
No third-party Python packages.

## Configuration

| Variable | Purpose |
|---|---|
| `GITHUB_APP_ID` | GitHub App ID (Agent Middleware app: 6298109) |
| `GITHUB_APP_PRIVATE_KEY_PATH` / `GITHUB_APP_PRIVATE_KEY_PEM` | App private key (generate in GitHub App settings; store in a secrets manager) |
| `GITHUB_WEBHOOK_SECRET` | Webhook secret; signatures are rejected without a match |
| `GITHUB_OAUTH_CLIENT_ID` / `GITHUB_OAUTH_CLIENT_SECRET` | OAuth App credentials for sign-in |
| `AMW_API_BASE` | AMW API base, default `https://api.agentmiddleware.dev` |
| `AMW_API_KEY` | AMW API key (`X-API-Key`). Governed mode requires this **and** the two rows below; if any is missing, a local receipt backend runs and nothing is charged |
| `AMW_PERMIT_ID` | Scoped AMW permit for the review tool (minted by the operator; no default) |
| `AMW_TOOL_NAME` | The registered AMW upstream tool to call: `github.engine_review` (no default) |
| `DELIVERY_STORE_PATH` | SQLite file for exactly-once delivery claims |
| `HOST` / `PORT` | Listen address, default `0.0.0.0:8080` |

## Architecture

See [docs/architecture.md](docs/architecture.md).

## Support

1@christophersellers.com — see [SECURITY.md](SECURITY.md) for vulnerability reports.

## License

MIT — see [LICENSE](LICENSE).
