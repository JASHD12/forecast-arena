# Calibration of on-demand estimates (any threshold)

**EVALUATION: an experiment of the lab, not the live record (SPEC 17).**

Result file: `evals/results/lab-estimates-r1.json`, created 2026-12-03T19:35:38Z.

Why companies use it: Checking that a probability computed from a distribution is calibrated is the standard test of any probabilistic forecast.

| Variant | Questions | Brier | ECE |
|---|---|---|---|
| crypto | 200 | 0.118 | 0.123 |
| markets | 120 | 0.21 | 0.1 |
| weather | 885 | 0.1483 | 0.1384 |


- crypto: H-EST1 not met (ECE 0.123, 200 cases).
- markets: H-EST1 not met (ECE 0.1, 120 cases).
- weather: H-EST1 not met (ECE 0.1384, 885 cases).
- Decision rule applied (prereg): estimates are offered only where H-EST1 is met or not yet measurable; topics with a measured estimate: none. Topics without a record here (power until its forecasts carry meta['dist']) stay 'not yet measured'.
- Five thresholds per question at the model's own quantiles 0.1, 0.3, 0.5, 0.7, 0.9; the distribution is the published meta['dist'] or, for crypto, currencies and weather, recomputed from the stored morning context. Power is measured once its forecasts carry meta['dist'] (from 2026-12-04).
- Reliability crypto: 0.0-0.1: 0.1 vs 0.0 (n=16); 0.1-0.2: 0.1 vs 0.0 (n=24); 0.2-0.3: 0.3 vs 0.05 (n=20); 0.3-0.4: 0.3 vs 0.1 (n=20); 0.5-0.6: 0.5 vs 0.425 (n=40); 0.6-0.7: 0.7 vs 0.571 (n=14); 0.7-0.8: 0.7 vs 0.808 (n=26); 0.8-0.9: 0.9 vs 1.0 (n=14); 0.9-1.0: 0.9 vs 1.0 (n=26)
- Reliability markets: 0.0-0.2: 0.1 vs 0.083 (n=24); 0.2-0.3: 0.3 vs 0.286 (n=14); 0.3-0.4: 0.3 vs 0.4 (n=10); 0.5-0.6: 0.5 vs 0.417 (n=24); 0.6-0.7: 0.7 vs 0.5 (n=16); 0.7-0.9: 0.793 vs 0.667 (n=15); 0.9-1.0: 0.9 vs 0.706 (n=17)
- Reliability weather: 0.0-0.1: 0.1 vs 0.067 (n=15); 0.1-0.2: 0.1 vs 0.13 (n=162); 0.2-0.4: 0.3 vs 0.407 (n=177); 0.5-0.6: 0.5 vs 0.729 (n=177); 0.6-0.7: 0.7 vs 1.0 (n=14); 0.7-0.8: 0.7 vs 0.92 (n=163); 0.9-1.0: 0.9 vs 1.0 (n=177)

## What this does and does not show

- Thresholds are drawn at the model's own quantiles: this measures calibration of the distribution, not skill beyond the model.
- Crypto and currencies are centred at zero drift; weather uses fixed error sds.
- Attention has no distribution and is not estimated.

Paid-call cost: US$0.00.
