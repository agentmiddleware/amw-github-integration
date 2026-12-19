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
8. **Confirm the AMW authorize endpoint.** `AMW_AUTHORIZE_PATH` defaults to
   `/v1/actions/authorize`; verify the real path/payload against the live
   AMW v1.3.0 API (`X-API-Key` auth) before setting `AMW_API_KEY` in
   production. Until then the service runs on the local receipt backend and
   charges nothing.
9. **Plug in a review engine** implementing
   `review(repo, pr_number, head_sha) -> {"conclusion", "summary"}` and pass a
   configured `GitHubClient` into `handle_pull_request` (server wiring) so
   check runs are posted.

## Verify

```bash
python3 -m unittest discover -s tests -v
curl https://<your-host>/health
# GitHub App settings -> Advanced -> Recent Deliveries: a ping should return 200
```
