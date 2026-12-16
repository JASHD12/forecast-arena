The classical electricity model is not only a line in a table; it is also served as an API, so
it can be called like a production model. I wanted a real number for how fast it answers and
where it breaks, and I wrote the hypotheses down before measuring. One of them failed, and the
failure taught me more than the passes.

## The setup

The power model is exported to ONNX and served by a small FastAPI app (`src/arena/api/app.py`)
in one uvicorn worker, with ONNX Runtime on one thread. The load test
(`scripts/serve_load.py`) runs a client on the same {cores}-core machine for {measure_s} seconds
per cell, after a warm-up, in two modes: one question per call, and {batch} questions per call.
It records p50, p95 and p99 latency, throughput and errors, and writes everything, hardware
included, to `evals/results/serve-load-r1.json`. The result is labelled evaluation, so it can
never be mistaken for a live number.

## The hypotheses, written first

- **H-S1:** {rule_s1}.
- **H-S2:** {rule_s2}.
- **H-S3:** {rule_s3}.

## What happened

One question per call from one client: p95 {p95_single} ms and {pps_single} predictions per
second. H-S1 is met with a wide margin; the model itself needs about {model_ms} ms per
prediction, so almost all of the time is HTTP and Python, not the model. No cell had an error,
so H-S3 is met.

H-S2 failed. With four clients, batching gave {pps_batch4} predictions per second against
{pps_single4} for single calls, a factor of {factor}, short of the pre-registered factor. And adding clients made
throughput worse, not better: with {batch} questions per call, one client reached
{pps_batch1} predictions per second, four clients only {pps_batch4}.

## Why it failed

One Python process is the ceiling. Batching saves per-call overhead, which is why one client
with batches is fast. But four clients on one worker compete for the same interpreter, the
requests queue, and p95 latency grows to {p95_batch4} ms. The model was never the bottleneck;
the serving process was. The right fix is more worker processes or a server that batches
across requests, not a bigger batch, and I would measure that before claiming it.

Cold start, from process start to the first answer, was {cold} seconds, mostly loading
libraries. That matters if the API ran on a scale-to-zero platform, and it is why the
measurement keeps cold start apart from steady state.

## Why measure at all

The daily forecasts do not need an API: they run in a batch job. The measurement exists because
"serves a model" means little without a latency number, a load shape and the hardware it was
measured on. Writing the hypotheses first stops the usual move of choosing the flattering cell
afterwards. A failed hypothesis, reported as failed, is more useful to the next person than a
table of only good numbers.

## What I would do next

- Run the same test with several uvicorn workers and with ONNX Runtime threads matched to
  cores, as a new pre-registered round, not by editing this one.
- Add server-side micro-batching and measure it against the same cells.
- Run the client on another machine, so client and server stop sharing cores.

## Where to look

- `scripts/serve_load.py`: the load test.
- `evals/results/serve-load-r1.json`: every cell, the hypotheses and the hardware.
- `docs/DESIGN.md`: the measured limits of the whole system, including this table.
