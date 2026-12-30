# Code tour: five files worth five minutes

If you read only five files, read these. Each one carries one of the guarantees the
project is built on. Line counts are approximate; everything is typed and tested.

## 1. The append-only ledger: `src/arena/ledger/store.py` and `verify.py`

`Ledger.append` is the only way a record enters the public record. It refuses files of a
sealed day, refuses records of the wrong kind or with a duplicate id, writes canonical
JSON, and replaces the file atomically (temporary file, validate, rename), so a crash
never leaves half a line. `verify.verify` recomputes every batch seal and the daily hash
chain and checks that every forecast was created before its question's lock. Run it on
the public branch with `arena ledger verify --git`.

**Why it matters:** forecasts are only worth something if nobody, including the author,
can change them after the answer is known.

## 2. No look-ahead: `src/arena/domains/base.py` (`AsOfStore.series`)

Every observation carries the time it became public. `series(key, asof)` returns only
what was available at `asof`, and for a value that was later revised, the version that
was public then. Forecasters never touch a data source directly; they get a context built
from this gateway. The same code path replays the past in backtests, which is why the
backtest numbers mean something.

## 3. A classical forecaster: `src/arena/forecasters/ml_power.py`

Features from the past 28 days of prices, gradient-boosted quantile regression for each
daily statistic, the quantiles interpolated into a distribution (`cdf_at`), the
probability that the statistic exceeds the question's threshold read off it, then
calibrated. One model answers every threshold consistently. Challengers (LightGBM tuned
with Optuna, a PyTorch network, statistical and pretrained time-series models) plug into
the same interface and are promoted only by the written rule in `ops/weekly.py`.

## 4. The agent: `src/arena/agent/forecaster.py` and `tools.py`

`AgentForecaster._loop` is a plain tool-calling loop over our own `LLMClient`: call the
model, run requested tools within the limits, repeat, then parse a strict JSON answer
with one repair. The harness, not the prompt, enforces the limits (number of calls, time,
the daily token budget through `llm/budget.py`). Tool output is treated as data. Every
failure becomes a recorded skip with a reason, never a default probability. The LangGraph
version of the same agent is in `agent/graph.py`.

## 4b. Agents talking to agents: `src/arena/a2a/` and `src/arena/agent/committee.py`

`a2a/` wraps the official A2A SDK: Agent Cards, an executor that moves a task through
submitted, working and completed or failed, a client that never raises, and an in-process
transport (the SDK's ASGI routes behind `httpx.ASGITransport`, so no socket). `committee.py`
is the experimental forecaster built on it: a chair calls `quant-analyst`, `historian` and
`news-scout` in parallel, writes a draft, asks the `skeptic`, and writes the final answer;
the quorum rule skips instead of guessing. `a2a/oracle.py` is the benchmark itself as a
read-only A2A agent, mounted by the REST API at `/a2a`, next to the MCP server.

## 5. Scoring and statistics: `src/arena/scoring/core.py` and `stats.py`

Brier and log scores on clipped probabilities, skill against the base rate, paired
comparisons only on questions both forecasters answered, day-block bootstrap intervals
(questions on the same day are correlated), Diebold-Mariano tests in the backtests, and a
power calculation of how many days a difference needs. A board says "too early to tell"
until the data can decide.

## 6. How an inference engine spends tokens: `src/arena/lab/engine_sim.py`

A small simulator of what vLLM and SGLang do: a paged KV-cache block allocator, a per-step token
budget with chunked prefill, and two prefix-cache designs (a hash chain per block and a radix
tree). It replays the project's own prompts and is labelled "simulation, not a measurement".
`src/arena/llm/serving_backends.py` is the other half: one interface over vLLM, SGLang,
llama.cpp, TensorRT-LLM and LiteRT-LM, with hardware checks that record "not runnable" instead of
a number. The engine comparison is pre-registered (`lab/prereg/serving-r2.md`); its runs are
pending.

## 7. Cloud without stored keys: `infra/aws/` and `src/arena/ops/shadow_run.py`

Terraform for a keyless GitHub OIDC bootstrap (three scoped roles, a budget action that denies
spend), an S3 + CloudFront mirror, an opt-in Lambda Ask API on Amazon Bedrock and a shadow runner
that replays `ml` from a baked ledger copy to prove parity. `aws-plan.yml` plans on every pull
request; applying is a manual, owner-approved step. `scripts/gate_due.py` is the install-free gate
that lets scheduled workflows skip in seconds when there is no work.

### 7b. Our own models and data on AWS (public data only)

- `src/arena/lab/aws_retrain.py` + `infra/aws/retrain.tf`: a monthly retrain on Fargate Spot that writes a
  registry entry and promotes nothing.
- `apps/llm_lambda/handler.py` + `Dockerfile.llm_lambda`: the pinned open model in an arm64 Lambda
  container; `src/arena/lab/lambda_bench.py` turns billed GB-seconds into a cost (`lab/prereg/serverless-llm-r1.md`).
- `src/arena/analytics/lake.py` + `analytics/athena/*.sql`: Parquet on S3; a test proves Athena SQL equals DuckDB.
- `infra/aws/state_machine.asl.json` + `infra/aws/pipeline.tf`: the shadow day with retries and a catch.
- `src/arena/site/aws_page.py`: the page `aws.html` is generated from the Terraform and result files.
  Explainer: `docs/explainers/20-aws-platform.md`.

### 7c. Evaluating the agent (offline, labelled as evaluation)

- `src/arena/lab/improve_loop.py`: traces, computed feedback, a reviewer whose proposal code checks, and the paired accept gate.
- `src/arena/lab/pareto.py`, `macro_evals.py`, `tool_evals.py`, `claims.py`: frontier, behaviour clusters, tool audit, claim checks, each with a pre-registration or a note saying why none is needed.
- `src/arena/lab/sql_analyst.py`: a SELECT-only guard on DuckDB's parse tree and an execution-accuracy eval.
- `src/arena/llm/spend.py`: reserve the worst case, settle, refuse at the dollar cap.
  Explainer: `docs/explainers/22-evaluation-engineering.md`.

## 8. What a forecast is worth in euros: `src/arena/decision/` and `value.html`

- `src/arena/decision/schedule_reference.py`: the schedulers (cheapest hours, cheapest block, battery LP); `schedule.py` re-exports them (the owner replaces `cheapest_hours`, `docs/owner/defend.md`).
- `src/arena/backtest/power_profile.py`: the hourly 13-quantile model and its as-of features.
- `src/arena/backtest/decision_value.py`: the study; `lab/prereg/decision-value-r1.md` was written first; `evals/results/lab-decision-value-r1.json` is the result.
- `site_ts/charging.ts` and `tests/unit/test_charging_parity.py`: the browser demo and its parity with Python.

## 9. A transformer from scratch and a capped search: `src/arena/lab/tsfm/`

- `src/arena/lab/tsfm/model.py`: the day-patch transformer (about 150 lines); `train.py` has the three stages; `muon.py` the optimiser.
- `src/arena/lab/autoresearch.py` and `tsfm/search.py`: the seeded, capped search; results in `evals/autoresearch/results.tsv`.
- `src/arena/lab/ope.py`: off-policy evaluation (IPS, SNIPS, DM, DR) and a contextual bandit, checked against the ledger's full-information truth.
- `site_ts/tsfm.ts` and `tests/unit/test_tsfm_parity.py`: the same forward pass in the browser, checked against PyTorch.
  Explainers: `docs/explainers/25-own-transformer-and-autoresearch.md`, `26-off-policy-evaluation.md`.

## 10. Smaller pieces: health, mirror, tiny GPT, residual model, SQL in the browser

- `src/arena/ops/model_health.py`: PSI and weekly Brier per forecaster (warn only).
- `src/arena/site/industry.py` and `site_content/industry_mirror.json`: the sourced mirror table.
- `src/arena/lab/nanoforecaster/` and `src/arena/lab/residual_tx.py`: two from-scratch models; both results are negative and published.
- `site_ts/explore.ts` and `tests/unit/test_sql_explorer.py`: the SELECT-only guard and the vendored engine's hashes.
  Explainer: `docs/explainers/27-left-overs.md`.

## Then, if you have more time

- `src/arena/ops/jobs.py`: the scheduled jobs (evening, morning, players, resolve), each
  idempotent and lock-aware; `ops/schedule.py` is the gate that lets late-starting
  scheduled runs do the work exactly once.
- `tests/e2e/test_e2e.py`: five simulated days through the real job code, run on every
  push, then run again to prove that nothing changes.
- `docs/SPEC.md` and `docs/project/DECISIONS.md`: what was built, and why.

## The folders

| Folder | What it is | Open first |
|---|---|---|
| [`src/arena/ledger/`](../src/arena/ledger/) | append-only store, day seals, verification | [`store.py`](../src/arena/ledger/store.py) |
| [`src/arena/domains/`](../src/arena/domains/) | question templates and the as-of data path | [`base.py`](../src/arena/domains/base.py) |
| [`src/arena/forecasters/`](../src/arena/forecasters/) | baselines, ML, LLM forecasters, registry | [`registry.py`](../src/arena/forecasters/registry.py) |
| [`src/arena/agent/`](../src/arena/agent/), [`src/arena/llm/`](../src/arena/llm/) | tool-using agents, LLM adapters, cost caps | [`budget.py`](../src/arena/llm/budget.py) |
| [`src/arena/scoring/`](../src/arena/scoring/) | Brier and log scores, boards, intervals | [`stats.py`](../src/arena/scoring/stats.py) |
| [`src/arena/ops/`](../src/arena/ops/) | the scheduled jobs (evening, morning, resolve, weekly) | [`jobs.py`](../src/arena/ops/jobs.py) |
| [`src/arena/site/`](../src/arena/site/) | the static site built from the ledger | [`build.py`](../src/arena/site/build.py) |
| [`src/arena/hub/`](../src/arena/hub/) | the Hugging Face dataset, its cards and the audit adapter | [`dataset.py`](../src/arena/hub/dataset.py) |
| [`src/arena/lab/`](../src/arena/lab/) | pre-registered offline experiments | [`results.py`](../src/arena/lab/results.py) |
| [`apps/`](../apps/) | deployables: the Hugging Face Space, the Ask API Lambda and others | [`hf_space/app.py`](../apps/hf_space/app.py) |
| [`.github/workflows/`](../.github/workflows/) | CI, scheduled jobs, promotion to `stable` | [`promote.yml`](../.github/workflows/promote.yml) |

## In numbers

<!-- glance:start -->
**At a glance:** 2250+ passing tests, 88% coverage · 36 workflows · 51 lab evaluations · 29 explainers · 12 decision records · official record since 2026-11-23
<!-- glance:end -->

<!-- engineering:start -->
**Engineering in numbers:** 56,458 lines of Python in 343 modules · 1,788 test functions (2250+ passing), 88% coverage · strict mypy on the whole package · ruff rule families B, BLE, C4, C90, DTZ, E, F, I, PERF, PIE, PLR, PT, PTH, RET, RUF, S, SIM, T20, UP, W · 64 functions over 60 lines, the longest 217 · 55 named size-limit exceptions, a list that can only shrink · measured by [`scripts/quality_report.py`](../scripts/quality_report.py)
<!-- engineering:end -->
