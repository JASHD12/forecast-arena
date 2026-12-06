# HANDOVER 2026-12-07: industry ML patterns + own time-series foundation model (pretrain, mid-train, post-train)

A plan for another agent to carry out. Nothing here is built yet. Read `AGENTS.md`, `CLAUDE.md`, `docs/project/PROGRESS.md` and this file first;
work on a fresh `claude/` branch from `main`, never merge, never push `main`.

## Context
The owner wants work that impresses AI/ML/DS working-student hiring managers in Germany, modelled on how well-known apps use ML
(Instagram multitask nets, Spotify contextual bandits, Pinterest PinSage GNN, Uber DeepETA linear transformers, Netflix transformer
recommenders; and similar apps in Germany, India and the US). The owner also asked whether we can pretrain our own model cheaply using
3 to 4 open models, then mid-train and post-train, instead of only fine-tuning an open LLM.

### Audit of what is already built (read-only check, 2026-12-06/07)
- `status.py`: DONE=396, OPEN_AGENT_TASKS=2 (T482, T485 remainders, measured not worth building; DECISIONS 2026-12-05).
- AWS plan items 1 to 6 built and run (T489 to T496: retrain on Fargate Spot, llm Lambda bench, lake + Athena, Step Functions, Cost Explorer,
  `aws.html`); T483/T483b built, bootstrap re-apply is the owner's (H74). Bedrock blocked at the account level (H76/H80).
- Inference brief: T478/T479 built (`serving_backends.py`, serve-bench, llama.cpp Lambda); GPU arms T479b and LiteRT-LM T487 wait for owner Colab runs (H73/H75).
- High-impact/cookbook items T497 to T505 built; paid results published (improvement loop: no candidate passed; SQL analyst 34/40).
- Live system healthy on 2026-12-06: CI green on main, all scheduled workflows green, `ledger verify` PASS (4637 forecasts), health checks pass, all 44 site pages 200.
- Already present and NOT to be duplicated: `bandit_hedge` (Hedge, non-contextual, `forecasters/bandit.py`, `lab/bandit_study.py`),
  `ml_power_torch` (MLP, multi-quantile), `ts_bench` (Chronos-Bolt tiny and Chronos-2 zero-shot), QLoRA fine-tuning (`lab/finetune/`),
  distillation labels (`lab/distill.py`), `llm_own` with reward (`lab/own_reward.py`), router/selector (`forecasters/router.py`, `lab/selector.py`),
  stacking (`lab/stacking_study.py`), ONNX export (`onnx_power.py`).

### Answer to the pretraining question (put this in DECISIONS)
- Pretraining an LLM from scratch is not sensible here: useful LLMs need billions of tokens and GPU weeks; a small one would forecast worse
  than the existing open models. "Combining 3 to 4 open LLMs" without training is model merging (mergekit-style), which is not pretraining.
- What IS feasible and impressive: **pretrain our own small time-series foundation model** (a few million parameters) from scratch on
  public series, and make pretraining cheap by **multi-teacher distillation from 3 to 4 open time-series foundation models** (soft quantile
  targets), then **mid-train** on German power with longer context and covariates, then **post-train** (quantile head on the train split,
  calibration, Brier-aligned objective, promote-or-keep). This is the full pretrain -> mid-train -> post-train pipeline on CPU or free Colab.
- LLM post-training stays as it is (QLoRA, `llm_own` reward). Model merging and GRPO on an LLM are proposals only (GPU cost, owner choice).

## Rules for the executing agent (break none)
- Fresh `claude/` branch from main; one PR per item group; never merge; never push main. Task ids after the highest in TASKS.md.
- I3/I4/I8: everything is evaluation or a NEW flag-off forecaster (config flag default off, like `agent_skills`); live forecasters,
  prompts and scores unchanged. Splits by batch day (train < validation < test); features only via the as-of gateway.
- Pre-register each experiment in `lab/prereg/` with metric and decision rule BEFORE its first run; results as `LabResult` files; cards by code (I5).
- Zero spend by default: CPU in Actions or `make`; larger runs as an owner-run free Colab notebook (HUMAN_TODO item). Paid GPU only with the owner's OK in chat.
- Licences: verify each teacher model's licence and pin revision (SOURCES.md, dated). No new dependency without a DECISIONS line (torch, numpy,
  scikit-learn are already pinned; check `requirements/*.txt`). No PyTorch Geometric; write the small GNN in plain torch.
- Every company claim ("Uber uses X") must be read from the company's own engineering blog or paper and cited in `docs/SOURCES.md` with the
  read date; drop any claim that cannot be verified (I5, never fabricate). The site may say "inspired by <public write-up>", never imply affiliation.
- `make check` green before each push; `scripts/readme_sections.py --check` after adding workflows or tests; Terraform only if needed and fmt-aligned.

## Items (priority = hiring impact per cost)

### 1. Own time-series foundation model: `tsfm_own` (pretrain, mid-train, post-train). Highest impact.
- **Corpus (public, already fetched or cached):** SMARD power prices and load, Open-Meteo weather, Wikipedia pageviews, ECB FX, crypto
  prices; optionally a public benchmark corpus (for example GIFT-Eval or Monash) only after checking its licence. Windows strictly before the
  validation start (I3). Build `src/arena/lab/tsfm/corpus.py` (windowing, scaling per series, sha256 of the corpus manifest).
- **Model:** decoder-only patch transformer (patches of 8 to 16 steps, 2 to 4 layers, d=128 to 256, quantile head with the 13 levels used by
  `ml_power_torch`), plain torch, deterministic seed. `src/arena/lab/tsfm/model.py`.
- **Pretraining, cheap via distillation:** teachers = 3 to 4 open TS foundation models (Chronos-Bolt tiny and Chronos-2 already pinned in
  `ts_bench.py`; candidates TimesFM, Moirai, TiRex; include each only if licence and CPU inference check out). Precompute teacher quantiles once
  per window (`tsfm/teachers.py`, cached, revision-pinned); loss = pinball to the true value + KL/pinball to the mean of teacher quantiles
  (weight fixed in the prereg). Also train a "no teacher" baseline to show what distillation buys.
- **Mid-training:** continue on German power only, longer context (for example 56 to 112 days), calendar and weather covariates.
- **Post-training:** fine-tune the quantile head on the train split, Platt calibration on out-of-fold predictions (reuse the `ml_power`
  pattern), promote-or-keep against `ml_power_lgbm`, `chronos` and the teachers on the validation split; test once.
- **Outputs:** `arena lab tsfm pretrain|midtrain|posttrain|eval`, ONNX export (reuse `onnx_power.py` pattern), model card, flag-off
  forecaster `tsfm_own` (pinned artefact like `lab/artefacts/llm_own.json`), Lab page section with the three-stage table (loss, Brier,
  CRPS/pinball, params, train minutes, cost). Notebook for a free Colab run if CPU time exceeds 30 min; the owner runs it (HUMAN_TODO).
- **Done when:** unit tests (shapes, determinism, no leakage across the split, teacher cache), a tiny CPU run in `make check` on fixtures,
  prereg committed, result file and card from the real run, forecaster off by default.

### 2. Uber DeepETA pattern: residual linear-attention transformer over the classical model.
- DeepETA (as publicly described by Uber; verify) learns a residual on top of a routing-engine ETA with a linear transformer over
  discretised/embedded features. Analogue: a small linear-attention transformer predicts the residual of `ml_power_lgbm` quantiles
  from embedded features (hour/weekday/holiday buckets, weather bins, recent errors). `src/arena/lab/residual_tx.py`, flag-off forecaster
  `ml_power_residual`, backtest via `src/arena/backtest/power.py`, paired day-block Brier vs `ml_power_lgbm`. Prereg first.

### 3. Spotify pattern: contextual bandit + off-policy evaluation.
- Extend the non-contextual Hedge to LinUCB / linear Thompson sampling choosing (or weighting) forecasters by context (domain, template,
  horizon, recent volatility, data freshness). The hiring-relevant part is **off-policy evaluation** on the logged ledger: IPS, SNIPS and
  doubly-robust estimates of a new policy's Brier from the existing forecasts, with bootstrap intervals, validated against the replay.
  `src/arena/lab/contextual_bandit.py`, `arena lab ope`, flag-off `bandit_linucb`. Reuse `bandit_study.py` replay. Prereg first.

### 4. Instagram pattern: one multitask network across question families.
- Shared trunk + per-family heads (MMoE or simple shared-bottom) over power, weather, attention, FX and crypto features vs one model per
  family; report negative transfer per family. `src/arena/lab/multitask.py`, evaluation only (no live forecaster unless it wins and the owner stages it).

### 5. Anomaly and drift detection on incoming data (fraud-detection pattern used by fintechs such as N26 or Paytm; verify sources).
- Isolation Forest / robust z-scores and PSI per source and feature on each morning's fetch; result shown on the status/ops page and as a
  health check that warns (never blocks) on drift. `src/arena/ops/drift.py`, tests with injected anomalies. Practical MLOps signal.

### 6. Pinterest PinSage pattern (lower priority, only if 1 to 5 are done).
- Graph of entities (bidding zones, cities, Wikipedia pages, currencies) with edges from co-movement and geography; a 2-layer
  GraphSAGE in plain torch gives entity embeddings used as extra features for the attention/weather models; evaluate the gain. Evaluation only.

### Not recommended (Proposals in DECISIONS)
- Netflix-style transformer recommender: no users or items here; its useful core (sequence model over forecaster histories to pick one) overlaps items 3 and the router.
- Pretraining an LLM from scratch; LLM model merging; GRPO on an LLM (GPU cost; owner choice).
- Anything visitor-facing that takes input (data-protection review).

## Real-world mapping section for the site (after the items exist)
A Lab page block "Industry patterns, reproduced at small scale": one row per implemented item: company and public source (verified link),
the pattern, our implementation, our measured result (from the result file), and what it does not show. Germany/EU examples to verify and
cite where they match an item: Deutsche Bahn (delay forecasting), Zalando (recommendations, size prediction), Delivery Hero (ETA), N26
(fraud); India: Swiggy/Zomato (ETA), Flipkart (demand forecasting), Paytm (fraud); US: Uber, Spotify, Netflix, Pinterest, Instagram,
Amazon (DeepAR-style quantile demand forecasting). Only rows with a verified source are shown.

## Docs
Explainer `docs/explainers/23-own-foundation-model.md` (pretrain/mid-train/post-train, distillation, why not LLM pretraining, ten interview
questions) and `24-industry-patterns.md` (ten questions); recruiter role card "ML engineering (models trained from scratch)" and stack rows;
README bullet via `scripts/readme_sections.py`; CODE_TOUR stops; TASKS, PROGRESS, DECISIONS, SOURCES.

## Owner items (HUMAN_TODO)
- Run the `tsfm_own` Colab notebook if the CPU run is too slow (free runtime first).
- OK in chat for any paid GPU run (none planned).

## Verification
`make check` (lint, mypy, unit tests with coverage floor, offline e2e incl. a tiny tsfm run); determinism tests (same seed, same weights hash);
leakage tests (no window after the split date); paired day-block Brier with intervals for every comparison; `make site-e2e` for new Lab
sections; CI green; every number traces to a result file; every company claim traces to a dated source.
