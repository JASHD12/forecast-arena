# Forecast Arena: design document

*Status: describes the system as built on `main`. Measured numbers come from
`evals/results/ledger-timing-r1.json` (`scripts/ledger_timing.py`) and
`evals/results/serve-load-r1.json` (`scripts/serve_load.py`, pre-registered in
`lab/prereg/serve-load-r1.md`); a test checks that every number below appears in one of them or in
the cited record. Anything not measured is labelled an estimate.*

## 1. Goal

Answer one question with a record nobody can doubt: **when does an LLM agent beat a classical model
at forecasting tomorrow, and when does it not?** Every day, yes/no questions about tomorrow's public
data get probabilities from several forecasters **before** the answer exists; the answers are scored
when the data arrives; a static site shows the track record.

## 2. Non-goals

- Trading or any use of money (safety rail S1). Forecasts are research, not advice.
- Low-latency serving for outside users. The product is a daily batch with a hard deadline; the REST
  API exists to show serving, not to carry traffic.
- Running anything that costs money by default. Paid parts (LLM calls, AWS) sit behind caps and
  switches the owner controls.

## 3. Requirements that shaped the design

| Requirement | Consequence |
|---|---|
| A forecast written after its question locked must be impossible to hide | Append-only JSONL on a git branch, chained by SHA-256; `arena ledger verify --git` checks hashes and timestamps against the commit history |
| No forecaster may see the future | One as-of data gateway; every source read carries an "available at" time |
| Failures must be visible, never filled in | A failed forecaster writes a skip with a reason; there is no default probability |
| Every number on the site is reproducible | Scores are derived data, recomputed from the ledger on every build, never stored |
| Zero fixed cost | GitHub Actions for compute, GitHub Pages for the site, a git branch as the database |

## 4. Architecture

```mermaid
flowchart LR
  subgraph Sources
    S1[SMARD power prices]
    S2[DWD weather via Bright Sky]
    S3[Wikimedia pageviews]
    S4[ECB reference rates]
    S5[CoinGecko crypto prices]
    S6[GDELT news tone]
  end
  subgraph "GitHub Actions (code from the stable branch)"
    E[Evening job: next day's questions]
    M[Morning job: forecasts + seal]
    R[Resolve job: outcomes + seals + site]
    T[Weekly job: retrain + reports]
  end
  L[(ledger branch: append-only JSONL + hash chain)]
  P[GitHub Pages: static site]
  Sources --> E --> L
  Sources --> M --> L
  Sources --> R --> L
  L --> R --> P
  L --> T --> L
  L -. hf-publish .-> HF[Hugging Face: dataset + Space]
  L -. baked copy .-> SH[AWS shadow runner: replays ml]
  AP[Ask API: Lambda + Bedrock + kill switch] -. reads published record .- P
```

The lock is at 09:30 UTC: a forecast written later is never stored.

Code reaches the scheduled jobs only through `stable`, which `promote.yml` fast-forwards after CI
passes on `main`. Jobs are idempotent (running twice for a date changes nothing) and write a ledger
file only after validating a temporary copy. The full walkthrough is
`docs/interview/system-design.md`; the operating procedures are `docs/RUNBOOK.md`.

**Dependency rule.** The packages under `src/arena` sit in layers. A module imports from its own
layer and lower ones, never from a higher one. The table lives in `src/arena/layers.py` and
`tests/unit/test_architecture.py` reads every import with `ast` and fails on an upward one.

| Layer | Packages | Why here |
|---|---|---|
| 6 | `site`, `api`, `cli`, `mcp_server` (and `a2a.oracle`) | entry points and the website |
| 5 | `lab` | experiments; live code never imports it |
| 4 | `evals`, `backtest`, `analytics`, `ops` (and `lab.results`, a pure schema) | offline analysis, scheduled jobs |
| 3 | `llm`, `forecasters`, `agent`, `memory`, `vision`, `a2a`, `naming` | everything that makes a live forecast |
| 2 | `scoring`, `domains` | scores and the as-of question domains |
| 1 | `ledger`, `sources`, `calendar_de` | storage and raw data |
| 0 | `models`, `clock`, `config`, `cloud`, `nlp`, `decision`, `layers` | types and leaf helpers |

The rule is why a lab experiment cannot change a live forecast by import, and why the scoring
code does not need the website to run.

## 5. Alternatives considered and rejected

| Alternative | Why not |
|---|---|
| A database (Postgres, SQLite in a bucket) for the record | Mutable by whoever holds the credentials; the git branch gives public history, diffs and hashes for free, and anyone can clone it |
| Signing forecasts with a key instead of a hash chain in git | Proves who wrote a record, not when; git commit times plus the lock rule prove "before the answer" |
| Filling a failed forecast with 0.5 or the base rate | Silently flatters weak forecasters and hides outages; skips are counted instead |
| One leaderboard over all questions | LLM forecasters answer a daily sample; the headline is the common set every forecaster answered |
| Per-question bootstrap intervals | Questions of one day are correlated; intervals resample whole days |
| A server for the site | A static build from the ledger has no attack surface, no cost and the same numbers anyone can rebuild |

## 6. Measured limits

**Data path on the real ledger** (`ledger-timing-r1.json`; 2527 files, 64186684 bytes, 32 batch
days, 1265 questions, 7657 forecasts, 8389 skips; median of three runs, site build one run):

| Step | Seconds |
|---|---|
| Load the ledger and score every forecast | 0.88 |
| Verify the hash chain | 1.24 |
| Pre-registered read-out | 0.0 |
| Build the whole static site | 13.46 |

For comparison, the morning job of 2026-12-05 (run 47463276315, recorded in T482) took 2208 s, almost
all of it forecasting with model and LLM calls; ledger verify, site build and health checks together
were a few percent. **The data path is not the bottleneck; forecasting before the lock is.**

**Prediction API under load** (`serve-load-r1.json`, one uvicorn worker, ONNX Runtime with one
thread, client on the same 4-core machine):

| Cell | p95 latency | Predictions per second |
|---|---|---|
| One question per call, 1 client | 3.33 ms | 384 |
| One question per call, 4 clients | 21.97 ms | 249 |
| 32 questions per call, 1 client | 25.76 ms | 1610 |
| 32 questions per call, 4 clients | 243.26 ms | 650 |

Batching raised throughput, but by less than the pre-registered factor at 4 clients (H-S2 not met),
and adding clients lowered throughput: one Python process is the ceiling. Cold start was 2.67 s.

## 7. What breaks first at 100 times the questions (estimate, not measured)

The case study page computes the factor at which each limit breaks from the newest ledger
(`src/arena/site/what_if.py`, T626). On 2026-12-21 the daily token cap broke first (1.5 times), then
the 90-minute limit of the morning job (2.4 times), the size limit of GitHub Pages (12 times) and the
09:30 UTC lock (13 times). The list below names the reasons and the fixes, not that order.

1. **The 09:30 UTC lock.** LLM forecasters answer questions one after another; a hundred times the
   questions is a hundred times the LLM wall time, far past the window between the evening run and
   the lock. Fix in order: run forecasters for a question concurrently (needs a thread-safe budget
   guard, review item B3-12), keep the daily LLM sample fixed instead of growing it, and use the
   batch API for anything not bound to the lock.
2. **The daily token cap.** The cap is a hard budget (`src/arena/config.py`, SPEC 9.4); more
   questions means more `budget_exhausted` skips, which are visible by design. Scaling it is a
   spending decision, not an engineering one.
3. **The site build.** It renders one page per question and grows with the ledger; if its cost stays
   linear it moves from seconds to minutes. Fix: render pages of sealed days once, keyed by the seal
   hash (review item B4-25).
4. **Ledger load and verify.** Both are linear in the number of files and still small; a parse cache
   keyed by the seal hash (review item B4-18) is the prepared answer.
5. **The prediction API**, if it ever carried traffic: more worker processes before anything else.

## 8. Failure modes and what the system does

| Failure | Behaviour | Where |
|---|---|---|
| GitHub skips or delays a scheduled run | Morning runs every 20 minutes through the night; a run after the lock writes no forecasts and records the miss | `morning.yml`, `scripts/gate_due.py` |
| A data source is down | That topic records a warning; other topics run; no question is made from stale data | `src/arena/sources/` |
| An LLM call fails or returns bad JSON | One repair attempt, then a skip with the reason | `src/arena/forecasters/llm.py` |
| The token budget runs out | `budget_exhausted` skips; no silent substitute | `src/arena/llm/budget.py` |
| Two jobs push to the ledger at once | Rebase and retry; jobs are idempotent | `src/arena/ledger/gitsync.py` |
| A sealed file changes | `ledger verify` fails, the health check opens an `incident` issue | `src/arena/ledger/verify.py`, `src/arena/ops/` |
| CI fails on `main` | `stable` does not move; scheduled jobs keep running the last good code | `promote.yml` |

## 9. Open decisions

Recorded in `docs/project/DECISIONS.md`; the items from the review of 2026-12-04 that were not built,
and why, are listed under T482 and T485 in `docs/project/TASKS.md`.
