# Pre-registration: our own small time-series transformer (tsfm-own-r1)

Experiment id: `tsfm-own-r1`. Registered 2026-12-06, **before the first real training run**. An **evaluation** (I4): it never enters
the live scores, writes nothing to the ledger and changes no live forecaster (I8). Idea and structure follow Karpathy's nanoGPT
(model) and nanochat (stages, one size dial, a run report); see `docs/project/handoff/karpathy-repos.md` (K1). New code only:
`src/arena/lab/tsfm/`.

## Question

Can a transformer that we write and train from scratch on a CPU (about 0.4 M parameters) forecast the 24 hourly German day-ahead
prices of day D from the days up to D-1 as well as the gradient-boosting profile model of `decision-value-r1`, and does it plan a
flexible load at a similar euro cost? A negative answer is a result and is published.

## Data and splits (identical to `decision-value-r1`, by delivery day)

SMARD filter 4169, hourly, from the on-disk cache. **Train** targets to 2025-05-31; **validation** 2025-06-01 to 2025-10-31;
**test** 2025-11-01 to 2026-10-31, scored **once**. Days with 23 or 25 hours or a missing hour are left out (counted). The
corpus is only this one series: no other series is cached, so "pretraining" here is self-supervised next-day prediction on the
train split, not a multi-source corpus. The sha256 of the day matrix goes into the result.

## Model (one dial: `depth`)

Decoder-only transformer on **day patches**: each patch is the 24 hourly prices of one day, scaled by the running mean and standard
deviation of the window so far (causal). Linear patch embedding, learned position embedding, `depth` blocks (pre-LayerNorm, causal
self-attention with `depth` heads, GELU MLP), width `64 x depth`, a head that outputs 24 x 13 quantiles of the next day (levels as
`arena.decision.value.LEVELS`), sorted so quantiles never cross. The headline run uses `depth = 2`.

## Stages

1. **Pretrain:** context of 14 day patches, calendar-free, loss at every position from the fourth (next-day pinball), AdamW.
2. **Mid-train:** adds an embedding of the *next* day's calendar (weekday, month, holiday; known in advance) and a context of up to
   28 days, lower learning rate.
3. **Post-train:** loss only at the last position (the lock-time task of D given days up to D-1), lower learning rate again.
Each stage keeps the checkpoint with the lowest **validation** pinball; the test period is not used for any choice.

## Comparison and metrics

Arms on the same test days: the transformer, the LightGBM profile model (`power_profile`) and the three baselines of
`decision-value-r1` (I7). Metrics: mean pinball over hours and levels, 10 to 90 coverage, and the euro saving of the `model_risk`
policy for the three scenarios of `decision-value-r1` with the risk weight chosen on the validation days, each against the same
policy fed by LightGBM, as a paired day-block bootstrap difference (EUR a year). Seeds 0, 1, 2 are all reported; the headline is
seed 0, fixed now. Parameters count and training minutes are reported.

## Decision rule (fixed)

H-TS1: the transformer's test pinball is within 5 % of LightGBM's. H-TS2: the transformer's `model_risk` saving is not lower than
LightGBM's by more than the width of the interval (paired interval contains 0 or is positive). Either may fail; the card says which.
Not claimed: that this model is better than established foundation models; it is a small model trained on one series.

## Amendment, same day, before the real run

Fixed training budget (steps of 32 random windows, AdamW weight decay 0.01, gradient clip 1.0): pretrain 3000 steps at learning
rate 1e-3 with context 14; mid-train 1500 steps at 3e-4 with context 21; post-train 1500 steps at 1e-4 with context 21, validation
every 100 steps. A 50-step smoke run on the train and validation days (no test day) checked that the code runs; it was not used to
choose any setting. Because the context is 21 days, the transformer needs 21 complete days before a target; the comparison uses
only test days that **both** arms can forecast, and the number of days is reported.
