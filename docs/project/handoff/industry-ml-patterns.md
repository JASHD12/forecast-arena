# HANDOVER 2026-12-07: industry ML patterns + own time-series foundation model (pretrain, mid-train, post-train)

A plan for another agent to carry out (Parts 0 and A to F). Nothing here is built yet; start with PART 0, which sets the order. Read `AGENTS.md`, `CLAUDE.md`, `docs/project/PROGRESS.md` and this file first;
work on a fresh `claude/` branch from `main`, never merge, never push `main`.

## PART 0 (v2, 2026-12-06): priorities and hiring-manager framing. Read this first

This replaces the first PART 0 of this handover. It reorders the work around one business number (PART F) and adds an owner-readiness
track. Parts A to E stay as specified; only their priorities changed (table below). Where an item here and an item in A to E
differ, this part wins for the order and the referenced part wins for the content.

### Why this order (findings of a fresh review of code, site and README, 2026-12-06)
- **No business number:** nothing on the site turns forecast quality into money, time or risk. Hiring managers think in KPIs; a Brier score of
  0.193 means nothing to most of them.
- **The recruiter hero's second item is confusing:**
  - The base rate has the better Brier score (0.2337 against 0.2499), yet both trigger alerts on the same days, and 17 of those alerts are false.
  - It reads as "the model does not help".
- **Stale "pending" text:** the LLM-inference role card says "the engine benchmark runs are pending" (`src/arena/site/recruiters.py:158` and `:471`),
  although `evals/results/serving-r2-llamacpp.json` and `aws-lambda-bench-r1.json` exist.
- **A role card with no number:** the evaluation-engineering card has none, although the SQL analyst scored 34 of 40.
- **Breadth hides depth:**
  - The README has 526 lines, with 7 dense bullets on its first screen.
  - The site menu has 24 entries.
  - 43 lab evaluations look like many small experiments.
- **The strongest asset is unused:**
  - The cache holds 8 years of German **hourly** day-ahead prices (`data_cache/smard/4169`, 424 weekly chunks, 2018-10 to 2026-11).
  - Power forecasts lock at B 09:30 UTC (SPEC 7.1), which is before the day-ahead auction closes.
  - So the project can honestly measure what a forecast is worth for a decision that has to be committed before the auction. Energy is one of
    Germany's largest ML employers.
- **Authorship risk:** README line ~502 says the project was "built by an AI coding agent following an operating manual". In an interview the owner
  must be able to defend it and must show something they built themselves. Handled openly, this is a strength: specifying, steering and
  auditing an AI agent with integrity rules is a skill teams now hire for.

### The target pitch (every flagship serves this one sentence)
> "My forecasts of German electricity prices are committed before the day-ahead auction. Used to schedule a flexible load, they would have
> saved **€X a year (95% interval)** against a naive plan, which is **Y% of what perfect foresight achieves**. Every number is reproducible from an
> append-only, pre-registered record. And here is a page where you can try it yourself."

X and Y come only from a result file (I5). If the model does not beat the naive plan or persistence in euros, that is published as the result,
and the pitch becomes the honest negative.

### Principles (in addition to every earlier rule)
- **Depth over breadth.** No new lab evaluation unless it feeds a flagship.
- **No new top-level menu entries.** The menu has at most 7 primary items, and demos go under "Demos".
- **One headline per flagship.** Each flagship has one headline number from a result file, a demo reachable in two clicks, a role-card line,
  an Industry-mirror row with a verified source, and an explainer with ten interview questions.
- **Unchanged rules:**
  - I1 to I8 and S1 to S12;
  - zero spend by default;
  - pre-registration before any run;
  - flag-off forecasters;
  - visitor input never leaves the browser (PART B);
  - no company claim without the company's own dated source.

### Two-week target (what the owner needs first)
- Days 1 to 2: P0 (legibility fixes, owner-readiness pack).
- Days 3 to 9: F1, value in euros, as a backtest result with an interval.
- Days 10 to 12: the charging-planner demo (F1 demo), plus the README, recruiter page and CV bullets regenerated with the € result.

Everything else comes after that.

### Priority map (strict order; one PR per row; never merge)
| Order | Item | Where specified | Days | What a hiring manager sees |
|---|---|---|---|---|
| P0.1 | Recruiter hero and role cards fixed | below | 0.5 | 3 clear results, a number on every card, no "pending" |
| P0.2 | README first screen ≤ 40 lines; "How it was built" told honestly | below | 0.5 | the pitch in 20 seconds |
| P0.3 | Menu ≤ 7 primary items + "More"; "Featured 5" on the Lab page | below | 0.5 | a site that is easy to navigate |
| P0.4 | Owner-readiness pack (Track O) | below | 1 | an owner who can defend every line |
| P0.5 | Docs lint in `make check` | PART D3 | 0.5 | (quality; prevents stale text) |
| P0.6 | Industry-mirror table (existing work only) | old PART 0 P0.1 | 0.5 | "this is what we do at work" |
| **P1.1** | **F1: value of a forecast in euros (hourly profile model + decision layer)** | **PART F** | **5-7** | **a € KPI with an interval** |
| P1.2 | F1 demo: charging/battery planner in the browser | PART F + B | 2-3 | they use it |
| P1.3 | Experimentation: contextual bandit + OPE (IPS/SNIPS/DR) + A/B toolkit (CUPED, sequential) | A3 + old P1.2 | 4-5 | core DS skill set |
| P1.4 | Own TS foundation model (pretrain → mid-train → post-train); hourly head is a challenger in F1, judged in € | A1 | 6-10 | "trained my own model" |
| P1.5 | What-if explorer + local forecasting game | B1, B2 | 3-4 | explainability they can touch |
| P1.6 | Ask the Arena semantic router (EN/DE, in browser) | C | 4 | LLM engineering with evaluation |
| P2.1 | Model monitoring: drift (PSI), calibration drift, model-health panel | A5 | 2-3 | MLOps |
| P2.2 | Agent control plane E1 | E1 | 3-4 | agent engineering |
| P2.3 | F1 live shadow plan (daily, before lock, labelled shadow, not in the ledger; flag off) | PART F | 2 | runs every day |
| P2.4 | Residual transformer over LightGBM (DeepETA pattern) | A2 | 3-4 | deep learning on tabular data |
| P2.5 | SQL explorer in the browser (DuckDB-WASM) | B3 | 2 | data engineering |
| P3 | agent_wiki and knowledge base (D1, D2); multitask (A4); own-series upload (B4); simulator (B5); scoring playground (B6); GNN (A6); LLM arm in F1 | as cited | - | research depth |
| blocked | AgentCore arm (E2) | E2 | - | waits for Bedrock access (H76/H80) |

### P0 details (exact changes)
- **P0.1 Recruiter page** (`src/arena/site/recruiters.py`, `templates/recruiters.html`, `site_content/recruiters.md`):
  - The hero has exactly three items:
    - (1) the backtest result with its interval (ML 0.1930 against 0.2205 for persistence and 0.2466 for the base rate, from the result file);
    - (2) the live standings with "too early to tell";
    - (3) the best honest negative result.
    Once F1 lands, its € result becomes item 1.
  - The decision-study item (`forecast_audit.headline`) moves to the case-study page unchanged.
  - Role cards:
    - LLM inference: use the measured numbers from `serving-r2-llamacpp.json` and `aws-lambda-bench-r1.json` (cold start, latency, cost per 1,000
      answers) and drop the word "pending".
    - Evaluation engineering: SQL analyst execution accuracy (34/40, from `lab-sql-analyst-r1.json`) and the improvement-loop gate verdict.
  - Test: no role card contains "pending", and every card renders one number taken from a file.
  - Add a short German summary paragraph only after a German speaker has checked it (owner item). Without that check, leave it out.
- **P0.2 README** (generated parts stay generated by `scripts/readme_sections.py`):
  - The first screen holds the pitch, the chart, three results, "Try it" links (once demos exist), "What I built" grouped by role
    (ML / MLOps / LLM / Data / Cloud), the recruiter link and the contact block. Everything else goes inside `<details>`.
  - Replace the line-~502 sentence with a "How it was built" paragraph that states only true facts:
    - the owner wrote the spec and the operating manual with integrity rules;
    - an AI coding agent implemented the code under those rules;
    - the owner reviewed and merged every PR and approved every paid run;
    - name what the owner built by hand (Track O2) once it exists.
  - The owner approves this wording before it is merged (HUMAN_TODO). Never overclaim authorship.
  - Test: the line count above `<details>` is ≤ 40.
- **P0.3 Navigation:**
  - 7 primary items: Home, Leaderboard, Demos, Lab, How it works, For recruiters, About. The rest goes under "More".
  - The Lab page pins a "Featured 5" (one line and one number each, from result files). The other evaluations sit in a collapsed table.
  - No page is removed. The link check and a11y pass.

### Track O: owner readiness (agent prepares; owner does). P0.4
- **O1 `docs/owner/defend.md`** (agent drafts):
  - the five design decisions with their trade-offs: as-of gateway, Brier and day-block bootstrap, hash-chained ledger, pre-registration,
    flag-off staging;
  - what the owner decided and what the agent implemented;
  - 25 likely interview questions drawn from the explainers, each with a short honest answer and a `file:line` link;
  - a "whiteboard set": Brier score, the bootstrap interval and the cheapest-hours scheduler, each written from memory in under 15 minutes.
- **O2 Owner builds one component by hand:**
  - The agent commits only failing tests and a typed stub for `src/arena/decision/schedule.py::cheapest_hours`, the core of F1.
  - The owner implements it (their own commit) before F1 continues. If the owner declines, the agent implements it and the README says so.
  - HUMAN_TODO item with exact steps: run the tests, implement, run `make check`, push to a `claude/` branch or to the owner's own branch.
- **O3 Demo script and CV bullets:**
  - `docs/owner/demo-script.md`: a 2-minute screen-recording script along the demo path.
  - `scripts/cv_bullets.py` writes `docs/owner/cv_bullets.md` (5 bullets, every number read from result files, I5, regenerated after each flagship).
  - A LinkedIn post draft, which the owner edits.
- **O4 Target list template** `docs/owner/targets.md`:
  - columns: employer type (energy/utility/trading/flexibility; e-commerce and marketplaces for experimentation; insurance/finance for
    calibration and risk; any for MLOps/LLM), matching flagship, and the 60-second pitch variant;
  - the owner fills in real employers;
  - the agent adds no employer facts without a source.
- **O5 Owner:** choose one contact address. Today two different addresses appear (README and privacy page). Do not write either address into
  new docs.

### Industry-mirror rules and candidate rows (P0.6; then one row per finished flagship)
Columns: what industry does | public source (the company's own blog or paper, read date in `docs/SOURCES.md`) | what this project does | measured
result | code link.
Drop any row without a verified source.

Candidates to verify:
- **F1:** flexibility and dynamic-tariff providers in Germany that schedule EV, heat-pump or battery loads on day-ahead prices.
  - Candidates: Tibber, 1KOMMA5°, Octopus Energy Germany, sonnen, Next Kraftwerke. Read their own pages.
  - Also cite the German legal context: the dynamic-tariff obligation (EnWG §41a) and controllable devices (EnWG §14a), from the official law
    text or BNetzA.
- **Forecasting:** probabilistic demand forecasting (Amazon's DeepAR paper; Zalando and Deutsche Bahn only if a public write-up exists).
- **Experimentation:** Spotify (bandits); experimentation platforms at Zalando or Booking.com (verify).
- **Foundation models:** the Chronos, TimesFM and Moirai papers.
- **Champion/challenger, monitoring, audit trail:** generic MLOps practice. Cite a vendor-neutral source or omit the company.

### Priority of each item in Parts A to E
| Item | Priority |
|---|---|
| A1 `tsfm_own` | P1.4 |
| A2 residual transformer | P2.4 |
| A3 bandit + OPE (+ A/B toolkit) | P1.3 |
| A5 drift | P2.1 |
| B1, B2 | P1.5 |
| B3 | P2.5 |
| C | P1.6 |
| D3 | P0.5 |
| E1 | P2.2 |
| A4, A6, B4 to B6, D1, D2 | P3 |
| E2 | blocked |

### Owner items (the executing agent adds them to `docs/project/HUMAN_TODO.md`)
- approve the "How it was built" wording;
- choose one contact address;
- do O2 (implement `cheapest_hours`);
- have a German speaker check any German summary;
- approve the F1 live shadow;
- fill `docs/owner/targets.md`.

---

## PART A: industry ML patterns and an own time-series foundation model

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

## Items (execution order is set in PART 0, not by the numbering here)

### 1. Own time-series foundation model: `tsfm_own` (pretrain, mid-train, post-train).

**Priority: P1.4** (see PART 0; its hourly head enters PART F as a challenger, judged in euros).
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

**Priority: P2.4** (see PART 0).
- DeepETA (as publicly described by Uber; verify) learns a residual on top of a routing-engine ETA with a linear transformer over
  discretised/embedded features. Analogue: a small linear-attention transformer predicts the residual of `ml_power_lgbm` quantiles
  from embedded features (hour/weekday/holiday buckets, weather bins, recent errors). `src/arena/lab/residual_tx.py`, flag-off forecaster
  `ml_power_residual`, backtest via `src/arena/backtest/power.py`, paired day-block Brier vs `ml_power_lgbm`. Prereg first.

### 3. Spotify pattern: contextual bandit + off-policy evaluation.

**Priority: P1.3** (see PART 0).

Expanded scope (moved here from the first PART 0): (a) contextual bandit (LinUCB / linear Thompson) choosing forecasters by context;
(b) **off-policy evaluation** (IPS, SNIPS, doubly robust) of a new policy from the logged ledger, validated against replay; (c) an
**A/B-testing toolkit on forecaster comparisons**: power analysis (exists on Findings; reuse), CUPED-style variance reduction with a
pre-period covariate, sequential testing with always-valid intervals, and a "stop or continue" decision per comparison. Industry mirror:
experimentation platforms and bandits at e-commerce, food-delivery and streaming companies (verify each source; drop unverified rows).
- Extend the non-contextual Hedge to LinUCB / linear Thompson sampling choosing (or weighting) forecasters by context (domain, template,
  horizon, recent volatility, data freshness). The hiring-relevant part is **off-policy evaluation** on the logged ledger: IPS, SNIPS and
  doubly-robust estimates of a new policy's Brier from the existing forecasts, with bootstrap intervals, validated against the replay.
  `src/arena/lab/contextual_bandit.py`, `arena lab ope`, flag-off `bandit_linucb`. Reuse `bandit_study.py` replay. Prereg first.

### 4. Instagram pattern: one multitask network across question families.

**Priority: P3** (see PART 0).
- Shared trunk + per-family heads (MMoE or simple shared-bottom) over power, weather, attention, FX and crypto features vs one model per
  family; report negative transfer per family. `src/arena/lab/multitask.py`, evaluation only (no live forecaster unless it wins and the owner stages it).

### 5. Anomaly and drift detection on incoming data (fraud-detection pattern used by fintechs such as N26 or Paytm; verify sources).

**Priority: P2.1** (see PART 0).
- Isolation Forest / robust z-scores and PSI per source and feature on each morning's fetch; result shown on the status/ops page and as a
  health check that warns (never blocks) on drift. `src/arena/ops/drift.py`, tests with injected anomalies. Practical MLOps signal.

### 6. Pinterest PinSage pattern (lower priority, only if 1 to 5 are done).

**Priority: P3** (see PART 0).
- Graph of entities (bidding zones, cities, Wikipedia pages, currencies) with edges from co-movement and geography; a 2-layer
  GraphSAGE in plain torch gives entity embeddings used as extra features for the attention/weather models; evaluate the gain. Evaluation only.

### Not recommended (Proposals in DECISIONS)
- Netflix-style transformer recommender: no users or items here; its useful core (sequence model over forecaster histories to pick one) overlaps items 3 and the router.
- Pretraining an LLM from scratch; LLM model merging; GRPO on an LLM (GPU cost; owner choice).
- Anything visitor-facing that takes input (data-protection review).

## Real-world mapping section for the site (after the items exist)

**Priority: P0.6 (the Industry-mirror table; rows added as items land)** (see PART 0).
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

---

## PART B of the 2026-12-07 handover: interactive website with visitor input, privacy by design (EU/Germany)


### Context
The owner wants the site to be interactive (visitors type, move sliders, upload a series) so hiring managers can *use* the ML, while staying
inside EU/German rules. Today: the site promises no cookies, no local storage, no third-party loads, no forms (`site_content/privacy.md`);
interactive parts already exist: Ask page with in-browser lookup answers (`static/chat.js`), an opt-in in-browser LLM that downloads only on click
(`static/chat-llm.js`, WebLLM from jsdelivr, sha256-pinned), the off-by-default cloud Ask (`chat-cloud.js`, Bedrock; kept off; legal draft in
`docs/project/handoff/privacy-aws-draft.md`), a Play slider (`templates/play.html`) and question search (`templates/questions_index.html`).

### Core design rule: input never leaves the visitor's device
Every new feature computes in the browser from files the site already publishes. Nothing typed, chosen or uploaded is sent anywhere, stored on
a server, or stored on the device. Then the operator does not process the visitor's input as personal data, and the existing privacy notice
(GitHub Pages hosting logs only) stays true apart from a short section describing the local tools. This is the agent's working reading,
**not legal advice**: the owner confirms the final privacy text (HUMAN_TODO item; a lawyer or the HBDI Hessen can confirm).

### Legal checklist the agent must satisfy and record in DECISIONS (read the official texts first, cite in SOURCES with dates)
- **GDPR Art. 5(1)(c), 25 (data minimisation, privacy by design):** no input leaves the browser; enforce with a Content-Security-Policy
  `<meta>` whose `connect-src` is `'self'` on the new pages (test that asserts it), and a test that greps the new JS for `fetch(`/`XMLHttpRequest`/`sendBeacon`
  to anything but same-origin static files.
- **TDDDG s.25 (storage on the device):** no cookies, no localStorage/sessionStorage/IndexedDB on the new pages. Persistence only by an explicit
  "download my results (JSON)" and "load file" button (the visitor holds the file). If the owner later wants storage, it needs a fresh s.25 analysis first.
- **No third-party requests (IP transfer, cf. LG München I, 3 O 17493/20, Google Fonts):** self-host every library and model under `site/static/vendor/`
  with version, sha256 and licence file (onnxruntime-web, duckdb-wasm, Apache-2.0/MIT; verify). The existing click-to-download WebLLM stays as it is
  (it names jsdelivr and Hugging Face before the click) and is not a model for new features.
- **DDG s.5 imprint and GDPR Art. 13:** imprint exists; add a "Tools that run in your browser" section to `site_content/privacy.md` (English and German),
  drafted by the agent, published only after the owner approves (HUMAN_TODO).
- **EU AI Act Art. 50:** any generated text shown to visitors is labelled as AI-generated (only relevant if a new tool shows model text; the planned
  tools show numbers from models, labelled "model output, research, not advice").
- **Uploads:** a pasted/uploaded CSV is read with FileReader in memory, size-limited (e.g. 1 MB), never sent; the page says "stays in your browser;
  please do not upload personal data".
- **Accessibility:** keyboard use, labels, contrast; the existing a11y job (`make site-e2e`, CI `a11y`) must pass for every new page.
- **Not built (needs a separate legal review and owner decision):** anything server-side with visitor input (cloud Ask, accounts, leaderboards of
  visitors, analytics, comments, email). The Bedrock Ask stays off (`privacy-aws-draft.md` is its review path).

### Interactive features (each is a page or a section under "Demos", static files + JS, no server)

**Priority: B1 and B2: P1.5; B3: P2.5; B4, B5, B6: P3** (see PART 0). The F1 charging planner (PART F) follows the same rules.
1. **What-if explorer for the power model (`whatif.html`).** Export `ml_power` / `onnx_power` (and later `tsfm_own` from Part A item 1) to ONNX
   (pattern: `src/arena/forecasters/onnx_power.py`), run it in the browser with self-hosted onnxruntime-web; sliders for the features of a
   chosen published question (load, wind, solar, temperature, lagged prices) show the predicted quantiles and P(YES) live, plus per-feature
   contributions (precomputed SHAP-style baselines or finite differences in JS). A parity test checks JS (via Node in `make site-ts` tests) against
   Python on fixed inputs to 1e-6. Labelled "model output for exploration, not the live forecast".
2. **Your own forecast game, local only (extend `play.html`).** The visitor gives probabilities for resolved and open questions; Brier, calibration
   curve and "you vs each model" are computed in the browser; results export/import as a JSON file; nothing stored. Teaches proper scoring.
3. **SQL and notebook-style explorer over the public record (`explore.html`).** DuckDB-WASM (self-hosted) loads the published Parquet files
   (`data.html` exports); a SQL box with example queries, a results table and a chart; read-only by construction (in-memory DB of public files).
   Optionally the existing SQL guard rules (`src/arena/lab/sql_analyst.py`) ported to JS for a "safe mode" demo.
4. **Forecast your own series (`try-model.html`).** Paste or upload a CSV (date,value); in-browser seasonal-naive, ETS and the ONNX
   `tsfm_own`/Chronos-free model give quantile forecasts and a backtest chart; file stays in memory. Strong "I trained and ship a model" signal.
5. **Ensemble and bandit simulator (`simulate.html`).** Choose forecasters, Hedge eta, weights or a contextual-bandit policy (Part A item 3);
   replay the published record in the browser and see the score path with day-block intervals. Uses only published JSON.
6. **Calibration and scoring playground (section on `methods.html`).** Drag a forecaster's probabilities or pick a recalibration (Platt, isotonic) and
   see Brier, log score, reliability diagram and the Murphy decomposition update; reuse the scoring definitions (SPEC 10) ported to JS with a parity test.

### Engineering rules for Part B
- TypeScript sources compiled by the existing `make site-ts` (pattern of `chat.ts` -> `static/chat.js`); Node unit tests for every numeric function with
  Python parity fixtures (scores in JS must match `arena.scoring` exactly on the fixtures).
- Size budget per page (e.g. under 15 MB total including WASM and model; GitHub Pages limits checked and noted in SOURCES); lazy-load heavy assets only
  after a click ("Load the model (N MB, from this site)").
- Site build generates the data files the tools read (`src/arena/site/build.py`), so every number shown comes from code (I5); tools label results
  "computed in your browser from the public record".
- I4: no tool writes to or mixes with the live record; I8: nothing a visitor does changes a forecaster.
- Explainer `docs/explainers/25-interactive-site.md` (privacy-by-design reasoning, the legal checklist, ten interview questions); recruiter page links
  "Try it" to the tools; README bullet via `scripts/readme_sections.py`.

### Owner items (HUMAN_TODO)
- Approve the new privacy-notice section (EN and DE) before the tools are linked from the navigation (the pages can be built and tested first).
- Optional: have the text checked by a lawyer or ask the HBDI; the agent's reading is not legal advice.

### Verification (Part B)
Node parity tests (JS vs Python on fixtures); CSP and no-network tests on the new pages (Playwright: block all non-same-origin requests and assert
none were attempted while using each tool); `make site-e2e` (links, a11y); `make check`; CI green; privacy page updated only after owner approval.

---

## PART C of the 2026-12-07 handover: Ask the Arena chatbot with semantic routing, in the browser, EU/Germany rules applied

**Priority: P1.6** (see PART 0).


### Context (what exists, read 2026-12-07)
- `ask.html` + `static/chat.js` (source `chat.ts`, built by `make site-ts`): rule pipeline with hard guard refusals, BM25 retrieval over the
  published docs (same formula as `arena.agent.retrieval.BM25Index`), lookups and estimates from the site pack, a route trace on every answer.
- Router r1 (T455 to T459, `lab/prereg/router-r1.md`, `arena.lab.router`, result `lab-router-r1.json`): TF-IDF logistic regression exported to
  JSON; H-RT1 (beat the rules) not met, so the page routes with rules; the classifier is kept for the hybrid arm, and a refusal is never undone.
- Tier 2: opt-in in-browser LLM (WebLLM, Qwen2.5-0.5B) that may only reword facts (numbers checked). Tier 3: cloud Ask (Bedrock), off.
The owner wants a real **semantic router** (embedding-based, the pattern used by production assistants) and the EU/German rules applied.

### Design: semantic router r2, fully in the browser
- **Embedding model:** a small multilingual sentence-embedding model so German and English questions both work (candidates to verify:
  a static distilled embedding such as Model2Vec, or a quantized multilingual-e5-small / MiniLM in ONNX). Choose by size (target under 30 MB,
  lazy-loaded after a click, or under 5 MB if loaded on page open), licence (Apache-2.0/MIT, pinned revision and sha256), and CPU latency
  (under 50 ms per question on a laptop). Self-hosted under `site/static/vendor/` (no third-party request; Part B rule).
- **Routes:** the existing intents (lookup, estimate, methods/doc question, compare forecasters, refuse/off-topic, ...). Each route has 20 to 50
  reviewed example utterances in EN and DE (`site_content/ask_routes.jsonl`, data, not code); centroids or kNN over example embeddings,
  computed at site build time with the same model in Python (`src/arena/lab/semantic_router.py`) and shipped in the pack.
- **Decision:** cosine similarity to the best route; below a calibrated threshold -> "not sure" answer with suggestions (never a guess, I6);
  the guard refusals (personal data, advice, injection-looking text) run first and can never be overridden (as in r1). The route trace shows route,
  score, runner-up and "routed by meaning (embedding model X)".
- **Semantic retrieval:** hybrid BM25 + dense retrieval over the published docs and lab cards for "how does X work" questions, with reciprocal
  rank fusion; answers quote the source passage and link it. Numbers only from the pack (the existing number check stays).
- **Optional wording tier:** the in-browser LLM may reword the routed facts (unchanged rule: any number not in the facts is rejected).

### Evaluation (pre-register first: `lab/prereg/router-r2.md`)
- Fresh frozen golden file `evals/golden/ask-router-v2.jsonl` (EN and DE, paraphrases, typos, off-topic, injection attempts), whole template
  families per split, hash recorded before any fit; r1's test file is not reused for selection.
- Arms: rules, TF-IDF LR (r1), semantic r2, hybrid (guards -> semantic -> rules fallback). Metrics: macro-F1 and accuracy per route, refusal
  precision and recall (refusal recall must not drop), "not sure" rate, German vs English accuracy, size, load time, p95 latency.
- Decision rule fixed in the prereg (for example: hybrid replaces rules only if macro-F1 improves by at least 0.05 with refusal recall not lower);
  a negative result is published. Parity test: Python and browser embeddings/scores equal within 1e-5 on fixtures (Node test in `make site-ts`).
- Result `evals/results/lab-router-r2.json`, card `docs/lab/router-r2.md`, Lab page row, explainer 16 router section updated.

### EU/Germany rules for the chatbot (agent records the reading in DECISIONS; owner approves the privacy text; not legal advice)
- **GDPR (Art. 5, 25):** the question, the embedding and the answer are computed in the browser and never sent; no server, no logs of questions.
  Enforced by the Part B CSP (`connect-src 'self'`) and a Playwright test that blocks and counts non-same-origin requests while asking 20 questions.
- **TDDDG s.25:** no chat history stored (no cookies, no local storage); a "download this conversation" button is the only persistence.
- **No third-party loads:** embedding model and runtime self-hosted; the existing WebLLM tier keeps its explicit click-to-download notice naming its hosts.
- **EU AI Act Art. 50(1):** the page states clearly that the visitor is using an automated assistant (AI system), which answers from published data
  and can be wrong; shown before the first question. **Art. 50(2):** text generated by the optional in-browser LLM is marked as AI-generated in the
  answer and in machine-readable form (for example a `data-ai-generated="true"` attribute and the route trace); the agent reads the current Art. 50
  guidance/Code of Practice status and dates it in SOURCES.
- **Content limits:** no advice of any kind (S12), no answers about persons (person articles are excluded; the guard refuses questions about private
  individuals), German and English refusal texts; input length limit stays (200 characters).
- **Accessibility:** the chat is keyboard-usable, answers are announced to screen readers (`aria-live`), contrast checked; CI `a11y` passes.
- **Cloud tier stays off.** Turning it on needs the separate review in `docs/project/handoff/privacy-aws-draft.md` plus Bedrock access (H76/H80) and the owner's decision.

### Pieces
`src/arena/lab/semantic_router.py` (embed, centroids, threshold calibration on validation, export to pack), `arena lab router-r2`,
`site_content/ask_routes.jsonl`, pack `router.semantic` block with size test, `chat.ts` `routeSemantic()` and hybrid dispatch, self-hosted
vendor files with licence and sha256, Node tests, Playwright no-network test, privacy section text (EN/DE) for the owner, explainer update,
DECISIONS (model choice with sizes and latency measured), SOURCES (model card, licence, AI Act Art. 50 reading, dates).

### Owner items
- Approve the chatbot paragraph of the privacy notice and the AI disclosure text (EN/DE) before release.
- Choose whether the embedding model loads on page open (smaller model) or after a click (larger, better German).

### Verification (Part C)
Prereg committed before any fit; golden hash test; Node parity tests; Playwright no-network test; `make site-e2e` (links, a11y); `make check`;
CI green; route trace visible on every answer; refusals never overridden (test); result published whatever it shows.

---

## PART D of the 2026-12-07 handover: Karpathy's "LLM wiki" pattern, adapted


### Context
Source: https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f (`llm-wiki.md`, created 2026-04-04, read 2026-12-07; an "idea
file", no code, no licence stated). The pattern: instead of RAG re-deriving knowledge per query, an LLM agent incrementally maintains a
persistent wiki of interlinked markdown pages between the user and immutable raw sources. Three layers (raw sources, wiki, schema file such as
AGENTS.md), three operations (ingest: update 10-15 pages per source, `index.md`, append-only `log.md`; query: read `index.md`, answer with citations,
file good answers back; lint: contradictions, stale claims, orphan pages, missing links), optional local search (BM25/vector).
It fits this project well because we already have the raw-source layer (ledger, lab cards, source data), the schema (AGENTS.md) and an
append-only log habit (PROGRESS, DECISIONS), plus BM25 retrieval and a track-record memory (`agent_memory`, `arena.memory.store`).
What already exists and must not be duplicated: `agent_memory` (calibration card + nearest past cases, built by code; result `lab-agent-memory-r1`),
`arena.agent.retrieval` (BM25), `vectorstore.py`, the docs assistant (`lab/docs_assistant.py`).

### Integrity adaptations (non-negotiable)
- **I3, as-of wiki:** a forecaster may only read a wiki version built from information available before its forecast time. The wiki is
  versioned by date (`wiki/<domain>/` snapshot per batch day, content hash recorded in the forecast meta like `MEMORY_REVISION`).
- **I5, no LLM numbers:** every number on a wiki page is filled by code from the ledger or a result file (templated slots); the LLM writes only
  prose (patterns, failure modes, open questions). Lint rejects a page whose numbers do not match the code values.
- **I8:** ingest prompt, page schema and lint rules are frozen per revision; a change is a new revision and a new forecaster version.
- **S11:** source text and model output are data; the ingest step never executes instructions found in sources.

### D1. `agent_wiki`: a forecaster that reads a maintained domain wiki (research arm, flag off)

**Priority: P3** (see PART 0).
- **Ingest (after each resolution, or replayed for evaluation):** for each resolved question, update the domain pages
  (`power/overview.md`, `power/drivers.md`, `power/failure-modes.md`, per-entity pages such as bidding zones, cities, Wikipedia pages, currencies),
  `index.md` and `log.md`. Code fills numbers (base rates, recent Brier, calibration bins); the model writes short prose on why forecasts missed.
  Models: the free local GGUF model by default (llama.cpp path, zero spend); a paid model only with the owner's OK under the lab budget.
- **Query:** `agent_wiki` = `agent_skills` + a `read_wiki(page)` tool and the `index.md` in context; compare with `agent_memory` (code-built cases)
  and BM25 RAG over the same raw sources.
- **Lint:** deterministic checks (numbers vs code, orphan pages, dead links, stale pages not updated for N days, contradictions flagged when two pages
  state opposite directions for the same driver) plus an optional LLM lint pass that only reports, never edits.
- **Evaluation (prereg `lab/prereg/agent-wiki-r1.md` first):** walk-forward replay on the existing golden sets (power, weather/attention), wiki built
  only from items before each day; arms: agent_skills, agent_memory, agent_wiki, RAG; paired day-block Brier, tokens per question, cost;
  result `lab-agent-wiki-r1.json`, card, explainer. Research question it answers: does a compiled, persistent knowledge layer beat retrieval and
  code-built memory for an LLM forecaster? A negative result is published.

### D2. Project knowledge wiki for Ask the Arena and the site (zero spend by default)

**Priority: P3** (see PART 0).
- Build-time wiki of the project itself from immutable sources (SPEC, explainers, lab cards, result files, DECISIONS): concept pages
  (Brier, calibration, as-of gateway, each forecaster, each experiment), `index.md`, and a public "Knowledge base" section on the site.
- Pages are generated by code templates plus prose written once per revision by the local model, committed, reviewed in the PR (human in the loop),
  and labelled "summary written with an AI model; numbers computed by code" (AI Act Art. 50 marking, Part C rules).
- Ask the Arena (Part C) retrieves wiki pages first (hybrid BM25 + dense over the wiki), falling back to raw docs; answers cite the wiki page and its
  raw source. Everything stays in the browser.
- `make wiki-lint` in `make check`: numbers vs code, dead links, orphans, pages older than their sources (source hash changed since the page was written).

### D3. Docs lint for the repository (cheap, immediate value)

**Priority: P0.5** (see PART 0).
- Apply the lint operation to the agent's own memory files (`PROGRESS.md`, `DECISIONS.md`, `TASKS.md`, `HUMAN_TODO.md`, explainers): stale task
  references, ticked tasks still described as open elsewhere, contradictory statements about the same task id, dead file paths. Deterministic script
  `scripts/docs_lint.py` in `make check` (warn-only first). This directly addresses mistakes seen in this project (stale README counts, stale "waits for the owner" text).

### Not adopted
- Obsidian, qmd and other tooling from the gist (new dependencies; our BM25 and vector store cover search).
- Letting the LLM edit raw sources or the ledger (the gist forbids it too; I2).

### Owner items
- OK in chat if the ingest should use the paid API model instead of the free local model (estimate in the prereg; lab budget left about US$0.88).

### Verification (Part D)
Unit tests: as-of snapshot never contains information after the cut-off (leakage test), numbers in pages equal code values, lint catches seeded
errors, ingest is idempotent (same inputs, same pages), page hashes recorded; prereg before the replay; `make check`; site-e2e for the Knowledge base; CI green.

---

## PART E of the 2026-12-07 handover: agent control plane (harness, orchestration, memory, governed tools), AWS-ready

### Context
The owner shared a post on taking agents from prototype to production on AWS: the model is one piece of a control plane made of
(1) an agent harness with input/output guardrails, auth and human-in-the-loop checkpoints; (2) an orchestration runtime (Amazon Bedrock
AgentCore) for the reasoning loop, state and observability; (3) short-term memory, long-term memory and RAG kept separate; (4) a gateway that
exposes tools through MCP behind an identity-aware, policy-enforced boundary so the model never sees credentials. The thesis: agent engineering
is distributed-systems engineering (decouple reasoning, memory, tool execution; keep it secure, observable, predictable).

### What this project already has (map it before building; do not duplicate)
| Control-plane part | Existing code |
|---|---|
| Harness guardrails | `src/arena/llm/guards.py` (scan, sanitize, PII scrub, EN/DE patterns), SPEC 9.2 answer contract + one repair, tool call limits in `arena.agent.tools.ToolBox`, Bedrock guardrail version (Terraform, T483) |
| Cost and rate control | `arena.llm.budget` (tokens/requests), `arena.llm.spend.SpendLLM` (USD reserve/settle), `arena.llm.retry.RetryOnceLLM` (opt-in) |
| Human in the loop | improvement loop handoff (T497), claim labels (H83), owner approvals in HUMAN_TODO, PR review |
| Orchestration and state | `AgentForecaster` loop, `agent_graph` (LangGraph state machine), committee, Step Functions shadow day (T494) |
| Observability | `arena.llm.tracing` spans (no prompt text), OTLP export (`otlp.py`), LangSmith export (opt-in), LLM observability page |
| Short-term memory | per-question tool trace and context inside one run |
| Long-term memory | `agent_memory` (track record, as-of), Part D `agent_wiki` (planned) |
| RAG | `arena.agent.retrieval` (BM25), `vectorstore.py` |
| Tools via MCP | `src/arena/mcp_server.py` (read-only MCP server: questions, leaderboard, guarded `run_sql`), A2A oracle (`a2a/oracle.py`) |
| Credentials | OIDC to AWS (no stored keys), secrets only in Actions, the model never sees keys |

### E1. Make the control plane explicit and testable (zero spend; highest value)

**Priority: P2.2** (see PART 0).
- `src/arena/agent/control_plane.py`: one documented composition `Harness(Guard(Policy(Tools)), Memory(short, long, rag), Runtime, Telemetry)` built from the
  existing parts; no behaviour change for live forecasters (I8): a test asserts the live `agent` version string and outputs on FakeLLM fixtures are unchanged.
- **Tool gateway with policy:** every agent tool call goes through a `ToolGateway` that checks a declarative policy file (`config/tool_policy.yaml`:
  tool name, allowed arguments schema, rate per question, data scope = as-of time, read-only flag) and records allow/deny with reason in the trace.
  Tools call the MCP server's functions in-process (same code path as `arena mcp`), so the model only ever sees tool names and results, never credentials
  or file paths. Tests: denied argument, over-limit call, write attempt, as-of violation, injection-looking result -> each blocked by code, not by the model.
- **Memory separation:** typed interfaces `SessionMemory` (one question, cleared after), `LongTermMemory` (as-of, versioned, read-only at forecast time), `Knowledge` (RAG/wiki);
  a test that session memory never leaks across questions.
- **Human-in-the-loop checkpoint:** a generic `Checkpoint` that writes a pending item (for example "accept candidate prompt", "publish wiki page") to a review
  file and stops; resuming needs a committed approval file. Used by the improvement loop and Part D wiki publishing.
- **Telemetry:** one span per stage (guard, policy decision, tool, memory read, model call) with OpenTelemetry GenAI attribute names (verify the current
  semantic conventions and date them in SOURCES); an "agent control plane" diagram generated from the code on the stack or AWS page.
- Explainer `docs/explainers/26-agent-control-plane.md` (ten interview questions: tool governance, memory design, why credentials never reach the model, how a denied call is traced).

### E2. AWS deployment arm with Bedrock AgentCore (blocked until Bedrock access works)

**Priority: P3, blocked (H76/H80)** (see PART 0).
- Only after H76/H80 are resolved (the account cannot call Bedrock models today) and after the owner's OK: deploy the same agent as an evaluation arm on
  AgentCore Runtime, with AgentCore Memory for long-term memory and AgentCore Gateway exposing the read-only MCP tools with IAM/OIDC-scoped identity.
- First read the current AgentCore pricing, regions (eu-north-1 or another EU region) and quotas from the official pages; write the expected monthly cost; everything
  inside the US$10 cap, switch `enable_agentcore = false` by default in Terraform, rights added to the bootstrap in one batch (owner re-applies).
- Evaluation: the same golden questions through the local harness and through AgentCore; parity of answers (same model, same prompts), latency, cost per 1,000
  answers, and what AgentCore observability shows. Prereg `lab/prereg/agentcore-r1.md` before any run. If AgentCore is not available in an EU region or
  for this account, record `not_runnable` with the reason (I5) and keep E1 as the result.
- No visitor input reaches AgentCore (Part B/C rules; the cloud Ask stays off).

### Owner items
- Resolve Bedrock access (H76/H80) before E2; OK in chat for the AgentCore run and its cost estimate; bootstrap re-apply for its rights.

### Verification (Part E)
Unit tests for every policy rule and checkpoint (FakeLLM), unchanged live-agent version and outputs, trace contains one decision per tool call,
no secret or path in any prompt (grep test over traced prompts in fixtures), `make check`, CI `terraform` for any E2 Terraform (default off, plan shows no resources).

---

## PART F: value of a forecast in euros. Flagship F1 (P1.1, P1.2, P2.3)

### Question
Does a probabilistic forecast of tomorrow's hourly German day-ahead prices, committed before the auction, lower the cost of running a flexible load?
How much, compared with a naive plan, persistence and perfect foresight?

The honest framing for the decision: a flexibility aggregator or energy trader must commit a schedule or bid before gate closure. That is exactly
the situation our 09:30 UTC lock is in. Consumers on dynamic tariffs see tomorrow's prices after the auction and can plan on them directly, so for them the forecast
matters only for commitments made before the auction (or further ahead). The page says so and claims no consumer savings.

### Facts to verify first (official sources, dated in `docs/SOURCES.md`; never from memory)
- the SDAC gate-closure time;
- whether the day-ahead market moved to a 15-minute resolution (expected since 2025-10-01; verify);
- what SMARD's `hour` series of filter 4169 contains after that change (hourly average or the hourly product). If quarter-hours are the traded
  product, model 96 values, or aggregate to hours and state it;
- the current German VAT rate on electricity;
- EnWG §41a and §14a (context lines only);
- `smard.price_available_at` is the as-of rule. Check that day B's full hourly profile is known at B 09:30 UTC.

### F1a: hourly price-profile model (`power_profile`, new, flag off, evaluation and shadow only)
- **Target:** the 24 (or 96) prices of Berlin day D, with 23/25-hour days on clock changes (reuse `smard.berlin_day_hours`).
- **Quantiles:** 13 quantile levels per hour (`QUANTILES` from `ml_power`), sorted so they never cross.
- **Features, as-of only, through the gateway (I3):**
  - day B's profile;
  - the same weekday one week back;
  - rolling hour-of-day statistics;
  - calendar and holidays;
  - the existing daily-statistic forecasts of `ml_power` for D (they are themselves as-of);
  - SMARD forecast series for load, wind and solar only if their publication time is before lock. Verify; otherwise leave them out.
- **Models:** LightGBM quantile per hour-block or one global model with an hour feature (follow the `ml_power_lgbm` pattern). The `tsfm_own`
  hourly head (A1) enters later as a challenger.
- **Baselines (I7):** persistence (the profile of day B), the same weekday last week, and the climatological profile.
- **Metrics:** pinball loss and CRPS per hour; coverage of the 10 to 90 interval.
- **Data:** the cached SMARD hourly chunks (2018-10 to 2026-11). Split by day: train < validation < test, with the test year last.
  Record the hashes in the prereg.

### F1b: decision layer (`src/arena/decision/`)
- **`schedule.py`** (pure functions, plus the owner's O2 piece):
  - `cheapest_hours(prices, need_kwh, power_kw, window)` → hourly energy plan;
  - `battery_plan(prices, capacity, power, efficiency, cycles)` → charge/discharge plan (a greedy method that is provably optimal for one cycle,
    or a small LP in numpy/scipy if scipy is already pinned; check first, and add a DECISIONS line if it is new);
  - `risk_aware` variant: minimise expected cost over the quantile forecast. Optional: a CVaR variant.
- **Policies compared** (fixed in the prereg):
  - `arrival` (charge as soon as possible, the status quo);
  - `persistence` (plan on day B's prices);
  - `model_median`;
  - `model_risk`;
  - `oracle` (perfect foresight, the upper bound).
- **Scenarios** (illustrative parameters, stated on the page, adjustable in the demo, not claimed to be typical unless sourced):
  - (1) EV 11 kW, 20 kWh, window 00:00 to 07:00 of day D;
  - (2) home battery 10 kWh / 5 kW, one cycle a day, 90% round trip;
  - (3) a heat pump shifting a block of 3 hours within ±3 hours.
  All windows lie inside day D, so no price of D+1 is needed.
- **Cost:** only the spot energy component times (1 + VAT). Fixed tariff parts cancel out in the differences; state this.
- **Headline metrics:**
  - € saved per device per year against `arrival` and against `persistence`;
  - capture ratio = model saving / oracle saving;
  - 95% day-block bootstrap intervals (reuse `day_block_bootstrap` in `src/arena/scoring/stats.py`; add a paired-difference helper for € with
    tests if needed);
  - which policy wins in which months (seasonality slice, reuse `backtest/slices.py`).
- **Pre-registration** `lab/prereg/decision-value-r1.md` before the first run, covering:
  - hypothesis H-DV1: `model_risk` beats `persistence` in € on the test year (interval excludes 0);
  - the policies, the scenarios and their parameters, the split, the metrics and the decision rule;
  - a negative result is published.
- **Outputs:**
  - `arena backtest decision-value`;
  - `evals/results/backtest-decision-value-r1.json` (labelled "backtest" everywhere, I4);
  - card `docs/lab/decision-value-r1.md`;
  - a Lab "Featured 5" row;
  - explainer `docs/explainers/NN-decision-value.md` with ten questions, for example: "why not just use the point forecast?", "why is
    perfect foresight not achievable?", "what does the interval mean?", "what changes for 15-minute products?".

### F1 demo (P1.2): `demos/charging.html`, in the browser, PART B rules
- **Data:** the site build writes the test-year file (per day: the 10/50/90 quantiles per hour and the actual prices; about 0.5 MB; size test).
- **Controls:** the visitor picks a day (or "worst/best/typical day"), then the scenario and its parameters with sliders.
- **Output:** the page draws the forecast band and the actual prices, marks the hours each policy chose, and shows the cost of each policy and
  the yearly totals.
- **JS parity:** the JS scheduler equals the Python scheduler on fixtures (Node test, `make site-ts`).
- **Privacy:** CSP `connect-src 'self'`; no storage; a Playwright no-network test.
- **Labels:** "backtest, illustrative parameters, research, not advice" (S12).
- **Placement:** linked from the home page and the recruiter hero in at most two clicks.

### F1 live shadow (P2.3, flag `decision_shadow`, default off)
- **Daily run:** the morning job computes tomorrow's profile and plans before lock and writes them to a shadow file outside the ledger.
- **Scoring:** after the auction result the plans are scored.
- **Display:** shown as "shadow, not part of the official record" with a running € total and its interval.
- **Owner OK:** a HUMAN_TODO item, because it adds a daily output. The hourly forecasts do not fit the yes/no ledger schema, so no ledger change.

### Done when (F1)
- prereg committed before the run;
- unit tests for the scheduler (optimality against brute force on small cases), leakage tests (no feature after B 09:30 UTC) and clock-change days;
- a tiny offline run in `make check`;
- result file and card from the real backtest, published whatever they show;
- demo parity and no-network tests;
- README, recruiter hero, role card, Industry-mirror row and CV bullets regenerated from the result file;
- CI green.
