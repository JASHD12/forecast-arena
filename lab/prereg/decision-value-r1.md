# Pre-registration: the value of a day-ahead price forecast in euros (decision-value-r1)

Experiment id: `decision-value-r1`. Registered 2026-12-06, **before the first backtest run on the real data**. A **backtest**
(I4): it never enters the live scores, it writes nothing to the ledger and changes no live forecaster (I8). New code: the hourly
profile model `power_profile` (flag-off, evaluation only) and the decision layer `src/arena/decision/`.

## Question

If a flexible load has to commit its schedule **before the day-ahead auction result is known** (the situation of our forecasts, which
lock at 09:30 UTC on the day before delivery, SPEC 7.1), how many euros does a probabilistic forecast of tomorrow's hourly German
day-ahead prices save, compared with (a) no price information and (b) planning on yesterday's prices, and how close does it get to
perfect foresight? Who can use this: aggregators and traders that commit before the auction. A consumer on a dynamic tariff sees
tomorrow's prices after the auction and needs no forecast for next-day planning; the page says so and claims no consumer savings.

## Data and splits (by delivery day, fixed now)

- Source: SMARD filter 4169 (DE/LU day-ahead price), `hour` resolution, CC BY 4.0, read from the on-disk cache `data_cache/smard`;
  the sha256 of the day matrix actually used is written into the result file. Since 2025-10-01 the hourly value is the mean of
  four 15-minute prices (`docs/SOURCES.md`, 2026-11-12 and 2026-12-06).
- Berlin days with 23 or 25 hours (two a year) and days with a missing hour are **left out** and counted in the result.
- **Train:** targets up to 2025-05-31 (expanding window, retrained every 91 days). **Validation:** 2025-06-01 to 2025-10-31, used only to
  choose the risk weight `kappa`. **Test:** 2025-11-01 to 2026-10-31, scored once.
- Every feature of target day D uses prices of day D-1 and earlier only (the prices of D appear after the lock) plus the calendar.

## Policies (fixed)

`arrival` (status quo, no price information), `persistence` (plan on yesterday's prices), `model_median` (plan on the median profile),
`model_risk` (plan on the mean profile; buy at mean + kappa x sigma, sell at mean - kappa x sigma, sigma = (q90 - q10) / 2.5631),
`oracle` (plan on the actual prices; an upper bound, not achievable). Baselines for the profile model itself (I7): yesterday, the same
weekday last week, the mean profile of the last 28 days.

## Scenarios (illustrative parameters, shown on the page and adjustable in the demo; not claimed to be typical)

1. **EV:** 11 kW, 20 kWh, charging window 00:00 to 07:00 of the delivery day.
2. **Home battery:** 10 kWh, 5 kW, 90 % round trip, one linear-programme plan per day, starts and ends empty. The status quo does not trade.
3. **Heat pump:** one 3-hour block at 2 kW anywhere in 08:00 to 17:00; the status quo starts at 08:00.

Cost = spot energy price x energy, EUR. **VAT, grid fees, levies and taxes are not included.** They are not price-dependent in the
same way and are not verified here, so the study claims only the spot-energy part of a bill.

## Metrics

- Profile model: mean pinball loss over the 13 levels and 24 hours (an approximation of half the CRPS), coverage of the 10 to 90
  interval, against the three baselines.
- Decision value, per scenario and policy: mean cost per day (EUR), saving against `arrival`, saving against `persistence`, annualised
  (x 365), and **capture ratio** = saving of the policy / saving of `oracle` (ratio of day-block means). 95 % day-block bootstrap
  intervals (`arena.scoring.stats.day_block_bootstrap`) for the mean daily saving and for the paired daily difference to `persistence`.
- Seasonality: the same difference by calendar month (descriptive).

## Hypotheses and decision rule

- **H-DV1:** `model_risk` is cheaper than `persistence` in euros on the test period for the EV and the battery scenario (the 95 %
  interval of the daily saving difference excludes 0). The heat pump is reported but not part of H-DV1.
- **H-DV2 (descriptive):** the capture ratio of `model_risk`, no threshold.
- `kappa` is chosen from {0, 0.25, 0.5, 1.0} per scenario by the lowest mean daily cost on the validation period, and frozen before the test.
- The result is published whatever it shows. If H-DV1 fails, the headline says "the forecast did not beat yesterday's prices in
  euros in this scenario" and nothing else is claimed. No tuning on the test period (I8). Code, data hash and `kappa` are recorded in the result.

## Not claimed

Anything about consumers' bills, tariffs, VAT, fees, 15-minute products, intraday or balancing markets, or a model that is better than
the market. A backtest with perfect knowledge of the rules is optimistic about operations (no forecast outages, no device limits
beyond those stated).
