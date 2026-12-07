# Pre-registration: a residual transformer over LightGBM (residual-tx-r1)

Experiment id: `residual-tx-r1`. Registered 2026-12-07, **before the first real run**. An **evaluation** (I4): no ledger write, no live
forecaster (I8). Idea (not code) from the public write-up of Uber's DeepETA (a learned correction on top of a production estimate;
see docs/SOURCES.md). New code only: `src/arena/lab/residual_tx.py`.

## Question

Does a small transformer over the 24 hours of a day, fed with LightGBM's 13 quantile forecasts and two baseline profiles, learn a
correction that lowers the pinball loss of the LightGBM profile model on unseen days? Expected: **no**, because the correction can
only be trained on the validation period (about 150 days). A negative answer is a result and is published.

## Data and splits (as `decision-value-r1`)

SMARD hourly day-ahead prices. LightGBM predictions come from the walk-forward `predict_period` (refit every 91 days on targets
known at the block's first lock). **Train of the correction:** the first 128 days of the validation period 2025-06-01 to 2025-10-31;
the last 25 validation days are the early-stopping holdout. **Test:** 2025-11-01 to 2026-10-31, scored **once**.

## Model

One token per hour: 13 LightGBM quantiles and the persistence and last-week prices of that hour, all scaled by the day's standard
deviation of yesterday's profile (at least 10 EUR/MWh), plus the median of LightGBM, an hour embedding; two pre-LayerNorm encoder
layers (width 64, 4 heads), a head that outputs 13 corrections initialised to zero, so the model starts as LightGBM. Output =
sorted(LightGBM quantiles + correction x scale). AdamW, pinball loss, seed 0; the epoch with the lowest holdout pinball is kept.

## Metrics, hypotheses, decision rule

Mean pinball over hours and levels on the test days both arms can forecast; paired per-day difference with the day-block bootstrap.
The euro value (battery, EV, heat-pump scenarios, `model_risk` policy) is reported as in `tsfm-own-r1`; its risk weight is chosen on
the validation days, where the correction was trained, so the euro rows are optimistic for the residual arm and are labelled so.
- **H-RX1:** the residual arm's mean pinball is lower than LightGBM's with an interval whose upper end is below 0. **Expected: not
  met.** If not met, nothing changes anywhere; the result is published as it is.

## Limits

One seed, about 150 training days, one market. The result says nothing about residual models trained on a larger history.
