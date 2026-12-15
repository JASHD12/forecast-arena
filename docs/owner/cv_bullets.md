# CV bullets (draft, generated)

Edit freely, but keep every number tied to a result file. Regenerate with `python scripts/cv_bullets.py` after results change. Do not add employer names or claims about companies here.

- Built a pre-registered backtest that prices an hourly German day-ahead price forecast in euros: scheduling a home battery on it saves 481 EUR a year (95% interval [444.3, 514.8]), 93.2% of perfect foresight, and +32 EUR against planning on yesterday's prices; an electric car 60 EUR a year (LightGBM quantile models, day-block bootstrap, linear-programming scheduler, spot energy only).
- Wrote a 446,520-parameter transformer from scratch in PyTorch (plus its forward pass in TypeScript for the browser) and trained it on a CPU in three stages: pinball loss 7.262 against 8.299 for LightGBM on a held-out year, a tie in euros; a capped hyperparameter search (30 of 216 configurations) gained on validation and not on the test year (gain -0.031 [-0.290, 0.227]), which is published as selection optimism.
- Specified an append-only, hash-chained forecast ledger and an as-of data gateway so no forecaster can see data from after its forecast time; every published number is computed from the ledger by code.
- Evaluated an LLM agent with golden sets, a USD spend cap and a gated improvement loop (candidate prompts tested on a held-out validation split; the first paid round found none that passed the pre-registered gate, and the negative result is published); a read-only SQL analyst reached 34/40 execution accuracy.
- Served a 1.5B open model with llama.cpp on a CI runner (median 23 s per answer, 24 questions) and in an arm64 AWS Lambda (upper-bound US$10.13 per 1,000 answers), with Terraform, keyless GitHub OIDC and a US$10 monthly budget action.
- Ran the project as a specification plus an operating manual for an AI coding agent (integrity rules, task backlog, CI gates); reviewed and merged every pull request.
