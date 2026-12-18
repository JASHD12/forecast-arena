# 27 - Six smaller pieces: model health, industry mirror, tiny GPT, what-if, residual transformer, SQL explorer

What each does, why it was built this way, what was rejected, and the questions an interviewer is likely to ask. Numbers come from result files; none are typed here.

## 1. Model health (`src/arena/ops/model_health.py`, Status page)
Per forecaster: the Population Stability Index (PSI) of the probabilities in the last 14 days against all earlier days, and the weekly Brier score and calibration gap. It only warns (PSI above 0.25, Brier worse by 0.05, at least 30 scored questions). It never changes a forecaster (I8). Rejected: Evidently for this panel (the weekly report already exists in `ops/drift.py`; this panel reads the ledger directly and is tested with injected drift).

## 2. Industry mirror (`site_content/industry_mirror.json`, recruiter page)
Six published works (DeepAR, Chronos, TimesFM, Uber DeepETA, doubly robust evaluation, LinUCB), each read from its own page on 2026-12-07 (`docs/SOURCES.md`), next to what this project did and one number from a result file. A row without a readable result file is dropped by code. No employer claims.

## 3. Tiny forecasting GPT (`src/arena/lab/nanoforecaster/`, T518)
A byte-level transformer trained from scratch (language-model pretraining, then a Yes/No logit-margin finetune, then Platt calibration on validation). The preregistration said the base rate would not be beaten, and it was not: the result file shows it worse than the base rate on both test sets. It stays an evaluation.

## 4. What-if sliders (`site_ts/tsfm.ts`, `value.html`, T526)
Shift, scale and the number of recent days of the price history are changed in the browser and the transformer is re-run. `perturb` in TypeScript equals `evaluate.what_if` in Python (Node parity test). Nothing is sent or stored.

## 5. Residual transformer over LightGBM (`src/arena/lab/residual_tx.py`, T527)
A 24-token transformer with a zero-initialised head learns a correction to LightGBM's 13 quantiles per hour. Trained on 128 validation days (25 held out), the test year scored once. No gain in pinball loss, a tie in the EV plan and a worse battery plan in euros; published as measured.

## 6. SQL explorer (`site_ts/explore.ts`, `data.html`, T528)
sql.js (SQLite WebAssembly, MIT) is vendored and loaded only after a click, with `data/record.sqlite` written by the site build. A JavaScript guard accepts one SELECT or WITH query. The page CSP allows only `'wasm-unsafe-eval'`; a Chromium script (`tools/a11y/sql.js`) proves that no request leaves the site and nothing is stored.

## Ten questions
1. **Why PSI and not a statistical test?** PSI is a single, widely used number for "has this distribution moved", easy to explain and to threshold; a test on 14 days would be underpowered. It is a warning, not a verdict.
2. **Why does the health panel never act?** I8: nothing is tuned on the live record. A warning shows a person where to look; changing a model would be a new version.
3. **How do you know the industry-mirror rows are not made up?** Each has a URL read on a stated date in `docs/SOURCES.md`, and the test fails if a row has none; the number comes from a result file by code (I5).
4. **Why a tiny GPT if it loses to the base rate?** It shows the whole pipeline end to end and measures it honestly; the preregistered hypothesis was that it would not win, and a negative result is a result.
5. **Why Platt calibration on the finetune?** The logit margin is not a probability; Platt fits two numbers on validation only, and the test sets are scored once.
6. **Why did the residual transformer not help?** LightGBM already captures most of the structure; 128 training days are few for a correction; the head starts at zero, so it can only add noise. The interval includes zero in pinball loss.
7. **What does the browser what-if prove?** That the model reacts sensibly to changed inputs and that the browser and Python agree (parity test); it does not prove the model is right.
8. **Why sql.js and not DuckDB-WASM?** Size: DuckDB-WASM is over 30 MB, the tables are small (DECISIONS 2026-12-07).
9. **How is the SQL box read-only?** Three layers: the JS guard (one SELECT or WITH, no write or PRAGMA), an in-memory copy of public tables, and a page that cannot reach anything but its own site (CSP). Writes would only change the visitor's own memory anyway.
10. **What privacy rule do the browser tools follow?** Visitor input never leaves the device: no storage, no third-party request, `connect-src 'self'`; this is checked by tests, not promised. (The reading is the project's, not legal advice.)
