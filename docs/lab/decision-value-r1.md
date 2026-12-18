# Value of a day-ahead price forecast in euros (backtest, not the live record)

**EVALUATION: an experiment of the lab, not the live record (SPEC 17).**

Result file: `evals/results/lab-decision-value-r1.json`, created 2026-12-06.

Why companies use it: energy aggregators and traders schedule flexible loads before the auction and judge a forecast by what the plan costs, not by its score (source: docs/SOURCES.md, 2026-12-06 rows)

| Variant | Questions | Cost per day (EUR) | Saving vs no price information (EUR/year) | 95% interval (EUR/year) | Saving vs yesterday's prices (EUR/year) | 95% interval vs yesterday (EUR/year) | Share of perfect foresight % | Hourly pinball loss (EUR/MWh) | 10 to 90 range covers % |
|---|---|---|---|---|---|---|---|---|---|
| profile / model | 348 | - | - | - | - | - | - | 8.184 | 79.5 |
| profile / persistence | 348 | - | - | - | - | - | - | 15.211 | - |
| profile / last_week | 348 | - | - | - | - | - | - | 18.964 | - |
| profile / climatology | 348 | - | - | - | - | - | - | 15.591 | - |
| ev / arrival | 348 | 2.2963 | 0.0 | [0.0, 0.0] | - | - | 0.0 | - | - |
| ev / persistence | 348 | 2.1752 | 44.2 | [36.2, 52.6] | - | - | 60.1 | - | - |
| ev / model_median | 348 | 2.1356 | 58.7 | [51.7, 65.9] | 14.5 | [9.9, 19.4] | 79.7 | - | - |
| ev / model_risk | 348 | 2.1306 | 60.5 | [53.6, 68.1] | 16.3 | [11.8, 21.1] | 82.2 | - | - |
| ev / oracle | 348 | 2.0947 | 73.6 | [66.7, 81.4] | 29.4 | [24.4, 34.7] | 100.0 | - | - |
| battery / arrival | 348 | 0.0 | 0.0 | [0.0, 0.0] | - | - | 0.0 | - | - |
| battery / persistence | 348 | -1.2288 | 448.5 | [414.1, 482.4] | - | - | 86.9 | - | - |
| battery / model_median | 348 | -1.3017 | 475.1 | [439.4, 509.4] | 26.6 | [17.8, 36.1] | 92.1 | - | - |
| battery / model_risk | 348 | -1.3169 | 480.7 | [444.3, 514.8] | 32.1 | [23.8, 42.1] | 93.2 | - | - |
| battery / oracle | 348 | -1.4133 | 515.8 | [479.7, 550.7] | 67.3 | [57.7, 78.3] | 100.0 | - | - |
| heatpump / arrival | 348 | 0.6475 | 0.0 | [0.0, 0.0] | - | - | 0.0 | - | - |
| heatpump / persistence | 348 | 0.3341 | 114.4 | [104.0, 125.3] | - | - | 95.6 | - | - |
| heatpump / model_median | 348 | 0.3315 | 115.3 | [105.1, 126.0] | 0.9 | [0.0, 2.0] | 96.4 | - | - |
| heatpump / model_risk | 348 | 0.3321 | 115.1 | [105.0, 125.8] | 0.7 | [-0.4, 1.9] | 96.2 | - | - |
| heatpump / oracle | 348 | 0.3198 | 119.6 | [109.3, 130.1] | 5.2 | [4.0, 6.6] | 100.0 | - | - |


- BACKTEST, not the live record (I4). Test period: 348 Berlin days; the risk weight kappa was chosen on 147 validation days and frozen: ev 0.0, battery 0.0, heatpump 0.5.
- Data: SMARD day-ahead price DE/LU, hourly, 2018-10-01 to 2026-11-15; 17 days with 23 or 25 hours were left out, and so is every day whose 8 previous days include a left-out day (the features need them), so the test has 348 days instead of a full year. Annual figures are the mean daily value times 365.
- Costs are the spot energy part only: no VAT, grid fees, levies or taxes.
- ev: model_risk saves EUR 60.5 a year against no price information [53.6, 68.1] and EUR 16.3 against yesterday's prices [11.8, 21.1]; 82.2% of what perfect foresight saves.
- battery: model_risk saves EUR 480.7 a year against no price information [444.3, 514.8] and EUR 32.1 against yesterday's prices [23.8, 42.1]; 93.2% of what perfect foresight saves.
- heatpump: model_risk saves EUR 115.1 a year against no price information [105.0, 125.8] and EUR 0.7 against yesterday's prices [-0.4, 1.9]; 96.2% of what perfect foresight saves.

## What this does and does not show

- Spot energy only; fixed and tax parts of a real bill do not depend on the forecast.
- Illustrative device parameters; savings scale with them and are not typical values.
- One market, one test year; dynamic-tariff users see tomorrow's prices after auction.
- Perfect foresight (oracle) is an upper bound that nobody can reach.

Paid-call cost: US$0.00.
