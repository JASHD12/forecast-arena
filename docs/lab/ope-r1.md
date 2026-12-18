# Off-policy evaluation and a contextual bandit for choosing a forecaster

**EVALUATION: an experiment of the lab, not the live record (SPEC 17).**

Result file: `evals/results/lab-ope-r1.json`, created 2026-12-06T22:39:42Z.

Why companies use it: experimentation platforms evaluate a new policy from logged bandit feedback with IPS, SNIPS and doubly robust estimators; here they are checked against known truth

| Variant | Questions | Brier | Mean error (bias) | Root mean square error |
|---|---|---|---|---|
| estimator / ips | 376 | - | -0.00066 | 0.01674 |
| estimator / snips | 376 | - | -0.00079 | 0.01274 |
| estimator / dm | 376 | - | -0.00066 | 0.01184 |
| estimator / dr | 376 | - | -0.00049 | 0.01241 |
| policy / linucb | 714 | 0.1472 | - | - |
| policy / base_rate | 714 | 0.2395 | - | - |
| policy / persistence | 714 | 0.2361 | - | - |
| policy / ml | 714 | 0.1382 | - | - |
| policy / equal_mean | 714 | 0.1817 | - | - |
| policy / uniform_random | 714 | 0.2045 | - | - |


- EVALUATION, not the live record (I4). 714 questions over 20 batch days answered by every arm (base_rate, persistence, ml); the first half of the days fits the target policy, the 376 questions of the second half are the evaluation set. True value of the target policy: 0.14923 (mean Brier).
- Target policy (best arm per domain on the first half): power ml, weather ml, attention ml, crypto base_rate, markets ml.
- H-OPE1 (DR RMSE < IPS RMSE): 0.01241 vs 0.01674, met.
- H-OPE2 (SNIPS RMSE < IPS RMSE): 0.01274 vs 0.01674, met.
- H-OPE3 (LinUCB beats uniform random, paired): gain 0.0574 [0.0447, 0.0711], met.
- LinUCB chose: base_rate 0.144, persistence 0.097, ml 0.759.

## What this does and does not show

- A few weeks of record: every interval is wide; this checks the mechanism.
- Simulated logs choose arms uniformly at random; real logging policies are not uniform and need propensities.
- LinUCB sees one arm's loss per question; the references see all arms.

Paid-call cost: US$0.00.
