# ML system design: six walk-throughs from this project and from my work

For experienced ML / AI engineer loops (T553). Each walk-through starts from something I built or
worked on, then generalises to the question an interviewer asks. Figures are not repeated here: quote
them from `docs/interview/numbers.md`, which is generated from the result files. Practise each out
loud in 8 to 10 minutes with a whiteboard: requirements, design, failure modes, trade-offs, what you
would measure.

## 1. Feature freshness and leakage ("design the features for a next-day forecast")

- **Start from:** the as-of gateway (SPEC 7.0, `src/arena/sources/`): every value carries the time it
  became available; a forecaster asks "as of 05:30 on the batch day".
- **Points to make:** "available at" is not "valid for" (a weather forecast for tomorrow is
  available today; a price can be revised a week later). Backtests replay the as-of view, so the
  backtest sees exactly what production saw. Leakage is a data bug, not a model bug: prevent it in
  the data layer, test it there.
- **Likely follow-ups:** how would you do this at scale (a feature store with point-in-time joins);
  how do you detect leakage after the fact (a score too good to be true; shuffle-time tests).
- **Paytm link:** Kafka ingestion with validation is the same problem upstream: what arrived when,
  and what you may use.

## 2. Training-serving skew ("the model is good offline and worse in production")

- **Start from:** one feature function used by training, backtest and live forecasting
  (`src/arena/forecasters/ml_power.py`), the ONNX export with a parity test against the original
  model (`src/arena/forecasters/onnx_power.py`, `tests/unit/test_onnx_power.py`), and the batch
  endpoint whose answers equal single calls (`serve-load-r1`).
- **Points to make:** share code, not documentation; assert parity numerically in CI; version every
  model and put the version next to every prediction (the ledger does).

## 3. Model promotion ("how do you ship a new model safely")

- **Start from:** champion/challenger with a written rule (`src/arena/forecasters/registry.py`,
  `src/arena/ops/weekly.py`): the challenger must not be worse on the recent window by a paired
  test; promotion is a recorded event; no tuning on the live record (rule I8).
- **Points to make:** decide the rule before seeing the result (pre-registration); compare on the
  same questions (paired); resample days, not rows; keep a rollback path (`stable` branch).

## 4. Monitoring and drift ("how do you know the model is still good")

- **Start from:** the model-health panel (PSI of forecast probabilities, Brier change, calibration
  gap; `src/arena/ops/model_health.py`), health checks after every job that open an `incident`
  issue, and skips that are counted, never filled.
- **Points to make:** monitor inputs, outputs and outcomes separately; outcomes arrive late, so
  output drift is the early signal; alert on silence (a job that did not run) as well as on errors.

## 5. LLM evaluation ("how would you evaluate an LLM feature before launch")

- **Start from:** the frozen golden set that caught a silent output cap; the paired comparison of
  agents against the classical model; the published negative results (committee, fine-tune).
- **Points to make:** fix the test set before you look; measure stop reasons and format validity,
  not only accuracy; compare against a cheap baseline; report cost per answer next to quality.

## 6. Cost and latency caps ("the LLM bill doubled overnight")

- **Start from:** the hard daily token cap and the budget guard that records `budget_exhausted`
  skips (`src/arena/llm/budget.py`); the USD spend controller for lab runs
  (`src/arena/llm/spend.py`); the deadline (forecasts before the 09:30 UTC lock).
- **Points to make:** budget before the call, not after; make overruns visible; separate
  latency-bound work (the morning run) from batch work (evaluations, which can use a batch API);
  the design document says what breaks first at 100 times the volume (`docs/DESIGN.md`).

## Serving numbers you may be asked about

The load test (`docs/lab/serve-load-r1.md`): latency percentiles at 1, 4 and 16 clients, one
question per call against 32 per call, cold start and memory. Know why throughput fell when clients
were added, and what you would try next (more worker processes; measure, do not assume).
