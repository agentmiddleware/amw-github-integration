# Security Policy

## Reporting a vulnerability

Email **1@christophersellers.com** with the details. Please do not open a
public issue for a vulnerability, and never include real credentials, private
keys, webhook secrets, or access tokens in any report or issue.

## Supported versions

Only the latest `main` is supported.

## Design notes

- Webhook payloads are accepted only with a valid `X-Hub-Signature-256`.
- All secrets are supplied through environment variables; none are stored in
  this repository, logged by the server, or returned in HTTP responses
  (the OAuth callback never returns the access token to the browser).
- GitHub App private keys should be generated in GitHub App settings and kept
  in a secrets manager, never committed.
