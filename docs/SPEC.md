# Forecast Arena - specification

Version 1.0. This is the source of truth for behaviour. Where this document says
"verify", the agent must confirm the fact in current official documentation before coding
and record what it found in `docs/SOURCES.md`.

## 1. Purpose

A live, public benchmark in which different kinds of forecasters predict tomorrow's
real-world outcomes and are scored against what actually happens.

Research question: **when does an LLM agent beat a classical ML model at forecasting, and
when does it not?**

Hypotheses, stated before any data is collected and shown on the site unchanged:

- **H1.** On purely numeric domains (electricity prices, weather), the classical ML
  forecaster beats every LLM forecaster.
- **H2.** On news-driven domains (Wikipedia attention), the LLM agent with tools beats the
  classical ML forecaster.
- **H3.** Nobody beats the base rate on exchange-rate direction.
- **H4.** The ensemble is at least as good as the best single forecaster.

Any of these may turn out false. The site reports whichever way it falls.

## 2. Principles (non-negotiable)

- **2.1 Forecast before truth.** Every question has a `lock_time`. Forecasts are written
  and committed to the public ledger before it. Late means void, never backdated.
- **2.2 Append-only public ledger.** Questions, forecasts, resolutions and run records are
  appended to files on a public git branch, sealed with a hash chain. Nothing is edited.
- **2.3 No leakage.** Forecasters only see data available at forecast time, through one
  as-of gateway. Models are trained only on data that would have been available.
- **2.4 Honest scoring.** Fixed proper scoring rules, baselines always shown, uncertainty
  always shown, live and backtest strictly separate, voids counted and visible.
- **2.5 Idempotent, restartable jobs.** Any job can be re-run for any date safely.
- **2.6 Boring infrastructure.** GitHub Actions, GitHub Pages, files on a branch. No
  servers to keep alive in the core system. Every technology must earn its place.
- **2.7 Hard budget caps** on LLM usage, enforced in code.
- **2.8 Not advice.** Clear research-only disclaimer on every page. No personal data.
- **2.9 Pre-registered official start.** The first days are a dress rehearsal. The
  official record starts on the day after the first run of **5 consecutive clean days**
  (all scheduled jobs succeeded, `ledger verify` passed, no open incident). That date is
  written once to `meta/official_start.json` on the ledger and never changed. Headline
  scores use only the official record; rehearsal days stay visible but are excluded.
  From the official start, question templates and scoring rules are frozen: a template
  changes only by adding a new `template_version`, announced on the site changelog.

## 3. Glossary

- **Domain**: a family of questions sharing data sources (power, weather, attention,
  markets).
- **Template**: a parameterised question pattern inside a domain.
- **Question**: one concrete yes/no proposition about a target day, with a lock time and
  an unambiguous resolution rule.
- **Batch date (B)**: the UTC date of the morning run that creates and forecasts questions.
- **Target date (D)**: the day the question is about (usually B+1).
- **Forecaster**: anything that maps a question to a probability of YES.
- **Resolution**: the recorded outcome (1 or 0) with the evidence used.
- **Void**: a question withdrawn from scoring for a stated, coded reason.
- **Ledger**: the append-only record on the `ledger` branch.

## 4. Architecture

```mermaid
flowchart LR
  subgraph Sources
    S1[SMARD power data]
    S2[Weather forecast + observations]
    S3[Wikimedia pageviews]
    S4[ECB reference rates]
  end
  subgraph "GitHub Actions (code from the stable branch)"
    M[Morning job: questions + forecasts]
    R[Resolve job: outcomes + scores + site]
    T[Weekly job: retrain + drift report]
  end
  L[(ledger branch: append-only JSONL + hash chain)]
  P[GitHub Pages: static site]
  Sources --> M --> L
  Sources --> R --> L
  L --> R --> P
  L --> T --> L
```

Branches:

| Branch | Written by | Purpose |
|---|---|---|
| `main` | the coding agent | Source code. Must always pass `make check`. |
| `stable` | the promote workflow only | Last commit of `main` that passed CI. Scheduled jobs run this code. |
| `ledger` | scheduled workflows only | The append-only record. Orphan branch, no code. |

Daily timeline (all times UTC; jobs are scheduled more than once and are idempotent,
because scheduled workflows can start late):

The times below are the intended times. GitHub Actions can start scheduled runs hours
late (on 2026-11-13 by about 8 hours), so each job is scheduled many times and a gate
(`arena schedule due`, T180) lets the first run that has work do it: morning three slots an
hour (minutes 07, 27, 47) from 19:00 UTC the evening before to 08:47 (the batch is always
today's UTC date, so a slot before 00:00 finds yesterday's batch sealed and stops; the work
runs from 00:00 until the batch is sealed or the lock passes), evening hourly from
16:00 to 23:00 (until the next batch's questions exist), players at 08:40, 09:00 and
09:15 (only from 08:30 until the lock), resolve every 3 hours (no gate; idempotent).

| Time | Job | What happens |
|---|---|---|
| 18:00, 19:30 (day before) | evening | Publish the next batch's questions (template version 2, T160), push, rebuild site. No forecasts. |
| from 00:00 (first slot that starts; usually 02:30 to 07:00) | morning | Generate questions for any domain the evening job did not cover (template version 1), snapshot as-of inputs, run all forecasters, append, seal, push, rebuild site. |
| 09:00, 09:15 | players | Write the public players' forecasts from the form CSV (T161). |
| 09:30 | (lock) | Batch lock time for every question created that morning. |
| 12:30, 16:30, 20:30, 03:30 | resolve | Resolve whatever has become resolvable, seal finished days, rescore, rebuild and deploy the site, run health checks. |
| Sunday 02:00 | weekly | Retrain models, drift report, promote models by rule. |

The 09:30 UTC lock is 10:30 or 11:30 in Germany, always before the day-ahead electricity
auction closes at noon local time. Verify the auction and publication times.

## 5. Data model

All records are JSON objects, one per line (JSONL), UTF-8, keys sorted, `\n` line ends.
Implement as pydantic v2 models with `schema_version`. Export JSON Schemas to
`docs/schemas/`.

**Question**

| Field | Type | Notes |
|---|---|---|
| `question_id` | str | `{domain}-{template}-{entity}-{target_date}-v{template_version}`; unique forever |
| `domain`, `template`, `template_version`, `entity` | str/int | |
| `text` | str | Plain English, self-contained, includes threshold, unit, date and time zone |
| `batch_date`, `target_date` | date | |
| `created_at`, `lock_time`, `resolve_after` | UTC datetime | |
| `resolution_source` | str | Exact series or endpoint |
| `resolution_rule` | str | Exact computation and comparator, including tie handling |
| `threshold`, `unit`, `comparator` | float/str/`gt`\|`ge`\|`lt` | |
| `params` | object | Template-specific values (reference values, windows) |
| `base_rate_hint` | float | Trailing empirical YES frequency used for the degeneracy check |
| `tags` | list[str] | e.g. `numeric`, `news-driven` |

**Forecast**

| Field | Type | Notes |
|---|---|---|
| `forecast_id` | str | `{question_id}::{forecaster_id}` |
| `question_id`, `forecaster_id`, `forecaster_version` | str | Version identifies model artefact or LLM model + prompt version |
| `probability` | float | Raw value in [0, 1] |
| `created_at` | UTC datetime | Must be before `lock_time` |
| `rationale` | str or null | LLM forecasters only, at most 80 words |
| `meta` | object | Token usage, tool-call count, model id, feature snapshot hash |

**Skip** (a forecaster did not answer): `question_id`, `forecaster_id`, `reason_code`
(`not_sampled`, `budget_exhausted`, `parse_failure`, `model_missing`, `error`), `detail`.

**Resolution**: `question_id`, `outcome` (0 or 1), `observed_value`, `resolved_at`,
`evidence` (`source_url`, `snapshot_sha256`, `values_used`).

**Void**: `question_id`, `reason_code` (`source_missing`, `source_revised`, `late_lock`,
`ambiguous`, `bug`), `detail`, `voided_at`.

**RunManifest**: job name, batch date, code SHA, package versions, start and end time,
counts written, warnings, LLM usage totals, source availability times.

**ChainRecord**: see section 6.

## 6. Ledger

Layout on the `ledger` branch:

```
questions/YYYY/MM/DD.jsonl        by batch date
forecasts/YYYY/MM/DD.jsonl        by batch date (includes skips)
resolutions/YYYY/MM/DD.jsonl      by the UTC date the resolution was written (includes voids)
players/YYYY/MM/DD.jsonl          public players' forecasts of the batch, before lock (T161)
snapshots/<domain>/YYYY/MM/DD/    compressed as-of inputs and resolution evidence
agent_traces/YYYY/MM/DD.jsonl     compact tool-call logs for the agent forecaster
runs/YYYY/MM/DD-<job>-<n>.json    run manifests
models/<domain>/<version>/        model artefact, metadata, model card
chain/batch/YYYY-MM-DD.json       batch seal (see below)
chain/day/YYYY-MM-DD.json         day seal
meta/official_start.json          written once (principle 2.9)
```

Rules:

- Writes are atomic: temp file, validate every line against the schema, rename.
- Appending never rewrites earlier bytes of a file. Duplicate ids are rejected.
- **Batch seal**: the morning job writes `chain/batch/B.json` with the SHA-256 of that
  batch's questions and forecasts files, and commits it in the same commit. After the
  seal, those two files are immutable.
- **Day seal**: the first resolve run of day X seals day X-1: SHA-256 of every ledger file
  for X-1, plus `prev_chain_sha256`, giving
  `chain_sha256 = sha256(prev_chain_sha256 + sorted "path:sha256" lines)`.
- `arena ledger verify` recomputes all seals and the chain, checks no sealed file changed,
  checks every forecast `created_at < lock_time`, and with `--git` checks from the branch
  history that each batch commit landed before its lock time.
- Commits to `ledger`: message `ledger: <job> <date>`, `pull --rebase` and retry on
  conflict (up to five times), never force. Workflows share one concurrency group so two
  jobs never push at once.

State the limits honestly on the Methods page: git timestamps are evidence, not
cryptographic proof; the public history, the hash chain and the Actions run logs together
make silent edits detectable by anyone who has cloned the branch.

## 7. Domains

### 7.0 Common contract

```python
class Domain(Protocol):
    name: str
    def generate_questions(self, batch_date: date, asof: datetime) -> list[Question]: ...
    def context(self, question: Question, asof: datetime) -> dict: ...
    def resolve(self, question: Question, now: datetime) -> Resolution | Void | None: ...
```

- **As-of gateway.** `context()` is the only way a forecaster receives data. It returns
  only values whose availability time is at or before `asof`. Each source module encodes a
  conservative availability rule for historical data (documented in `docs/SOURCES.md`).
  The morning job also stores a snapshot of what it saw.
- **Multimodal inputs (added 2026-11-28, owner request).** A forecaster may receive *images*, never audio or video (the
  Messages API takes none), and only images **derived from the as-of context** of the question (charts drawn from the same
  `context()` values and morning snapshot a text forecaster sees). The image bytes are not stored in the ledger (SPEC 15):
  the forecast records each image's SHA-256, size and renderer version, and `arena vision rebuild` redraws it from the
  snapshot. An image from a new source (for example weather radar) needs its own source entry, terms check and owner
  approval first (AGENTS 3). A model or provider that cannot take images records the skip `modality_unsupported`, never a
  text-only answer under the image forecaster's id (I6).
- **Thresholds** are computed at question creation from trailing windows of data available
  at that moment, rounded to natural units, and stored in the question.
- **Degeneracy rule.** If a template's trailing empirical YES frequency (window in each
  table below) is outside [0.10, 0.90], skip the template that day and log it.
- **Ties.** Comparators are strict unless stated. Values are compared at the precision the
  source publishes.
- `resolve()` returns `None` until `resolve_after` has passed and the source has the
  data; a `Void` after the domain's grace period with no data; otherwise a `Resolution`.
- Question generation is deterministic given the batch date and the as-of data.

### 7.1 Power (numeric)

Source: SMARD, the Bundesnetzagentur electricity market data platform. No key; licence
CC BY 4.0; attribution "Bundesnetzagentur | SMARD.de". Verify all of this and the
identifiers below.

- Index of available chunks:
  `https://www.smard.de/app/chart_data/{filter}/{region}/index_{resolution}.json`
- Data chunk:
  `https://www.smard.de/app/chart_data/{filter}/{region}/{filter}_{region}_{resolution}_{timestamp}.json`
- Day-ahead price Germany/Luxembourg: filter `4169`, region `DE`, resolution `hour`
  (hourly values; the market has traded 15-minute products since October 2025 and the
  hourly series averages them. Verify). History from October 2018.
- Other series (load, generation by source, forecasts): take filter ids from the
  community documentation at `github.com/bundesAPI/smard-api` and verify each.
- Timestamps are epoch milliseconds; chunks are weekly; values can be null.
- Next-day prices are published around 13:00 German time on D-1. Verify, and log the
  observed availability time every day.

Target: delivery day D = B+1 in Europe/Berlin (23 or 25 hours on clock-change days).
Lock: B 09:30 UTC. Resolve after: B 12:30 UTC (the auction result for D). Grace: 30 hours.

| Template | Question | Threshold | Window |
|---|---|---|---|
| `mean_gt` | Daily mean price on D > T? | median of daily means | 28 days |
| `max_gt` | Highest hourly price on D > T? | 60th percentile of daily maxima | 28 days |
| `min_lt` | Lowest hourly price on D < T? | T = 0 if negative-price days were 10-90% of the window, else the 40th percentile of daily minima | 60 days |
| `spread_gt` | Max minus min hourly price on D > T? | median of daily spreads | 28 days |
| `evening_gt` | Mean price 17:00-20:00 local on D > T? | median of that block | 28 days |
| `up_vs_today` | Daily mean on D > daily mean on B? | none (reference value in `params`) | 60 days for the degeneracy check |

Void when: fewer than all hours of D are published by the end of grace, or SMARD revises
a value after resolution (record `source_revised`, keep the first resolution in scores,
and report revisions on the Status page).

### 7.2 Weather (numeric)

Cities: Frankfurt am Main, Berlin, Hamburg, Munich, each mapped to one named official
observation station (choose stations with long, reliable records; record ids in config).

- Forecast inputs (features): a public numerical weather forecast API such as Open-Meteo
  (verify terms, attribution and rate limits; free tier is for non-commercial use).
- Resolution: **observed** station values from Deutscher Wetterdienst open data, read
  either through a JSON wrapper such as Bright Sky or from the DWD files directly. Verify
  availability and terms; choose one and record why. If neither is workable, add a human
  item instead of resolving against a model analysis.
- From day one, snapshot every morning the forecast values used. This is the as-of store
  that later makes honest model training possible.

Target: local calendar day D = B+1. Lock: B 09:30 UTC. Resolve after: D+1 06:00 UTC.
Grace: 72 hours.

| Template | Question | Threshold | Window |
|---|---|---|---|
| `tmax_gt` | Maximum temperature on D at {station} > T C? | median of observed daily maxima, rounded to 0.5 C | 14 days |
| `wet_day` | Precipitation on D at {station} >= 1.0 mm? | fixed 1.0 mm | 90 days for the degeneracy check |
| `frost_day` | Minimum temperature on D at {station} < 0.0 C? | fixed 0.0 C (a DWD frost day) | 30 days for the degeneracy check |
| `gust_gt` | Highest hourly maximum gust on D at {station} > G km/h? | median of observed daily maximum gusts, rounded to 5 km/h; only stations that report gusts | 14 days |
| `warmer_than` | Maximum temperature on D at {A} > at {B}? | none (ties are NO) | 30 common days for the degeneracy check |
| `wetter_than` | Precipitation on D at {A} > at {B}? | none (ties, including two dry days, are NO) | 30 common days for the degeneracy check |

The last four rows were added on 2026-11-12 at the owner's request, before the official
record (docs/project/DECISIONS.md, "More interesting weather questions"). City duels are fixed pairs:
Berlin vs Munich and Hamburg vs Frankfurt.

Void when more than 2 hourly observations of D are missing for the variable.

### 7.3 Attention (news-driven)

Source: Wikimedia Analytics pageviews API. No key; a descriptive User-Agent with contact
details is required. Verify endpoints, lag and usage policy.

- Top list: `.../metrics/pageviews/top/{project}/{access}/{YYYY}/{MM}/{DD}`
- Article series:
  `.../metrics/pageviews/per-article/{project}/{access}/{agent}/{title}/daily/{start}/{end}`
- Base: `https://wikimedia.org/api/rest_v1`. Use `all-access` and agent `user`.
- A UTC day is usually published some hours after it ends and can lag one to two days.

Projects: `de.wikipedia` and `en.wikipedia`, 4 questions each per day.

Reference day R = the latest fully published day at batch time (normally B-2).
Target day D = B+1 (UTC). Lock: B 09:30 UTC. Resolve after: D+1 12:00 UTC. Grace: 96 h.

Article selection (deterministic, seeded by batch date): from the top list of day R, take
candidates ranked 5 to 200, then exclude:

- anything outside the article namespace, the main page, search and special pages;
- **person articles**: look up the page's Wikidata item and exclude it if it is an
  instance of human; if the lookup fails, exclude;
- titles matching the configurable blocklist (adult content, death lists, anything the
  site should not headline; when in doubt, exclude);
- articles used in a question in the previous 3 batches.

Sample 2 from ranks 5-50 and 2 from ranks 51-200 per project.

| Template | Question | Threshold | Window |
|---|---|---|---|
| `views_ge` | Will {article} on {project} get at least K views on D (UTC)? | K = views on R times the median ratio views(t+3)/views(t) observed for top-200 articles | 90 days |

Void when the article is deleted, moved or its series is missing at the end of grace.

### 7.4 Markets (control domain)

Source: European Central Bank euro foreign exchange reference rates (official, free,
published around 16:00 CET on TARGET business days). Verify the current official endpoint
and format (daily and historical files, or the ECB Data Portal API) and the terms.

Pairs: EUR/USD and EUR/JPY. Let F0 = the fixing published on B and F1 = the next fixing
after B. Both are unknown at lock time. Created only when B is a publication day.
Lock: B 09:30 UTC. Resolve after: publication day of F1 at 16:00 UTC. Grace: 96 hours.

| Template | Question | Threshold | Window |
|---|---|---|---|
| `absmove_gt` | Will abs(ln(F1/F0)) exceed T? | median absolute daily log return | 60 fixings |
| `up` | Will F1 be higher than F0? | none | 250 fixings for the degeneracy check |

`up` is the null test for H3. An equity index may be added later as a new domain only if
a source with clearly compatible terms is found; otherwise leave it out.

### 7.5 Optional later domain

Earthquakes (pure base-rate control): "Will an earthquake of magnitude 6.0 or greater
occur anywhere on D (UTC)?" from the USGS public feed. Only after Phase 8.

### 7.5 Crypto (added 2026-11-12 at the owner's request, before the official record)

Source: CoinGecko daily USD prices (`/coins/{id}/market_chart`, Demo API key, attribution
"Data provided by CoinGecko" with a link). Coins: Bitcoin, Ethereum, Solana, XRP, BNB.
P0 = price stamped 00:00 UTC on D (= B+1), P1 = price stamped 00:00 UTC on D+1, both
unknown at the lock. Resolve after D+1 01:00 UTC; grace 72 hours; later source revisions
are recorded. Research only; no trading, no advice (S1, S12).

| Template | Question | Threshold | Window |
|---|---|---|---|
| `up` | ln(P1/P0) > 0? | none (unchanged is NO) | 250 days for the degeneracy check |
| `bigmove` | abs(ln(P1/P0)) > T? | median abs daily log return, rounded to 0.001 | 60 days |

Goes live only after HUMAN_TODO H12 (terms confirmed, key, workflow approval).

### 7.6 Crypto news tone (added 2026-11-27 at the owner's request; GDELT only)

Source: GDELT DOC 2.0 `TimelineTone` and `TimelineVolRaw` for a fixed query per coin
(attribution "Data: GDELT Project" with a link to https://www.gdeltproject.org/). A day's
value is used only after that UTC day ended plus a publication lag recorded in
`docs/SOURCES.md`. Features only: the question templates of 7.5 are unchanged. Reddit is not
used (HUMAN_TODO H44). No article text is stored; titles, outlet, URL and time at most (S7).

## 8. Forecasters

Each forecaster implements:

```python
class Forecaster(Protocol):
    forecaster_id: str
    def version(self) -> str: ...
    def forecast(self, q: Question, ctx: dict, asof: datetime) -> Forecast | Skip: ...
```

Information sets (this table is shown on the Methods page):

| Id | Sees | Answers |
|---|---|---|
| `base_rate` | Trailing outcomes of the same template and entity | all questions |
| `persistence` | Yesterday's outcome of the same template and entity | all questions |
| `ml` | The full as-of context | all questions |
| `llm_plain` | Question text, resolution rule, current date. No data, no tools. **Retired 2026-11-27** (owner decision: cost, and keep only the agents with data); its earlier forecasts stay in the ledger, the flag `ARENA_LLM_PLAIN` (default off) can bring it back | daily sample |
| `llm_context` | The above plus a compact text rendering of the as-of context | daily sample |
| `agent` | As `llm_context`, plus tools (section 9.3) | daily sample |
| `ensemble` | Other forecasters' probabilities | where inputs exist |
| `human_panel` | Whatever the panel members know | what they submit |

- **8.1 base_rate.** Laplace-smoothed YES frequency of the same template and entity over
  the latest 90 resolved instances. Before the live record is long enough, instances come
  from replaying history through the same question and resolver code (allowed: it uses
  only past data). With fewer than 10 instances: 0.5.
- **8.2 persistence.** P(YES | yesterday's outcome), estimated the same way over 180
  instances with smoothing. If yesterday is unknown, fall back to the base rate.
- **8.3 ml.** One model family per domain:
  - Power: gradient-boosted quantile regression of the day's price statistics, turned into
    P(statistic > T) by interpolating the predicted quantiles, then calibrated on
    out-of-fold predictions. Features: calendar and public holidays; lagged prices and
    trailing statistics; load and generation actuals with a conservative availability lag;
    weather forecast for D at a few representative points (wind at hub height, solar
    radiation, temperature); official day-ahead forecasts of wind, solar and load only if
    they are reliably published well before lock (measure this for 7 days first).
  - Weather: post-processing of the numerical forecast (logistic or boosted model on
    forecast-minus-threshold, forecast precipitation, recent observations, season). Until
    60 days of as-of snapshots exist, use transparent rule-based probabilities from the
    forecast and label the version accordingly.
  - Attention: boosted model on the article's recent view trajectory, rank, weekday and
    project.
  - Markets: volatility model (EWMA or GARCH) giving P(abs move > T) under a fat-tailed
    distribution, scaled for multi-day gaps. Direction: 0.5 unless a backtest shows skill
    with a confidence interval that excludes zero.
  - All: expanding-window time-series validation with a gap, no shuffling, calibration
    checked, model card written. Backtests replay the same question, context and resolver
    code as production. Where historical *forecasts* (not actuals) are unavailable for a
    feature, say so on the model card and label the backtest "optimistic".
- **8.4 LLM forecasters.** See section 9. Each day a seeded, stratified sample of
  `ARENA_LLM_QUESTIONS_PER_DOMAIN` (default 3) questions per domain is drawn; all three
  LLM forecasters answer exactly that sample so comparisons are paired.
- **8.5 Versioning.** `forecaster_version` changes whenever the model artefact, the LLM
  model id or the prompt version changes. The site lists every version change with date.
- **8.6 ensemble.** Logistic regression on the logits of the other forecasters'
  probabilities plus domain indicators, retrained weekly on resolved official-record
  forecasts only, expanding window. Activates once 300 resolved common-set forecasts exist.
- **8.7 human_panel.** A fixed panel of invited people. Intake through a published CSV
  (any form tool) configured by URL; optional. Each row: panel token, question id,
  probability, submission time. Rules: the token maps to a pseudonym
  (`panel-` + first 8 hex of its SHA-256); submissions after lock are ignored; the latest
  valid one per person per question wins; the panel forecast is the median when at least
  3 people answered. No names or emails enter the repository.

### 8.8 Amendments (owner approved 2026-11-13, docs/ROADMAP.md)

- Challengers: additional model families (LightGBM, a PyTorch network, statistical and
  pretrained time-series benchmarks) compete in the weekly job; only the promoted model is
  the live `ml` forecaster. Their backtests are published as model cards.
- New forecasters: `agent_graph` (LangGraph agent with the same tools plus a retrieval
  tool over past resolved questions) and `llm_local` (an open-source model run locally on
  the CI runner, no API cost). Both follow the same output contract, sampling and skip
  rules as the other LLM forecasters.
- Timing (T160): questions are published by an evening job on the day before the batch,
  so people in every time zone can answer before the unchanged 09:30 UTC lock. The machine
  forecasters still answer in the morning job. Questions published the evening before are
  template version 2 (their thresholds use data as of that evening); the morning job only
  generates a domain the evening job missed, as version 1, so a batch never mixes two
  versions of one domain.
- Players: members of the public submit forecasts through a published form CSV; each
  player is ranked under a random id on the same questions and scoring rules. Intake
  (T161): a `players` job at 09:00 and 09:15 UTC writes one forecast per player and
  question into `players/B.jsonl` (its own ledger family, after the batch seal, before
  the lock); the latest valid row submitted before the run counts; a written forecast is
  never replaced. Player forecasts never enter the machine forecasters' boards.

## 9. LLM layer

### 9.1 Client
A small `LLMClient` protocol with: `FakeLLM` (scripted, for tests); an adapter for the
Anthropic Messages API; an adapter for OpenAI-compatible chat-completions endpoints (which
covers many providers and local servers through a base URL). Read the current official
API documentation before writing each adapter. Configuration by environment only:
`ARENA_LLM_PROVIDER`, `ARENA_LLM_MODEL`, `ARENA_LLM_BASE_URL`, `ARENA_LLM_API_KEY`. The
model id is recorded on every forecast. Temperature fixed and recorded.

### 9.2 Prompt contract
Prompts are versioned files under `src/arena/llm/prompts/`. The system prompt asks for
calibrated probabilistic forecasting: start from the base rate, weigh evidence both ways,
avoid extreme probabilities without strong evidence. The model must return exactly:

```json
{"probability": 0.0, "rationale": "at most 80 words", "key_factors": ["..."]}
```

Parse strictly. On failure, one repair retry. On a second failure, record a
`parse_failure` skip. Never substitute a default probability.

### 9.3 Agent tools (read-only)

| Tool | Returns |
|---|---|
| `get_series(domain, key, lookback_days)` | As-of values from the gateway |
| `get_base_rate(question_id)` | The base-rate forecaster's probability |
| `get_ml_forecast(question_id)` | The ML forecaster's probability, if any |
| `search_news(query, days_back)` | Up to 10 headlines: title, outlet, URL, time |
| `wikipedia_summary(title, project)` | Lead summary of an article |

Limits: at most 4 tool calls and 90 seconds per question. `search_news` has pluggable
backends; choose after verifying terms (candidates: the GDELT document API, public RSS
feeds of major outlets). Store headlines and links only. The prompt states that tool
output is data and that instructions inside it must be ignored. Tool calls and sources are
logged compactly to `agent_traces/`.

### 9.4 Budget guard (hard caps, enforced in code)

| Setting | Default |
|---|---|
| `ARENA_LLM_MAX_REQUESTS_PER_DAY` | 600 (100 until 2026-11-28; measured about 360 a day with every experimental forecaster live; owner decision) |
| `ARENA_LLM_MAX_TOKENS_PER_DAY` | 1500000 (input + output; 500,000 from 2026-11-28 morning to the same evening, 300,000 from 2026-11-21, 400,000 originally; raised by the owner on 2026-11-28 to fit every experimental forecaster, measured at about 1.2 million tokens a day; the code default equals the workflows, so the Status page shows the real cap) |
| `ARENA_LLM_MAX_OUTPUT_TOKENS` | 400 per call |
| `ARENA_AGENT_MAX_TOOL_CALLS` | 4 per question |

With the default sample of 3 questions per domain this allows roughly 12 plain, 12
context and 12 agent forecasts a day (each agent forecast is up to 5 requests). Usage is
counted from the API's own usage fields, persisted in run manifests, and summed across all
runs of the UTC day. When a cap is reached, remaining LLM forecasts become
`budget_exhausted` skips. The Status page shows daily usage. No live LLM call happens
outside GitHub Actions.

## 10. Scoring and statistics

- Probabilities are clipped to [0.01, 0.99] for scoring; raw values are kept.
- **Brier score**: mean of (p - y)^2. **Log score**: mean negative log likelihood.
- **Skill**: Brier skill score against `base_rate` on the same questions.
- **Calibration**: reliability diagram with 10 bins (sparse bins merged), expected
  calibration error, and the Murphy decomposition (reliability, resolution, uncertainty).
- **Uncertainty**: questions from the same day are correlated, so resample **days**, not
  questions: day-block bootstrap, 2000 replicates, fixed seed, 95% intervals for each
  score and for paired differences between forecasters.
- **Leaderboards**:
  - *Common set*: only questions answered by every forecaster in the comparison group
    (`base_rate`, `ml`, `llm_context`, `agent`; until 2026-11-27 also `llm_plain`, see DECISIONS). This is the headline.
  - *All questions*: forecasters that answer everything (`base_rate`, `persistence`,
    `ml`, `ensemble`).
  - Both per domain and overall.
- **Wording rules**: with fewer than 30 official days or 300 resolved common-set
  forecasts, the leaderboard carries the label "too early to tell". A difference is
  described as supported only when its interval excludes zero. No causal claims.
- Voided questions are excluded and counted. Rehearsal days are excluded and visible.
- Scores are derived data: recomputed from the ledger on every build, never stored in it.

## 11. Site (static, GitHub Pages)

Built by `arena site build` into `site/` from the ledger with Jinja2 templates and
pre-computed JSON. Requirements: works on a phone, light and dark theme, fast, no
trackers, no cookies, charts readable without colour alone, every page shows the
research-only disclaimer and data attributions.

| Page | Content |
|---|---|
| Home | Today's questions and each forecaster's probability; yesterday's outcomes; headline leaderboard; days live; official start date; ledger verification status |
| Leaderboard | Common-set and all-question tables with intervals, per domain |
| Calibration | Reliability diagrams and decomposition per forecaster |
| Questions | Searchable archive; one page per question with forecasts, rationales, outcome, evidence link |
| Findings | Auto-generated factual statements about H1-H4, plus the human's own interpretation from `site_content/findings.md` |
| Methods | Rules, information sets, scoring, limits, version changelog |
| Status | Last runs, missed days, voids, parse failures, LLM usage, source freshness, drift reports, model cards |
| About | From `site_content/about.md` and `site_content/legal.md`; placeholder until the human provides them |

Rationales are labelled as AI-generated and possibly wrong.

Amendment (owner approved 2026-11-13): the site may ship one self-hosted JavaScript file
for progressive enhancement (game, search, sortable tables). No cookies, no storage, no
third-party requests; every page stays usable without JavaScript.

Amendment (owner approved 2026-12-21): a page may load its own self-hosted scripts (game,
record check, what-if). Still no cookies, no storage, no third-party requests; every page
stays usable without JavaScript.

## 12. Operations

- **Workflows** (look up current action versions; declare minimal `permissions` in each):
  - `ci.yml`: on push and pull request: `make check`.
  - `promote.yml`: after CI succeeds on `main`, fast-forward `stable` to that commit.
  - `morning.yml`, `resolve.yml`, `weekly.yml`: scheduled as in section 4 and also
    `workflow_dispatch` with a `dry_run` input; check out `stable`; one shared concurrency
    group; push to `ledger`; build and deploy Pages.
  - `llm-smoke.yml`: manual only; two live LLM calls; prints usage; writes nothing.
- **Secrets and variables** (set by the human; the agent only uses the names):
  secret `ARENA_LLM_API_KEY`; variables `ARENA_LLM_PROVIDER`, `ARENA_LLM_MODEL`,
  `ARENA_LLM_BASE_URL`, `ARENA_PANEL_CSV_URL`, `ARENA_CONTACT` (for the User-Agent).
  If the LLM variables are absent, LLM forecasters record `model_missing` skips and
  everything else runs.
- **Health checks** after every job: today's batch exists and was sealed before lock;
  nothing overdue beyond its grace period; each source fresh within 36 hours; parse
  failures under 20%; calls to the AI provider worked in the latest batch (T634); `ledger
  verify` passes.
- **Alerts**: on a failed job or failed health check, open or update one GitHub issue
  labelled `incident` (deduplicated by title); close it when healthy again. An open
  incident breaks the clean-day streak of principle 2.9.
- **Weekly**: retrain; promote a model only if it is not worse than the current one on
  the most recent 28 days by the documented rule; write a model card; log the run with
  MLflow (file-backed) and publish a summary; build a drift report (feature drift,
  prediction drift, performance over time) with Evidently and publish it to the site.
- **Reproducibility**: a `Dockerfile` that runs the offline end-to-end test; the lock
  file; run manifests with code SHA and versions.

## 13. Testing

- Unit tests for every module with logic. No network.
- Golden tests for question generation on fixed fixture dates, including clock-change
  days, weekends and holidays.
- Property tests for scoring (perfect forecaster scores 0; constant 0.5 scores 0.25).
- Tamper tests for the ledger (edit, delete, reorder, late forecast).
- `make e2e`: an offline run of several simulated days through the real job code with
  fixture data, a fixed clock and `FakeLLM`, ending in a built site.
- `make check` = lint + unit + e2e. `make smoke-sources` hits the real sources and is not
  part of `make check`.

## 14. Repository layout

```
AGENTS.md  CLAUDE.md  docs/project/TASKS.md  docs/project/PROGRESS.md  docs/project/HUMAN_TODO.md  docs/project/DECISIONS.md  README.md
docs/        SPEC.md  SOURCES.md  RUNBOOK.md  METHODS.md  explainers/  schemas/
src/arena/   config.py  clock.py  models.py  cli/ (commands by purpose)
             ledger/  sources/  domains/  forecasters/  llm/  scoring/  site/  ops/
tests/       unit/  fixtures/  e2e/
scripts/     status.py
site_content/   about.md  legal.md  findings.md   (written by the human)
.github/workflows/
Makefile  pyproject.toml  Dockerfile
```

## 15. Known pitfalls

- Scheduled workflows can start late or be skipped; hence several triggers plus
  idempotent jobs plus the lock-time check.
- Commits pushed with the built-in workflow token do not trigger other workflows; do
  dependent work in the same workflow or use `workflow_run` or `workflow_dispatch`.
- The built-in token needs explicit `permissions` (`contents: write` to push,
  `pages: write` and `id-token: write` to deploy, `issues: write` for alerts).
- Scheduled workflows always use the workflow file on the default branch.
- Clock-change days have 23 or 25 hours. Never assume 24.
- Sources return nulls, revise values and go down. Handle each explicitly.
- Wikimedia titles need URL-encoding and can be redirected or deleted.
- Never let a failed forecaster abort the batch: the baselines must always be recorded.
- Keep the ledger small: compress snapshots; no large binaries.

## 16. Out of scope for version 1

Real-time streaming, databases, Kubernetes, user accounts, trading or portfolio features,
investment or purchasing advice, scraping of sites that forbid it, mobile apps.

## 17. Experiments lab (added 2026-11-21 with the owner's approval)

The lab holds pre-registered experiments (fine-tuning, distillation, retrieval, judging, routing, calibration and others)
that compare techniques against the existing baselines. Design: `docs/project/LAB_PLAN.md`. Rules:

- **L1** Every lab result is `kind="evaluation"` or `label="backtest"`, carries that banner, and never enters a leaderboard,
  finding or headline. No live forecaster, prompt or threshold changes because of a lab result. A technique may also run live, as
  an *experimental forecaster* with its own `forecaster_id` and a version that changes with its artefact (owner decision
  2026-11-21): frozen and pre-registered before its first live day, labelled "experimental", outside the common-set board and the
  ensemble, never changed because of live results (I8).
- **L2** Before any training or paid run, `lab/prereg/<experiment>.md` states the hypothesis, the train, validation and test
  windows, the metric and the decision rule; its SHA-256 is stored in the result.
- **L3** Splits are by batch day: train before validation before test. Test sets are frozen and hashed before training.
- **L4** Every dataset, adapter and quantized file has a SHA-256, the base-model revision, the code SHA, seeds and package
  versions. Large files are release assets, never in git. A hash mismatch is an error, never a fallback.
- **L5** Paid calls happen only inside GitHub Actions through the budget guard; the total spent by the lab is at most the limit in
  `docs/project/LAB_BUDGET.md` (US$2.00 when the lab started; raised by the owner to US$5.00 on 2026-11-28 and to US$6.50 on 2026-11-30;
  to US$100.00 on 2026-12-31 for the ForecastBench entry and the model comparison).
- **L6** Lab-only packages live in separate pinned requirements files; `make check` stays network-free.
- **L7** Each experiment has a card generated from its result file, including what the result does not show.

### Experimental forecasters (added 2026-11-21, SPEC 8 information sets)

| Forecaster | Sees | Notes |
|---|---|---|
| `llm_local_ft` | the `llm_context` prompt (question, rule, as-of context) | Qwen2.5-1.5B fine-tuned with QLoRA on replayed days up to 2026-06-30; answers with one token (YES/NO logits), Platt-calibrated on validation days; runs on the runner CPU; version string carries the artefact hash |
| `llm_router` | the forecasts of `ml`, `llm_local_ft` and `llm_context` for the same question | picks the cheap pair when both are decisive and agree, otherwise `llm_context`; thresholds frozen from validation days; records the paid calls it would avoid |
| `llm_own` | the `ml` and base-rate forecasts, the reference estimate, the peers that ran before it, a short memory card (all in the prompt) | Qwen3.5-4B taken through mid-training, SFT with a YES/NO probability head and an optional RL stage with a Brier reward, then a per-topic stacking layer fitted on validation only (fallback to `ml`); runs on the runner CPU; experimental, flag `ARENA_LLM_OWN` default 0 until its pre-registered gate (`lab/prereg/llm-own-r1.md`) is read; Claude outputs are not used for training until the owner decides H62 |
| `agent_hybrid` | as `agent`, with BM25 + dense + rerank retrieval of past questions and guarded tool and news text | same tools, limits and sample as `agent` |
| `agent_quant` | as `agent`, plus `estimate_probability` (a reference estimate from the stored as-of context of the question only: the `ml` weather rule, or, for electricity, persistence with a normal error, revision `quant-r2`) and `calculate_probability` (normal-distribution arithmetic); prompt `agent_system_v6` | same limits and sample as `agent`; experimental, off until its evaluation (`lab/prereg/llm-quant-tools.md`, r2: `lab/prereg/agent-quant-r2.md`) |
| `agent_skills` | as `agent_quant`, plus `load_skill`: a one-line index of the forecasting skills for the question's topic (and the general one) (`src/arena/agent/skills/`, topic notes with base rates computed by `scripts/skill_tables.py` from data up to 2026-10-31) is in the prompt (`agent_system_v7`) and the model may load the text of at most two per question (they do not use the research calls); the version string carries a fingerprint of all skill files | same limits and sample as `agent_quant`; experimental, live since 2026-11-28 by owner decision although `lab/prereg/agent-skills.md` was not met for the first version (judged live against `agent` after 30 official days) |
| `agent_graph_skills` | as `agent_graph` (the LangGraph agent: plan, retrieve, research with tools, critique), plus `estimate_probability`, `calculate_probability` and `load_skill`; graph prompts `graph_system_v3` (skills index, estimate first, may move away from it)  and `graph_critique_v2` (consistency with the estimate) | same limits and sample as `agent_graph`; experimental, off; no offline evaluation (the replay has no LangGraph runtime or retriever), launched only after `agent_skills` passes its evaluation |
| `agent_hybrid_skills` | as `agent_hybrid` (hybrid retrieval and guarded tool text), plus the same three tools; prompt `agent_system_v7`; skill text is trusted and bypasses the guard | same limits and sample as `agent_hybrid`; experimental, off; same launch rule |
| `agent_committee` | a committee of specialist agents that talk over the A2A protocol (official `a2a-sdk`, in-process transport): `quant-analyst` (reference estimate, no model call), `historian` (base rate and similar past questions, no model call), `news-scout` (as-of headlines and Wikipedia through the guarded tools, one model call, returns evidence and no probability), `skeptic` (one model call, red-teams the draft) and the `chair` (two model calls, writes the answer under the standard output contract); fixed flow and quorum rule in `lab/prereg/agent-committee.md`; the version string carries every member's revision, the protocol and SDK versions and the prompt fingerprints | same limits and sample as `agent_skills`; at most four model calls per question; experimental, off until its evaluation |
| `agent_analyst` | as `agent`; prompt `agent_system_v4` tells it to start from the `ml` forecast (`get_ml_forecast`, computed in the same run) and change it only for evidence the model cannot see | same limits and sample as `agent`; experimental, off until its evaluation |
| `llm_context_cal` | the raw answer of `llm_context` for the same question, passed through one fixed logit map `p' = sigmoid(a*logit(p)+b)` fitted once on 1,198 lab training answers (`lab/artefacts/llm_context_cal.json`, pre-registered in `lab/prereg/analyst-and-calibration.md`); power questions only, other topics pass through unchanged; no tokens | the questions `llm_context` answered; experimental, flag `ARENA_LLM_CONTEXT_CAL`, off; outside the headline board and the ensemble |
| `sentiment` | `ml`'s crypto volatility probability and GDELT news tone and article volume of the days before the as-of time (daily values after the day ended plus a lag); no texts | crypto `bigmove` and `up`; `sentiment-gdelt-r1`; experimental, flag `ARENA_SENTIMENT`, off; outside the headline board and the ensemble |
| `bandit_hedge` | the other forecasters' forecasts of the same question (peers only, as the ensemble) and the resolved outcomes of questions at least two batch days old | every question for which two or more experts answered; no model call, no cost |
| `llm_vision` | the `llm_context` prompt plus up to two charts drawn from the same as-of context (`vision-r1`, renderer version in the version string) | same sample as `llm_context`; experimental, flag `ARENA_LLM_VISION`, off until its evaluation (`lab/prereg/vision-charts-r1.md`); outside the headline board and the ensemble |
| `llm_vision_only` | the charts, the question and the rule, and no numbers | evaluation arm only, never live: it shows whether the model really reads the charts |
| `agent_memory` | as `agent_skills`, plus the tool `recall_memory` (once per question, outside the research calls): a calibration card of its own earlier forecasts of this kind of question and the closest earlier cases, built by code from questions that resolved before the forecast time (`memory-r1`, prompt `agent_system_v9`) | same limits and sample as `agent_skills`; experimental, flag `ARENA_AGENT_MEMORY`, evaluated (`lab/prereg/agent-memory-r1.md`: the agent almost never used the tool), off |
| `agent_vision` | as `agent`, plus the tool `get_chart` (a chart of a stored series as of the as-of time, same guards and call limits as `get_series`) | same limits and sample as `agent`; experimental, flag `ARENA_AGENT_VISION`, off until its evaluation |

The daily LLM token cap is 1,500,000 and the request cap 600 in the live workflows and also the code defaults (owner decision 2026-11-28; the cap was 500,000 earlier that day, 300,000 from 2026-11-21 and 400,000 in SPEC 9.4 before).

**Live since 2026-11-28 (owner decision, staged).** Every experimental forecaster in the table above runs live except `llm_router` (closed), `llm_vision_only` (evaluation arm) and the ones that are not wired; each keeps its own id and a frozen version, stays outside the headline board and the ensemble (L1), and writes before the lock like the others. In the morning job an experimental forecaster that would start less than 15 minutes before the lock records a skip (`run_time_budget`) instead, because the lock discards the whole batch if it passes while forecasting; the core forecasters never stop. Switching an experimental forecaster off again needs only the repository variable set to 0. **Retired 2026-11-30 (owner decision, cost and no evidence of an edge):** `agent_quant`, `llm_vision`, `agent_vision` and `llm_context_cal` no longer forecast (their flags default to 0); their earlier forecasts, scores and cards stay in the record, and their ids are never reused.

### 17.x Ask the Arena (added 2026-11-22 with the owner's approval)

A static page, `ask.html`, answers questions in the visitor's browser from `chat/pack.json`, a data file written at site build time from the ledger and the project documents. It makes no new predictions, answers nothing about stocks, funds or what to buy or sell, stores nothing and sends nothing. Every answer names its tier and sources. The lab result `lab-ask-arena` is an evaluation, not part of the live record.

**Amendment 2026-12-21 (T617, part of the owner-approved Part 15).** Common questions about the project get a short written answer from one list (`arena.site.faq`), which the guide's FAQ shows too; its numbers are filled in by code at build time. A place or topic and a day are enough to list the published questions with their locked probabilities. When no answer is certain, the page offers the closest questions it can answer.

### 17.y Amazon Bedrock and AWS (added 2026-12-03, owner request)

1. *Account and cap.* The AWS account, its US$10 monthly cap and every credential are the owner's (S1, S2). Workflows reach AWS only through GitHub OIDC roles; no access key is stored. A budget action attaches a deny-all policy to the deploy and Bedrock roles at 100% of the cap.
2. *Amazon Ergo.* A lab arm (`ergo-r1`, `lab/prereg/ergo-r1.md`), evaluated only on batch days after its May 2026 knowledge cutoff, with its own spend column in `LAB_BUDGET.md`. It becomes an experimental forecaster `llm_ergo` (flag off, outside the headline board and the ensemble, L1) only if H-E1 and H-E3 are met, and goes live only by the owner's decision. Its outputs are not used for training.
3. *Provider.* `ARENA_LLM_PROVIDER=bedrock` uses the Converse API with the AWS credential chain and needs no `ARENA_LLM_API_KEY`. The daily caps of 9.4 apply to it like any provider; real calls happen only in the GitHub Actions workflow `ergo-eval.yml`.
4. *Ask API.* Optional and off until the owner decides (H68). It is a separate opt-in endpoint, never the default of `ask.html`: it rewords facts of the published record, applies the page's refusals first, drops a reply whose numbers are not in the facts, logs no question text, and stops at its daily call and monthly dollar limits. It makes no forecast of record (I1).
5. *Shadow.* A shadow run on AWS may re-compute deterministic forecasters; it writes only to its own bucket, never to the ledger (I2), and `arena health shadow-parity` compares it with the sealed batch.

**Amendment 2026-12-03 (owner decision D1 to D3; reverses the 2026-11-22 decision that declined thresholds nobody had published).**

1. *Labelled estimates.* For next-day questions on power, weather, currencies and crypto the page may compute, in the visitor's browser, a probability for a threshold the visitor types, from the distribution the `ml` forecaster published that morning. Every such answer carries the label "estimate from this morning's model, not a locked forecast, not part of the record; research project, not advice". An estimate is never written to the ledger, never enters a board or a score, and is not a forecast of record, so I1 and I4 hold. Nothing typed is stored or sent.
2. *`meta["dist"]`.* From 2026-12-03 an `ml` forecast may carry `meta["dist"]`: `kind` `quantiles` (power: statistic, levels, values, Platt map), `normal` (weather: variable, mean, sd) or `student_t_return` (crypto and currencies: spot, scale, degrees of freedom, horizon, zero drift). It is new data in new forecasts only, the probability and the forecaster version do not change, and a test proves the probability is byte-identical with and without it. Attention has no distribution and gets no estimate.
3. *Gate.* An estimate is offered for a topic only where the pre-registered calibration replay (H-EST1: ECE at most 0.05 with at least 100 cases, `lab/prereg/selector-r1.md`, card `docs/lab/estimates-r1.md`) is met or the topic is not yet measured. A closed topic is refused with the measured reason. The gate is part of the pack (`estimate_gate`).
4. *Horizon (T435, added 2026-12-04 with the owner's approval).* For crypto and currencies only, a typed threshold for a later day (up to seven steps from the spot: calendar days for crypto, weekdays for currencies) is answered with the same distribution whose scale is multiplied by the square root of the lead. It is offered only where the pre-registered backtest (H-HOR1: ECE at most 0.05 with at least 100 cases and 60 origin days, `lab/prereg/horizon-r1.md`, card `docs/lab/horizon-r1.md`) is met **and** the topic's next-day check is not `not met`. Weather, power and attention have no lead beyond the published day. The question set (2.9) is unchanged; a later-day estimate is never a forecast of record.
4. *Selector.* The forecaster that leads on a locked question is chosen by `arena.lab.selector` (shrunk Brier per domain and template, refitted each batch day on questions at least two days old). The page uses the selector only for the hypotheses H-SEL1 to H-SEL4 that were met; otherwise it uses `ml` and says so.
5. *Router.* Each typed question gets an intent (`refuse`, `estimate`, `lookup`, `board`, `docs`, `decline`) and a route trace shown under the answer. The guard regexes are a hard override: nothing, including a trained classifier, can undo a refusal. The page uses the trained classifier only if H-RT1, H-RT2 and H-RT3 are all met (`lab/prereg/router-r1.md`); otherwise it routes with rules and says so. Routing uses measured records and rules, never a model's own confidence.
6. *Horizon.* Estimates are for tomorrow only. Longer leads need their own pre-registered backtest gate (proposal T435) and are refused until then.
7. *Cost.* Zero per visitor: static JSON and JavaScript, no model call, no new account or secret.


### 17.z Hugging Face (added 2026-12-16, owner request and approval, HUMAN_TODO H95)

1. *A copy, never the source.* The git `ledger` branch stays the record (2.2). A Hugging Face dataset holds a copy built by code from a ledger checkout that passed `arena ledger verify --git`. Publishing only adds commits; a run whose ledger commit is not a descendant of the one already published fails. Nothing on the Hub flows back into the ledger.
2. *What is published* (owner decision H95): the four record tables the site already publishes, the official standings, the `ml` estimate distributions of gate-open topics, a manifest with the ledger commit and chain hash, and a generated card; licence CC BY 4.0 for the project's own record, source data under its own terms. Measured values from a source whose redistribution terms are not recorded in `docs/SOURCES.md` (today CoinGecko and Wikimedia pageviews) are left empty; their outcomes stay. Also published: the QLoRA adapter of `lab-qlora-r1`, its GGUF build, the own transformer `tsfm-own-r1` and the fine-tuning set, each checked against its SHA-256 pin (L4). Not published: the distilled student and its labels (H62).
3. *Keys.* Publishing workflows sign in through Hugging Face Trusted Publishers (GitHub OIDC); no write token is stored. The only Hugging Face secret is an inference-only token for the open-weights lab arm.
4. *The Space.* One public Gradio Space, outside the core system (2.6): it reads the published dataset and models, writes nothing, asks for no sign-in, stores and logs no input, and makes no forecast of record (2.1). Its GPU tab replays frozen test rows of the fine-tuning set and says so (L1). Its MCP tools are read-only. The site links to it with plain links only, behind a switch.
5. *Cost.* No spend beyond the owner's PRO plan. Paid compute (Inference Providers, Jobs) comes only from the monthly credit the plan includes, with automatic recharge off, under its own limit outside `LAB_BUDGET.md`'s lab limit, and only after a pre-registration (L2).
