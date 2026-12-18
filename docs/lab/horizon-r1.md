# Estimates two to seven steps ahead (crypto and currencies, backtest)

**EVALUATION: an experiment of the lab, not the live record (SPEC 17).**

Result file: `evals/results/lab-horizon-r1.json`, created 2026-12-04T16:23:14Z.

Why companies use it: Scaling a one-step volatility forecast to longer horizons is the standard way to turn a risk model into multi-day probabilities; checking its calibration is the standard test.

| Variant | Questions | Brier | ECE |
|---|---|---|---|
| crypto lead 2 | 7600 | 0.1718 | 0.0233 |
| crypto lead 3 | 7575 | 0.1699 | 0.0294 |
| crypto lead 4 | 7550 | 0.1668 | 0.0338 |
| crypto lead 5 | 7525 | 0.1678 | 0.0411 |
| crypto lead 6 | 7500 | 0.1704 | 0.0452 |
| crypto lead 7 | 7475 | 0.1703 | 0.0486 |
| markets lead 2 | 19160 | 0.178 | 0.0161 |
| markets lead 3 | 19150 | 0.1781 | 0.0166 |
| markets lead 4 | 19180 | 0.1802 | 0.0204 |
| markets lead 5 | 19180 | 0.1797 | 0.0218 |
| markets lead 6 | 19120 | 0.1801 | 0.0222 |
| markets lead 7 | 19120 | 0.179 | 0.0214 |


- crypto, lead 2: H-HOR1 met (ECE 0.0233, 7600 cases).
- crypto, lead 3: H-HOR1 met (ECE 0.0294, 7575 cases).
- crypto, lead 4: H-HOR1 met (ECE 0.0338, 7550 cases).
- crypto, lead 5: H-HOR1 met (ECE 0.0411, 7525 cases).
- crypto, lead 6: H-HOR1 met (ECE 0.0452, 7500 cases).
- crypto, lead 7: H-HOR1 met (ECE 0.0486, 7475 cases).
- markets, lead 2: H-HOR1 met (ECE 0.0161, 19160 cases).
- markets, lead 3: H-HOR1 met (ECE 0.0166, 19150 cases).
- markets, lead 4: H-HOR1 met (ECE 0.0204, 19180 cases).
- markets, lead 5: H-HOR1 met (ECE 0.0218, 19180 cases).
- markets, lead 6: H-HOR1 met (ECE 0.0222, 19120 cases).
- markets, lead 7: H-HOR1 met (ECE 0.0214, 19120 cases).
- BACKTEST on pinned price histories, never the live record (I4). Decision rule (prereg): the site answers a lead only where H-HOR1 is met here and the topic's next-day estimate check (H-EST1, live record) is not 'not met'. Met here: crypto 2, crypto 3, crypto 4, crypto 5, crypto 6, crypto 7, markets 2, markets 3, markets 4, markets 5, markets 6, markets 7.

## What this does and does not show

- A backtest of one year of crypto prices and the ECB USD and JPY fixings since 2019.
- Returns at long leads overlap, so cases are correlated (hence the origin-day rule).
- Weather and power are not measured: no multi-day forecast archive, no lead-two model.
- A Student-t with fixed degrees of freedom and zero drift is a simplification.

Paid-call cost: US$0.00.
