# A capped, logged search over the transformer's configuration (evaluation)

**EVALUATION: an experiment of the lab, not the live record (SPEC 17).**

Result file: `evals/results/lab-autoresearch-r1.json`, created 2026-12-06.

Why companies use it: the autoresearch loop of Karpathy, made reproducible, capped and scored once on test

| Variant | Questions | Trials | Test pinball (EUR/MWh) | Validation pinball (EUR/MWh) |
|---|---|---|---|---|
| search / trials | 30 | 30 of 216; kept 7, crashed 0 | - | - |
| search / best configuration | 30 | context=14, depth=1, dropout=0.1, lr_scale=1.0, optimizer=muon, weight_decay=0.1 | - | - |
| test / default | 320 | - | 7.262 | - |
| test / best | 320 | - | 7.293 | - |
| test / lightgbm | 320 | - | 8.299 | - |
| gain on test (default minus best) | 320 | - | -0.031 [-0.290, 0.227] | - |
| gain on validation (default minus best) | 320 | - | - | 0.321 |


- EVALUATION, not the live record (I4). 30 trials, the registered cap; every trial is in evals/autoresearch/results.tsv, including discards and crashes.
- H-AR1 (best beats default on test): gain -0.031 [-0.290, 0.227], not met (the interval includes 0 or is negative).
- H-AR2 (selection optimism): validation gain 0.321 against test gain -0.031.
- The test year was scored once (a second call raises an error in the code).

## What this does and does not show

- 30 trials in a space of 216; not claimed to be optimal.
- One series, one seed per trial; differences between close trials are noise.

Paid-call cost: US$0.00.
