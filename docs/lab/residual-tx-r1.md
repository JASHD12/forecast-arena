# A residual transformer over LightGBM for day-ahead prices (evaluation)

**EVALUATION: an experiment of the lab, not the live record (SPEC 17).**

Result file: `evals/results/lab-residual-tx-r1.json`, created 2026-12-07.

Why companies use it: a learned correction on a production estimate is a common pattern; measured here

| Variant | Questions | Cost per day (EUR) | Saving vs no price information (EUR/year) | 95% interval (EUR/year) | Saving vs yesterday's prices (EUR/year) | 95% interval vs yesterday (EUR/year) | Share of perfect foresight % | Hourly pinball loss (EUR/MWh) | 10 to 90 range covers % | Saving vs LightGBM plan (EUR/year) | 95% interval vs LightGBM (EUR/year) | Parameters |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| profile / residual_tx | 348 | - | - | - | - | - | - | 8.331 | 66.5 | - | - | - |
| profile / lightgbm | 348 | - | - | - | - | - | - | 8.184 | 79.5 | - | - | - |
| profile / persistence | 348 | - | - | - | - | - | - | 15.211 | - | - | - | - |
| profile / last_week | 348 | - | - | - | - | - | - | 18.964 | - | - | - | - |
| profile / climatology | 348 | - | - | - | - | - | - | 15.591 | - | - | - | - |
| ev / model_risk (lightgbm) | 348 | 2.1306 | 60.5 | [53.6, 68.1] | 16.3 | [11.8, 21.1] | 82.2 | - | - | - | - | - |
| ev / model_risk (residual_tx) | 348 | 2.1314 | 60.2 | [53.7, 67.5] | 16.0 | [11.3, 21.1] | 81.8 | - | - | - | - | - |
| ev / residual_tx minus lightgbm | 348 | - | - | - | - | - | - | - | - | -0.3 | [-2.2, 1.8] | - |
| battery / model_risk (lightgbm) | 348 | -1.3169 | 480.7 | [444.3, 514.8] | 32.1 | [23.8, 42.1] | 93.2 | - | - | - | - | - |
| battery / model_risk (residual_tx) | 348 | -1.2375 | 451.7 | [418.2, 484.1] | 3.2 | [-10.9, 16.2] | 87.6 | - | - | - | - | - |
| battery / residual_tx minus lightgbm | 348 | - | - | - | - | - | - | - | - | -29.0 | [-37.9, -21.3] | - |
| heatpump / model_risk (lightgbm) | 348 | 0.3321 | 115.1 | [105.0, 125.8] | 0.7 | [-0.4, 1.9] | 96.2 | - | - | - | - | - |
| heatpump / model_risk (residual_tx) | 348 | 0.3387 | 112.7 | [103.1, 122.4] | -1.7 | [-5.0, 0.8] | 94.2 | - | - | - | - | - |
| heatpump / residual_tx minus lightgbm | 348 | - | - | - | - | - | - | - | - | -2.4 | [-5.5, -0.3] | - |
| residual_tx / size | 348 | - | - | - | - | - | - | - | - | - | - | 70541 |
| pinball gain (lightgbm minus residual_tx) | 348 | - | - | - | - | - | - | -0.147 [-0.475, 0.174] | - | - | - | - |


- EVALUATION, not the live record (I4). Same splits as decision-value-r1; the test year was scored once. The correction was trained on the first 128 validation days; the last 25 were the early-stopping holdout.
- H-RX1 (residual beats LightGBM, interval above 0): gain -0.147 [-0.475, 0.174], not met.
- The euro rows use a risk weight chosen on validation days where the correction was trained, so they are optimistic for the residual arm.

## What this does and does not show

- One seed, about 150 training days, one market.
- Says nothing about residual models trained on a longer history.

Paid-call cost: US$0.00.
