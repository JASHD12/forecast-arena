# Pre-registration: estimates two to seven days ahead for crypto and currencies (horizon-r1)

Experiment id: `horizon-r1`. Registered 2026-12-04, **before any run of `arena lab horizon`**.
Evaluation only (SPEC 17): nothing here changes a live forecaster, a question template or a score
(I1, I4, I8). It costs no money (no API call, no account; S1, S2, S8). Requested by the owner
(T435); the first version covers crypto and currencies only.

## Why

The site answers an estimate for a typed threshold only for the day of the morning's questions
(`estimate-r1`, `lab/prereg/selector-r1.md`). Visitors ask for later days. The question set stays
the same (SPEC 2.9): a lead beyond the next day is an **estimate computed in the browser**, never a
forecast of record, never in the ledger or a board (I1, I4). It is offered only where the
pre-registered check below is **met**; "not yet measured" keeps it closed.

## Model (frozen before the run)

- Crypto and currencies publish a return distribution (`meta["dist"]`): log return of the price or
  rate, Student-t with `dof` and `scale`, centred at 0, horizon `h0` steps (one calendar day for
  crypto, one fixing for currencies).
- The estimate for a lead of `k` steps (`k` = 2 to 7, the same unit) uses the same distribution with
  `scale_k = scale * sqrt(k / h0)`: independent increments with the same volatility. No parameter is
  fitted or tuned on the replay (the volatility rule `ewma_variance`, `dof` and `lambda` are the
  live ones, I8).
- Steps: crypto = calendar days (the price stamped 00:00 UTC); currencies = ECB fixings on the
  `k`-th weekday after the origin (a target without a published fixing is skipped and counted).

## Replay (backtest, labelled so everywhere, I4)

- **Data:** the pinned fixtures the project already uses for replays: CoinGecko daily prices of the
  five coins (365 days, `tests/fixtures/coingecko`) and the ECB USD and JPY fixings since 2019
  (`tests/fixtures/ecb`). The live ledger has too few resolved days for leads of 2 to 7.
- **Origins:** every day with at least 60 earlier observations (crypto) or enough fixings for the
  EWMA (currencies); the volatility at an origin uses only data up to and including that day, so
  nothing leaks (I3).
- **Cases:** for each origin and lead, five thresholds at the model's own quantiles
  0.1, 0.3, 0.5, 0.7 and 0.9 of the lead-`k` distribution (not chosen with hindsight, as in
  `lab/estimates_eval.py`); the estimate is `P(return > x)`; the outcome is whether the realised
  `k`-step log return exceeded `x`.
- **Measures:** Brier score, the constant-0.5 Brier score, expected calibration error (ECE, 10
  bins as in `scoring.stats`), cases, origin days.

## Hypotheses (one run, per topic and lead, no multiplicity correction)

- **H-HOR1 (offer rule):** a lead `k` of a topic is **met** when it has at least 100 cases **and**
  at least 60 origin days **and** ECE <= 0.05. **Not met** when it has enough cases and ECE > 0.05.
  **Not yet measured** otherwise. The site answers a lead only when it is met.
- **H-HOR2 (guard, descriptive):** the Brier score of the estimate is below the constant-0.5 Brier
  score for every met lead.

## Decision rule and limits

A met lead is offered with the label "Estimate, not a locked forecast", the lead and the model
named; every other lead is declined with the reason. Weather and power are **not measured** (no
archive of multi-day forecasts; the power model has no lead beyond one day); attention has no
estimate model. Limits: overlapping returns at long leads are correlated, so the case count
overstates independent evidence (hence the origin-day condition); one backtest period (crypto, one
year); volatility regimes can change; a Student-t with fixed `dof` is a simplification. All numbers
come from the result file `evals/results/lab-horizon-r1.json` by code (I5).
