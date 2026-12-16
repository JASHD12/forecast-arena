# Security policy

Forecast Arena is a research project. It holds no user accounts, takes no payments and stores
no personal data. Its secrets are two API keys kept as GitHub Actions secrets
(`ARENA_LLM_API_KEY`, `ARENA_COINGECKO_API_KEY`) and short-lived AWS roles reached through
GitHub OIDC (no stored AWS keys).

## Reporting a problem

Please do not put details of a vulnerability in a public issue. Open an issue titled
"Security contact" with no details, and the owner will reply with a private channel.

Useful reports for this project:

- a way to read or change a secret, or to run code in a workflow from a fork or a pull request;
- a way to alter the public ledger (the `ledger` branch) without the change showing up in
  `arena verify` (the hash chain);
- a page on the published site that sends data to a third party or runs a third-party script
  (the site's content security policy forbids both).

## What is already in place

- The ledger is append-only and hash-chained; `arena verify` recomputes the chain
  (`src/arena/ledger/verify.py`).
- Scheduled jobs run the code on the `stable` branch, which moves only after CI is green on
  `main` (`.github/workflows/promote.yml`).
- Workflows get the smallest token permissions they need; secrets are passed only to the jobs
  that call the provider.
- Hard caps on LLM spend per day (`src/arena/llm/budget.py`).
