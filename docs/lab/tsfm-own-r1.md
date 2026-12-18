# Our own small transformer for day-ahead prices vs LightGBM (evaluation)

**EVALUATION: an experiment of the lab, not the live record (SPEC 17).**

Result file: `evals/results/lab-tsfm-own-r1.json`, created 2026-12-06.

Why companies use it: a model written and trained from scratch (nanoGPT-style, CPU only) shows what a gradient-boosting model is measured against; judged in pinball loss and in euros

| Variant | Questions | Cost per day (EUR) | Saving vs no price information (EUR/year) | 95% interval (EUR/year) | Saving vs yesterday's prices (EUR/year) | 95% interval vs yesterday (EUR/year) | Share of perfect foresight % | Hourly pinball loss (EUR/MWh) | 10 to 90 range covers % | Saving vs LightGBM plan (EUR/year) | 95% interval vs LightGBM (EUR/year) | Parameters | Training minutes (CPU) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| profile / tsfm_own | 320 | - | - | - | - | - | - | 7.262 | 71.9 | - | - | - | - |
| profile / lightgbm | 320 | - | - | - | - | - | - | 8.299 | 79.8 | - | - | - | - |
| profile / persistence | 320 | - | - | - | - | - | - | 15.385 | - | - | - | - | - |
| profile / last_week | 320 | - | - | - | - | - | - | 18.954 | - | - | - | - | - |
| profile / climatology | 320 | - | - | - | - | - | - | 15.794 | - | - | - | - | - |
| ev / model_risk (lightgbm) | 320 | 2.1679 | 63.7 | [56.0, 71.7] | 17.5 | [12.9, 22.8] | 83.4 | - | - | - | - | - | - |
| ev / model_risk (tsfm_own) | 320 | 2.1746 | 61.2 | [54.3, 68.6] | 15.1 | [9.4, 21.0] | 80.2 | - | - | - | - | - | - |
| ev / tsfm_own minus lightgbm | 320 | - | - | - | - | - | - | - | - | -2.4 | [-6.4, 0.9] | - | - |
| battery / model_risk (lightgbm) | 320 | -1.3374 | 488.2 | [449.3, 525.5] | 33.0 | [24.1, 42.9] | 93.3 | - | - | - | - | - | - |
| battery / model_risk (tsfm_own) | 320 | -1.3346 | 487.1 | [448.1, 523.5] | 32.0 | [22.8, 42.5] | 93.1 | - | - | - | - | - | - |
| battery / tsfm_own minus lightgbm | 320 | - | - | - | - | - | - | - | - | -1.0 | [-6.0, 3.7] | - | - |
| heatpump / model_risk (lightgbm) | 320 | 0.335 | 116.9 | [105.9, 129.0] | 0.8 | [-0.3, 2.1] | 96.1 | - | - | - | - | - | - |
| heatpump / model_risk (tsfm_own) | 320 | 0.3343 | 117.1 | [105.8, 129.3] | 1.0 | [-0.4, 2.5] | 96.3 | - | - | - | - | - | - |
| heatpump / tsfm_own minus lightgbm | 320 | - | - | - | - | - | - | - | - | 0.2 | [-0.8, 1.3] | - | - |
| tsfm_own / size | 320 | - | - | - | - | - | - | - | - | - | - | 446520 | 4.24 |
| seed 1 / profile | 320 | - | - | - | - | - | - | 7.442 | 68.0 | - | - | - | - |
| seed 1 / ev / tsfm_own minus lightgbm | 320 | - | - | - | - | - | - | - | - | -2.6 | [-6.5, 0.7] | - | - |
| seed 1 / battery / tsfm_own minus lightgbm | 320 | - | - | - | - | - | - | - | - | 2.7 | [-1.5, 6.9] | - | - |
| seed 1 / heatpump / tsfm_own minus lightgbm | 320 | - | - | - | - | - | - | - | - | 0.3 | [-0.8, 1.4] | - | - |
| seed 2 / profile | 320 | - | - | - | - | - | - | 7.737 | 64.1 | - | - | - | - |
| seed 2 / ev / tsfm_own minus lightgbm | 320 | - | - | - | - | - | - | - | - | 0.5 | [-2.5, 3.7] | - | - |
| seed 2 / battery / tsfm_own minus lightgbm | 320 | - | - | - | - | - | - | - | - | -2.3 | [-8.1, 3.4] | - | - |
| seed 2 / heatpump / tsfm_own minus lightgbm | 320 | - | - | - | - | - | - | - | - | 0.7 | [-0.3, 1.8] | - | - |


- EVALUATION, not the live record (I4). Same splits as decision-value-r1; the test year was scored once.
- Test days both arms can forecast: 320 (the transformer needs 21 complete days of context); 17 days with 23 or 25 hours are left out.
- H-TS1 (pinball within 5% of LightGBM): ratio 0.875, met.
- Stages: pretrain, mid-train, post-train; checkpoints chosen on validation days only. The corpus is one series (German hourly day-ahead prices), so pretraining is self-supervised next-day prediction on the train split, not a multi-source corpus.
- Weights sha256 (headline seed): dd181d4e7471d6b46bb391354cae5c293995e0554798da4a53f9dc46c9e02276

## What this does and does not show

- One series, one market, one test year; seeds are reported, not averaged away.
- A small model trained on CPU; no claim against established foundation models.
- Spot energy only, illustrative device parameters (see decision-value-r1).

Paid-call cost: US$0.00.
