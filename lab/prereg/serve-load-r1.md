# Pre-registration: the prediction service under load (serve-load-r1)

Experiment id: `serve-load-r1`. Registered 2026-12-15, before the first run. Task T549. Evaluation only: nothing here
touches the live record or a live forecaster.

## Question

How fast is the ONNX prediction service (`POST /predict/power`, `src/arena/api/app.py`) under concurrent load, and how
much does micro-batching (`POST /predict/power/batch`, each ONNX quantile model runs once over all rows of a request)
buy?

## Set-up (fixed before the run)

- **Model:** the global LightGBM power model trained on the recorded fixture domain (`tests/unit/power_fixtures.py`,
  cut-off 2026-10-20, one fold) and exported to ONNX with `arena.forecasters.onnx_power.export_model`. The fixture model
  has the live model's shape (13 quantile levels per statistic); its probabilities are not of interest here.
- **Requests:** the fixture questions of batch day 2026-10-21, repeated in a fixed order.
- **Server:** `uvicorn`, one worker, ONNX Runtime with one intra-op thread (as in the container), started fresh.
- **Client:** `scripts/serve_load.py`, a separate process on the same machine, one keep-alive HTTP connection per client
  thread (standard library only, no new dependency).
- **Cells:** mode single (one question per call) and batch (32 questions per call) at 1, 4 and 16 concurrent clients;
  each cell runs a 2-second warm-up, then 10 seconds measured.
- **Measured:** per-call latency p50, p95, p99 (milliseconds), calls per second, predictions per second, errors (any non-200
  response or exception); cold start (process start to the first successful prediction, which includes loading the
  model); resident memory of the server after the run; the hardware (CPU model, cores) and where it ran (GitHub run id,
  or "container").

## Hypotheses

- **H-S1:** single mode, one client: p95 latency below 50 ms.
- **H-S2:** at 4 clients, batch mode serves at least 5 times as many predictions per second as single mode.
- **H-S3:** zero errors in every cell.

Cold start and memory are reported, not tested.

## Limits

Client and server share the machine's cores, so throughput at 16 clients is a lower bound for a real deployment. One
run, one machine; a GitHub runner and a development container can differ, so the result file records which it was and
results from different machines are not compared with each other. The fixture model is small; a model trained on more
data has the same shape and cost per call.
