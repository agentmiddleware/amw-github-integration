# Contributing

1. Run the tests before opening a PR: `python3 -m unittest discover -s tests -v`
2. Keep the runtime stdlib-only (Python 3.11+ plus `openssl`); new dependencies
   need a justification in the PR description.
3. Never commit secrets, `.env` files, private keys, or delivery databases.
4. Exactly-once is the product: any change to delivery claiming, idempotency
   keys, or authorization must come with a test proving a duplicate cannot
   re-run or re-charge the action.
