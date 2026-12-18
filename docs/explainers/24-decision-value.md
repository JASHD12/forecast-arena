# 24. What a forecast is worth in euros (decision-value-r1)

## What it is
A backtest that prices an hourly forecast of German day-ahead electricity prices by what a flexible load would have saved. The forecasts lock at
09:30 UTC, before the next day's auction result is known, so the situation is that of a company that must commit before the auction.
Code: `src/arena/backtest/power_profile.py` (hourly model), `src/arena/decision/` (schedulers), `src/arena/backtest/decision_value.py` (study),
`arena lab decision-value`. Result: `evals/results/lab-decision-value-r1.json`, card `docs/lab/decision-value-r1.md`, page `value.html`.

## How it works
1. **Profile model.** One LightGBM quantile model per level (13) with the hour as a feature; features are day B's prices, the same hour a week earlier,
   rolling hour means and the calendar. Retrained every 91 days on targets known before the block starts. Quantiles are sorted so they never cross.
2. **Policies.** `arrival` (no price information), `persistence` (yesterday's prices), `model_median`, `model_risk` (mean plus kappa times a spread,
   kappa chosen on a validation period and frozen), `oracle` (perfect foresight).
3. **Devices.** EV (cheapest hours in a window), heat pump (cheapest 3-hour block), battery (one-day linear programme with losses).
4. **Scoring.** Each plan is priced at the actual prices; savings are means per day times 365, with 95% day-block bootstrap intervals; the capture
   ratio is the share of what perfect foresight saves.

## Why this way, and what was rejected
- Euros instead of Brier alone: the score tells whether probabilities are good, the plan cost tells whether the decision improved.
- Yesterday's prices are the hard baseline: day-ahead prices are strongly autocorrelated, so beating "no information" alone would flatter the model.
- Spot energy only. VAT, grid fees and taxes are not price-dependent in the same way and were not verified; claiming them would be inventing numbers.
- No consumer claim: a household on a dynamic tariff sees tomorrow's prices after the auction.
- Rejected: 15-minute modelling (the hourly SMARD series is the mean of four quarter-hours; more work, same story), an LLM arm (cost, no gain expected on numeric series).

## Industry mirror (only what has a verified source, `docs/SOURCES.md` 2026-12-06)
| Practice | Source | Here |
|---|---|---|
| The European day-ahead auction closes at 12:00 CET/CEST with 15-minute products since 2025-10-01 | EPEX SPOT and Nord Pool pages (SOURCES) | the forecast locks at 09:30 UTC, the hourly series is the mean of four 15-minute prices |
| Dynamic electricity tariffs exist in Germany and need a smart meter system | Bundesnetzagentur page (SOURCES) | the page states that tariff users see prices after the auction |
Company-level claims (aggregators, traders, tariff providers) are listed as candidates in the handover and have no row until their own pages are read and dated.

## Ten questions
1. *Why euros?* The decision is what the business cares about. 2. *Why is `persistence` the baseline?* It is the strongest cheap rival. 3. *What does the
interval mean?* A day-block bootstrap of the mean daily saving; a difference whose interval includes zero is not a finding (heat pump). 4. *Why kappa on a
validation period?* To avoid tuning on the test year (I8). 5. *Why a linear programme for the battery?* Small, exact, deterministic. 6. *How is leakage
avoided?* Features use day B and earlier; a test changes the target day and asserts nothing moves. 7. *Why leave out 23/25-hour days?* Two a year, and the
repeated hour needs care; counted in the result. 8. *What is the oracle for?* An upper bound that makes the capture ratio meaningful. 9. *Would this
make money?* Not claimed: spot energy only, no fees, illustrative devices. 10. *What changes with 15-minute products?* Plans could use 96 steps; the
hourly mean hides intra-hour spreads, so savings would likely rise; not tested.
