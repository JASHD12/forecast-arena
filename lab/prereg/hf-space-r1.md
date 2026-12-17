# Pre-registration: the Hugging Face Space's GPU replay against the recorded run (hf-space-r1)

Experiment id: `hf-space-r1` (T563). Registered 2026-12-17, **before any measurement**: no benchmark code exists in the repository at this commit,
and no row below has been run on the Space.
Evaluation only (SPEC 17): nothing here changes a live forecaster, prompt, threshold or version (I4, I8). No money is spent: the GPU part uses the
owner's daily ZeroGPU allowance (PRO, 40 minutes a day; SOURCES 2026-12-16), about one to two minutes of it.

## Why

The Space (T561, T562) replays frozen test questions of the fine-tuning set through `Qwen/Qwen2.5-1.5B-Instruct` (revision
`989aa7980e4cf806f80c7fef2b1adb7bc71aa306`) and the QLoRA adapter of `lab-qlora-r1`, on Hugging Face's ZeroGPU hardware, in the recorded run's 4-bit
NF4 form. A visitor sees the Space's probability next to the recorded one. This check says, before anyone reads much into that comparison, whether
the Space reproduces the record within the limit the project already uses for a second runtime of the same adapter (`arena lab ft-parity`, H-FT3,
T245), and how long a replay takes.

## Already seen (disclosed)

On 2026-12-16 the owner replayed one test row while bringing the Space up (T562): `power-max_gt-DE_LU-2026-10-02-v1`. Base model: margin 1.4375
(recorded 1.4375), probability 0.5011 (recorded 0.5011). Adapter: margin -0.2656 (recorded -0.2734375), probability 0.4639 (recorded 0.4588).
That row is **not** in the set below (the rule picks rows by hash, not by this observation), and nothing below was chosen after it.

## Rows (frozen)

The 24 rows with the smallest SHA-256 of their id (UTF-8, hex order) among the 276 rows of `test_oct` and `test_nov` in the fine-tuning set
(`lab/data/forecast-sft/`, pinned in `hub/manifest.json`), run in this order:

| # | id | split |
|---|---|---|
| 1 | `power-mean_gt-DE_LU-2026-11-12-v1` | test_nov |
| 2 | `power-min_lt-DE_LU-2026-10-03-v1` | test_oct |
| 3 | `power-min_lt-DE_LU-2026-10-31-v1` | test_oct |
| 4 | `power-up_vs_today-DE_LU-2026-10-28-v1` | test_oct |
| 5 | `power-min_lt-DE_LU-2026-10-20-v1` | test_oct |
| 6 | `power-max_gt-DE_LU-2026-11-06-v1` | test_nov |
| 7 | `power-spread_gt-DE_LU-2026-11-04-v1` | test_nov |
| 8 | `power-evening_gt-DE_LU-2026-11-05-v1` | test_nov |
| 9 | `power-spread_gt-DE_LU-2026-10-13-v1` | test_oct |
| 10 | `power-max_gt-DE_LU-2026-10-31-v1` | test_oct |
| 11 | `power-spread_gt-DE_LU-2026-10-29-v1` | test_oct |
| 12 | `power-min_lt-DE_LU-2026-11-16-v1` | test_nov |
| 13 | `power-spread_gt-DE_LU-2026-10-20-v1` | test_oct |
| 14 | `power-spread_gt-DE_LU-2026-10-15-v1` | test_oct |
| 15 | `power-min_lt-DE_LU-2026-10-17-v1` | test_oct |
| 16 | `power-evening_gt-DE_LU-2026-10-17-v1` | test_oct |
| 17 | `power-spread_gt-DE_LU-2026-11-03-v1` | test_nov |
| 18 | `power-up_vs_today-DE_LU-2026-10-30-v1` | test_oct |
| 19 | `power-min_lt-DE_LU-2026-10-23-v1` | test_oct |
| 20 | `power-evening_gt-DE_LU-2026-10-14-v1` | test_oct |
| 21 | `power-min_lt-DE_LU-2026-10-29-v1` | test_oct |
| 22 | `power-evening_gt-DE_LU-2026-11-08-v1` | test_nov |
| 23 | `power-up_vs_today-DE_LU-2026-10-25-v1` | test_oct |
| 24 | `power-max_gt-DE_LU-2026-10-20-v1` | test_oct |

## Procedure (frozen)

- **Who and where.** The owner, signed in to Hugging Face in a browser, starts the run once from the Space's GPU tab, as the **first GPU use after
  the deployment** that carries the benchmark. A signed-out call gets no GPU time on ZeroGPU (T562), and whether a script with a user token gets
  the token owner's allowance is not documented (SOURCES 2026-12-17), so the run is started from the browser. The result records the code commit,
  the GPU name, the library versions and how many GPU calls the Space process had served before the run (`gpu_calls_before`; 0 means a cold start).
- **What runs.** Each row's unedited prompt goes through exactly the path of the GPU tab: one `@spaces.GPU` call that returns the margins
  `logit(YES) - logit(NO)` of the adapter and of the base model (adapter switched off). One call per row, 24 calls, in the order above.
- **Timing.** In the Space process, the wall time of each call (`time.perf_counter` around it): it includes waiting for a GPU, ZeroGPU's hand-off
  to its worker and both forward passes. Cold start: the first call. Warm: the median (p50) and the 95th percentile (p95, nearest rank) of calls
  2 to 24.
- **SQL tool latency.** From outside the Space, signed out: 20 calls of the MCP tool `run_sql` with its first example query
  (`SELECT forecaster_id, count(*) AS forecasts FROM forecasts GROUP BY ALL ORDER BY forecasts DESC`) through the Gradio client, one after the
  other; p50 and p95 of the client-side wall time, the first call reported separately.

## Hypotheses and decision rules

Probabilities are the recorded run's own Platt map of each arm, read back from its validation scores (`arena.hub.replay.platt_from_scores`; the map
belongs to this runtime), clipped to [0.01, 0.99]. The comparison is `arena.lab.ft_parity.compare` (the code of `arena lab ft-parity`), once per
arm, Space margins against the recorded margins of the same rows (`eval/scores_qlora_1_5b.jsonl` of the adapter repository).

- **H1 (adapter parity).** Brier score of the Space's adapter probabilities minus that of the recorded ones, on the 24 rows: **less than 0.005**.
  Met or not met.
- **H2 (base parity).** The same for the base model. Met or not met.
- **Reported, no decision:** mean and maximum absolute margin difference, margin correlation, the largest per-row probability difference, cold
  start, warm p50 and p95, SQL p50 and p95.

If any GPU call fails, the failure is recorded with its error, no number is put in its place (I6), and H1 and H2 are **not decided** (they need all
24 rows); the run is not repeated to get a decision. Every verdict is published as found, on the lab card, in the result file and on the Space next
to the replay.

## Outputs

`evals/results/hf-space-r1.json` (computed by code from the raw file the Space produces and the SQL timings), the raw files beside it, the card
`docs/lab/hf-space-r1.md`, and one row in the serving comparison of `docs/lab/README.md`.
