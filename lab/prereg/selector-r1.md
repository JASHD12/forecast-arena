# Pre-registration: the forecaster selector for "Ask any question" (`selector-r1`) and the estimate replay (`estimates-r1`)

Experiment ids: `selector`, `estimates`. Registered 2026-12-03, **before the selector or the estimate replay was run on any
outcome** (SPEC 17, rule L2). Owner decisions of the same day: on-demand answers for any threshold are allowed as labelled estimates (D1),
and the choice of forecaster is a trained selector, pre-registered and evaluated before it is shown (D2). Evaluation only: nothing here
changes a live forecaster, prompt, threshold or version (I8), and nothing is written to the ledger (I1, I2).

## What is fitted

Per cell `(domain, template)`, for each forecaster `f` that has answered questions of the cell, the shrunk mean Brier loss

    s(f, cell) = (sum_loss + K * prior(f, domain)) / (n + K)         K = 10

where `prior(f, domain)` is the forecaster's mean Brier loss over the whole domain in the same training data (0.25, the coin flip, if it
has none). Pool P1 holds every forecaster except the combiners `bandit_hedge` and `ensemble` (they are functions of the others). Pool P2
holds `ml` and, for the power topic only, the reference estimate `power_estimate` recomputed from the stored morning context
(`src/arena/agent/quant.py`); every other topic has no reference model, so P2 is `ml` alone there.

Two selector rules, both evaluated:

- **`select`:** for a question, the forecaster with the lowest `s(f, cell)` among those that answered it, provided the cell has at least
  `MIN_CELL = 10` training forecasts of that forecaster; otherwise its domain-level shrunk loss; otherwise `ml`.
- **`blend`:** the weighted mean of the answering forecasters' probabilities, `w ~ exp(-eta * n_eff * s)` with `eta = hedge_eta(rounds, K)`
  from `arena.forecasters.bandit` and `n_eff` the cell's training question count (the Hedge form of `bandit_hedge`, at cell level).

## Walk-forward rule (I3)

For each batch day `D`, fit only on questions whose batch day is at most `D - LAG_DAYS` (`LAG_DAYS = 2`, the constant of `bandit_hedge`); the
questions of `D` are then answered from that fit. No outcome of `D` or later is ever read; a unit test plants a future outcome and checks
that nothing changes. No parameter (`K`, `MIN_CELL`, `LAG_DAYS`, the pools, the excluded combiners) is changed after seeing a result.

## Data

The live record on the `ledger` branch, read through a read-only checkout, from the first batch to the run date. **Primary table:**
official days only (`arena.ops.official`); **descriptive second table:** rehearsal days. Questions are scored where the selector and the
comparison arm both have a forecast. Every result file records the number of days and questions.

## Hypotheses (paired day-block 95% bootstrap intervals, `arena.scoring.stats`, difference of Brier scores, negative = selector better)

- **H-SEL1** `select` (P1) has a lower Brier than always-`ml`; the interval lies entirely below zero.
- **H-SEL2** `blend` (P1) has a lower Brier than the equal-weight mean of the answering forecasters; the interval lies entirely below zero.
- **H-SEL3** in P2, the selector is not worse than always-`ml` by more than 0.005 (non-inferiority: the upper end of the interval is below
  0.005), so that custom thresholds may use it.
- **H-SEL4** the expected calibration error (10 equal-width bins) of the P1 `select` forecasts is not worse than `ml`'s by more than 0.02.

Decision rule, written now: the page uses `select` (P1, for locked questions) only if H-SEL1 and H-SEL4 are met, `blend` only if H-SEL2 is met,
and the P2 choice only if H-SEL3 is met; for every hypothesis that is not met the page uses `ml` and says so, with the numbers. The result
is published whatever it shows; with a short record the selector may fall back to `ml` almost everywhere, which is a valid result.

## Estimate replay (`estimates-r1`, free)

Question: are the on-demand estimates calibrated? For every resolved question of a threshold-capable template whose stored morning context
and published `meta["dist"]` exist (new forecasts only; the replay recomputes the distribution from the stored context with the model code
where `meta["dist"]` is absent), draw five thresholds at the model's own quantiles 0.1, 0.3, 0.5, 0.7 and 0.9 of the statistic (so the set is
not chosen with hindsight), compute the estimate with the formula in `arena.lab.estimates`, and score it against the outcome recomputed from the
resolution's `observed_value`. Report Brier, the Brier of the base rate on the same cases, ECE and a reliability table per topic.

- **H-EST1** ECE of the estimates is at most 0.05 per topic with at least 100 cases (reported for every topic regardless).
- The estimates are offered on the page only for topics where H-EST1 is met or where fewer than 100 cases exist (then the page says
  "not yet measured"); never for attention thresholds (a classifier, no distribution).

Results: `evals/results/lab-selector-r1.json`, `evals/results/lab-estimates-r1.json`, cards `docs/lab/selector-r1.md`, `docs/lab/estimates-r1.md`.
Cost: none (no model call, no network).

## Limits stated in advance

Few days per cell; the selector can only choose among forecasters that answered that question (the LLM variants answer a seeded sample);
the estimate replay uses the model's own distribution to draw thresholds, so it measures calibration, not skill beyond the model; the
currency and crypto distributions are centred at zero drift.
