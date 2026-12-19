# Setup — what exists, and the activation steps that remain

## Already created (Dec 19, 2026, owner: agentmiddleware org)

Created under PetrefiedThunder, then transferred to the `agentmiddleware`
org the same day (IDs and slugs preserved):

- GitHub Developer Program: `agentmiddleware` org and `PetrefiedThunder` enrolled.
- GitHub App **Agent Middleware** — App ID `6298109`, slug `agent-middleware`,
  homepage https://www.agentmiddleware.dev, webhook **off**, permissions:
  Metadata + Contents read-only, **Pull requests + Checks read & write**,
  installable only on the org, not installed, **no private key generated**.
- OAuth App **Agent Middleware** — Client ID `Ov23lipL1ojOcPPTCWwo`,
  homepage + callback https://www.agentmiddleware.dev,
  **no client secret generated**.
- This repository, with the integration core and tests.

## Activation steps (in order)

1. ~~Fix ownership / install scope~~ — **done Dec 19, 2026** (transferred above).
2. ~~Raise permissions~~ — **done Dec 19, 2026**: Checks and Pull requests
   are Read & write on the GitHub App.
3. **Generate the GitHub App private key** in App settings and store it in a
   secrets manager. Set `GITHUB_APP_ID` + `GITHUB_APP_PRIVATE_KEY_PATH`.
   Never commit the key.
4. **Generate the OAuth client secret** (if sign-in is wanted) and set
   `GITHUB_OAUTH_CLIENT_ID` / `GITHUB_OAUTH_CLIENT_SECRET`. Point the OAuth
   callback at `https://<your-host>/auth/github/callback` once deployed.
5. **Deploy the server** (e.g. Railway) with the env vars from `.env.example`,
   including a persistent `DELIVERY_STORE_PATH` volume.
6. **Enable the webhook** on the GitHub App: set the webhook URL to
   `https://<your-host>/webhook`, generate a webhook secret, set
   `GITHUB_WEBHOOK_SECRET` to match, check **Active**, and subscribe to
   **Pull requests** events.
7. **Install the app** on the target repositories.
8. ~~Confirm the AMW authorize endpoint~~ — **resolved Dec 19, 2026**: there
   is no `/v1/actions/authorize` in AMW v1.3.0. AMW governs a tool call via
   `POST /mcp` (JSON-RPC `tools/call`, permit + idempotency key in
   `params._meta`). The integration was patched to that shape (v0.2.0):
   `GovernedAmwBackend`, plus this service's own `/mcp` endpoint exposing
   the tool **`github.engine_review`** for AMW to dispatch to.
9. **Register the tool on the AMW gateway** (operator step, production is a
   separate approval): deploy this service so its `/mcp` endpoint is
   reachable, then point the gateway's upstream configuration at it —
   `MCP_UPSTREAM_URL=https://<this-host>/mcp`,
   `MCP_UPSTREAM_MULTI_TOOL_ENABLED=true`,
   `MCP_UPSTREAM_TOOL_ALLOWLIST` including `github.engine_review`,
   `MCP_UPSTREAM_CREDITS_PER_CALL` set to the per-review price.
   ⚠️ The production gateway currently serves a *different* upstream
   (financial tools) through its single upstream URL. Registering this
   service as the upstream would displace it; the alternatives are
   (a) host `github.engine_review` on that same upstream server, or
   (b) gateway multi-upstream support. Decide before touching production;
   staging first is the safe path.
10. **Mint a scoped permit** for `github.engine_review` (operator step;
    production mints need explicit approval) and set `AMW_API_KEY`,
    `AMW_PERMIT_ID`, `AMW_TOOL_NAME=github.engine_review` in the
    deployment secrets. Governed mode activates only when all three are
    set; `/health` reports `amw_mode`.
11. **Plug in a review engine** implementing
   `review(repo, pr_number, head_sha) -> {"conclusion", "summary"}` and pass a
   configured `GitHubClient` into the server wiring so the upstream
   `tools/call` posts check runs. Note AMW's own Engine Review Pass gate
   counts `REVIEW:` markers only from OWNER/MEMBER/COLLABORATOR authors —
   a verdict posted as `agent-middleware[bot]` is ignored by that gate, so
   this integration reports verdicts as **check runs**, not review comments.

## Verify

```bash
python3 -m unittest discover -s tests -v
curl https://<your-host>/health
# GitHub App settings -> Advanced -> Recent Deliveries: a ping should return 200
```
