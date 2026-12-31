# docs/project/DECISIONS.md - design decisions

One entry per decision a reviewer might question. Newest first.

Format:

```
## YYYY-MM-DD - Short title
Context: what forced a choice.
Decision: what was chosen.
Alternatives: what was rejected and why.
Made by: agent | human
```

## Decisions

## 2026-11-12 - Persistence needs 10 transitions, else it falls back to the base rate
Context: SPEC 8.2 says persistence is "estimated the same way" as the base rate, which
uses 0.5 below 10 instances, and falls back to the base rate when yesterday is unknown.
Decision: with fewer than 10 past days that followed the same outcome as yesterday,
persistence returns the base-rate probability (which itself is 0.5 below 10 instances).
The reason is in the forecast's `meta.fallback`.
Alternatives: 0.5 directly (throws away the base rate for no gain).
Made by: agent

## 2026-11-12 - Baseline history is an injected interface
Context: SPEC 8.1 asks for history replayed through the real question and resolver code
before the live record is long enough.
Decision: baselines read a `History`. `LedgerHistory` reads live resolutions written at or
before `asof`; `StaticHistory` holds replayed instances. Each domain's replay producer is
built with that domain (T024 onward) and uses the domain's own `generate_questions` and
`resolve`.
Made by: agent

## 2026-11-12 - Run manifests are filed by the UTC start date of the run
Context: SPEC 6 names `runs/YYYY/MM/DD-<job>-<n>.json` without saying which date.
Decision: the UTC date the run started. Day X is sealed by the first resolve run of X+1,
which starts after every run of day X has finished (shared concurrency group), so a
manifest never lands in an already sealed day. `batch_date` is still recorded inside.
Alternatives: batch date (a late resolve run for an old batch would write into a sealed day).
Made by: agent

## 2026-11-12 - Exact hash-chain formula
Context: SPEC 6 gives `sha256(prev_chain_sha256 + sorted "path:sha256" lines)`.
Decision: `sha256(prev + "\n" + "\n".join(sorted lines) + "\n")`, UTF-8; genesis prev is
64 zeros; days without files are sealed too so the chain has no gaps. Stated in
`arena/ledger/seal.py` and in METHODS.
Made by: agent

## 2026-11-12 - Lock file format
Context: AGENTS.md 6 asks for dependencies pinned by a lock file. The first session ran in a
cloud sandbox where PyPI was not reachable, so `uv lock` could not resolve.
Decision: `requirements/lock.txt` with exact `==` pins of the packages already installed in
that sandbox. `make setup` installs from it with uv (if present) or pip.
Alternatives: `uv.lock` (preferred long term; regenerate once network is available and
switch `make setup` to `uv sync`); no lock (rejected: breaks reproducibility).
Made by: agent

## 2026-11-12 - Runtime dependencies: pydantic and click
Context: SPEC 5 requires pydantic v2 models; SPEC/T015 needs a CLI with command groups.
Decision: `pydantic` for schemas, `click` for the CLI. Dev: `pytest`, `ruff`.
Alternatives: `argparse` (no nested groups without boilerplate), `typer` (adds a layer on
top of click for little gain).
Made by: agent

## 2026-11-12 - Time series without pandas
Context: T021 asks for "a tidy UTC-indexed frame". The series are small (hourly, at most
~70k points for the full SMARD history).
Decision: plain frozen dataclasses (`Point(start, value)`) sorted by UTC start, plus helper
functions for Berlin days. No new dependency.
Alternatives: pandas (heavy dependency for little gain at this size; may be reconsidered for
the ML tasks, with its own DECISIONS entry).
Made by: agent

## 2026-11-12 - Power templates: interpretation of SPEC 7.1
Context: SPEC 7.1 leaves rounding, percentile method, the evening block and window end open.
Decision: thresholds rounded half-up to whole EUR/MWh; daily statistics rounded half-up to
two decimals (SMARD precision) before strict comparison; percentiles by linear interpolation
(type 7); `evening_gt` = mean of the hours starting 17, 18, 19 Berlin; windows end at the
latest complete day available at the creation time (normally B); a template is skipped
(and logged) if its window has under 90% of its days or data is older than B-2; entity
`DE_LU` (the id pattern forbids hyphens). Degeneracy frequency = share of window days whose
statistic meets the threshold (for `up_vs_today`, share of day-on-day rises over 60 days).
Resolution reads every fetched value (they exist), not the conservative availability stamps.
Alternatives: thresholds to 0.1 EUR/MWh (false precision); nearest-rank percentiles.
Made by: agent

## 2026-11-12 - Daily job details
Context: SPEC 4/6/12 leave some job mechanics open.
Decision: the morning job refuses a batch date other than today's UTC date; it seals the
batch on its first successful run before lock (later runs that day are no-ops, so a failed
forecaster is not retried: its `error` skip stands); questions and forecasts are each
appended in one atomic write after re-checking the lock; a dry run works on a temporary
copy of the ledger. The resolve job checks first resolutions for source revisions for 7
days and records one `source_revised` void per question. Baseline history before the live
record is long enough comes from replaying the last 200 batch dates through the domain's
own generation and resolution code (`arena/forecasters/replay.py`).
Made by: agent

## 2026-11-12 - Clipping and the "perfect = 0" property
Context: SPEC 10 clips probabilities to [0.01, 0.99] for scoring; T028 asks that a perfect
forecaster scores 0. With clipping a perfect forecaster scores 0.0001.
Decision: every published score uses clipped probabilities (SPEC 10 wins: it is the scoring
rule). `brier(..., clipped=False)` exposes the bare rule, and the property test checks
perfect = 0 there and 0.0001 with clipping; constant 0.5 scores 0.25 either way.
Made by: agent

## 2026-11-12 - Site templates: Jinja2
Context: SPEC 11 names Jinja2 for the static site.
Decision: add `jinja2` (and its dependency `markupsafe`), pinned in the lock file, with
autoescaping on. No JavaScript, no external assets, no trackers, no cookies.
Made by: agent

## 2026-11-12 - Weather: Bright Sky (DWD) for both forecasts and observations
Context: SPEC 7.2 suggests Open-Meteo for forecast inputs and DWD observations (via Bright
Sky or the DWD files) for resolution.
Decision: use Bright Sky for both: observations (`historical`/`current` sources) resolve
questions; DWD MOSMIX (`forecast` sources) are the forecast inputs, snapshotted every
morning. Values filled in from another station count as missing. Daily statistics use the
hour-ending records of the Berlin day (01:00 ... 24:00 local; 23/24/25 hours).
Why: Open-Meteo's free tier is rate-limited per IP; from this sandbox's shared IP the daily
quota was already exhausted, and GitHub-hosted runners also share IPs, so the live job
could fail unpredictably. MOSMIX is DWD's official station forecast, CC BY 4.0, with the
same station ids as the observations. One source, one licence, one client.
Alternatives: Open-Meteo (above); reading DWD files directly (more parsing, same data).
Made by: agent

## 2026-11-12 - Weather templates: interpretation of SPEC 7.2
Context: SPEC 7.2 leaves the daily statistic, rounding and data volumes open.
Decision: daily maximum = highest hour-ending hourly temperature reading (DWD publishes
hourly instantaneous values through Bright Sky, not the 10-minute daily extreme);
precipitation = sum of hourly totals; both rounded half-up to 0.1 before comparing;
`tmax_gt` threshold = median of the last 14 complete observed days, rounded half-up to 0.5;
a day with more than 2 missing hours is left out of windows and voids a question at the
end of grace. Morning runs load 300 days of observations per station (one ~3 MB request
each, needed to replay ~200 batches for the baselines); resolve runs load 10 days.
Alternatives: DWD daily climate files (true daily extremes, but published with longer lag).
Made by: agent

## 2026-11-12 - Attention threshold and selection details (SPEC 7.3)
Context: K needs the median ratio views(t+3)/views(t) of top-200 articles over 90 days.
Fetching per-article series for 200 articles x 90 days would cost ~18,000 requests.
Decision: compute the ratios from the daily top lists only (two cached lists per day). An
article absent from the t+3 list gets that list's lowest view count (an upper bound, so the
median ratio is slightly overestimated; stated in the module docstring). R = the latest
day whose pageviews count as available (X+2 00:00 UTC rule) and whose list exists,
normally B-2. K is rounded to two significant figures. Articles are identified by
`<wiki>.<percent-encoded title>` (hyphens encoded, since ids use hyphens as separators).
The blocklist (`src/arena/domains/attention_blocklist.txt`) excludes adult content, death
and violence, war, disasters and similar, erring on exclusion. Attention is not replayed
for the baselines: base rates are per article, so `base_rate` answers 0.5 (fewer than 10
instances) as SPEC 8.1 prescribes.
Made by: agent

## 2026-11-12 - Markets templates (SPEC 7.4)
Decision: log returns between consecutive published fixings (four decimals), rounded to 6
decimals; `absmove_gt` threshold = median absolute return of the last 60 returns, rounded
half-up to 0.0001, compared strictly; `up` is YES only if F1 > F0 (equal is NO). Target
date = day of F1 (next publication day). Questions only on publication days. Multi-day gaps
(Friday to Monday, holidays) are not rescaled in the threshold: the question is stated in
terms of the next fixing, whatever the gap.
Made by: agent

## 2026-11-12 - ML dependency: scikit-learn (with numpy, scipy)
Context: SPEC 8.3 asks for gradient-boosted quantile regression with calibration.
Decision: scikit-learn's `HistGradientBoostingRegressor(loss="quantile")` (available since
1.1; checked in the installed 1.9.1 docstring) and `LogisticRegression` for Platt-style
calibration. Pulls in numpy, scipy, joblib, threadpoolctl, narwhals, cloudpickle (all
pinned). `make` sets `OMP_NUM_THREADS=1` for tests: two OpenMP processes on four cores
slowed the suite from 20 seconds to over 15 minutes, and one thread keeps fits deterministic.
Alternatives: LightGBM (extra native dependency, no clear gain at ~3,000 rows).
Made by: agent

## 2026-11-12 - LLM adapters: official Anthropic SDK; raw HTTP for OpenAI-compatible
Context: SPEC 9.1 asks for an Anthropic adapter and an OpenAI-compatible adapter.
Decision: the Anthropic adapter uses the official `anthropic` Python SDK (2.x; pinned with
its dependencies, including `httpx2`); its base URL is pinned so that an ambient
`ANTHROPIC_BASE_URL` cannot redirect it (configuration comes only from `ARENA_*`). The
OpenAI-compatible adapter is a small stdlib HTTP client so it works with any provider or
local server. No sampling parameters are sent to Anthropic (current models reject them);
the forecast records "provider default". Server-side refusal fallbacks are not enabled: a
refusal becomes an `error` skip, so every forecast is attributable to exactly one model.
Alternatives: raw HTTP for Anthropic too (rejected: the SDK is the documented client);
enabling fallbacks (rejected: would mix models under one forecaster version).
Made by: agent

## 2026-11-12 - Note on this file
Context: a scripted edit on 2026-11-12 dropped the "Proposals" heading, so the entries
above (written during T027-T060) were silently not saved; they were restored the same day
from the session record. Edits to this file now assert that their anchor exists.
Made by: agent

## 2026-11-12 - Agent news backend: GDELT DOC API (RSS output)
Context: SPEC 9.3 names GDELT or outlet RSS feeds as candidates for `search_news`.
Decision: GDELT DOC 2.0 in ArtList mode with RSS output, bounded by `enddatetime` = the
forecast time, so the agent only sees items published before it (no leakage). GDELT's
terms allow any use with a citation and link (shown in tool output). RSS output is used
because the documentation lists the RSS format but not the JSON field names. Requests are
spaced 5 seconds apart as GDELT asks. Only title, outlet (link host), URL and time are
kept. Risk: GDELT throttles shared IPs (seen here); a failed search is a tool error the
agent sees, never a reason to guess.
Alternatives: individual outlet RSS feeds (terms differ per outlet; no time filter).
Made by: agent

## 2026-11-12 - Model artefacts on the ledger: promoted models only, xz-compressed
Context: SPEC 6 puts model artefacts under `models/` on the ledger; SPEC 15 says keep the
ledger small. A power model is ~10 MB raw, ~4 MB with default compression, ~1.3 MB with xz.
Decision: store xz-compressed joblib artefacts, with metadata (artefact SHA-256, training
cut-off, code SHA, package versions), and only for models that the weekly job promotes;
promotions are new files (`models/<domain>/promotions/`), never overwrites. `ledger
verify` treats `models/` and `meta/` as non-record files (only `runs/` and `chain/` hold
single-record JSON). Loading checks the artefact hash.
Made by: agent

## 2026-11-12 - Weather model stage 1: fixed rules on the MOSMIX forecast
Context: SPEC 8.3 asks for rule-based weather probabilities until 60 days of as-of forecast
snapshots exist.
Decision: `tmax_gt` uses a normal distribution around the forecast daily maximum with a
2.0 C standard deviation; `wet_day` uses a fixed step function of the forecast daily total
(module docstring). Both were set before any live resolution and are labelled
`weather-rules-r1`. A missing forecast is an `error` skip.
Alternatives: calibrating the spread on observations vs. forecasts (impossible without
as-of forecast history; that is stage 2).
Made by: agent

## 2026-11-12 - Markets direction fixed at 0.5; persistence falls back for markets
Context: SPEC 8.3 fixes direction at 0.5 unless a backtest shows skill.
Decision: no direction model was built, so `up` is 0.5 (H3 stays a clean null test). The
volatility model (`absmove_gt`) is shipped although its backtest gain over `base_rate`
(-0.0013 Brier, interval [-0.0050, +0.0024], 2024-11 to 2026-10) is not supported; the
model card says so. `persistence` equals `base_rate` on markets because yesterday's
outcome (the previous day's fixing) is published at 16:00 CET, after the 09:30 UTC lock,
so it is never known at forecast time; the fallback is the rule of SPEC 8.2.
Made by: agent

## 2026-11-12 - Common set uses the active members of the comparison group
Context: SPEC 10's common set is "questions answered by every forecaster in the comparison
group". Before `ml` or the LLM forecasters are enabled, a strict reading gives an empty
headline board.
Decision: the common set is the intersection over the group members that have at least
one scored forecast in the board's scope; the board lists which forecasters it covers.
The 300-forecast threshold counts questions x covered forecasters. Without an official
start date, headline boards are empty and labelled "too early to tell".
Made by: agent

## 2026-11-12 - Accessibility lint: axe-core in Chromium (tools/a11y)
Decision: `make a11y` builds the site from the offline e2e run, link-checks it and runs
axe-core 4.14.0 on every top-level page and a sample of question pages, at 1200 px (light)
and 390 px (dark); serious or critical violations fail the job. Node dependencies are pinned
in `tools/a11y/package-lock.json`; CI installs them and Chromium in a separate job.
Alternatives: pa11y (wraps the same engine, more dependencies); a hand-written linter.
Made by: agent

## 2026-11-12 - Weekly job: promotion rule, MLflow on a SQLite file, public summaries
Context: SPEC 12 asks to promote a model only if it is not worse than the current one on
the most recent 28 days by a documented rule, and to log runs with MLflow (file-backed).
Decision: the rule is in `src/arena/ops/weekly.py`: a candidate trained before the 28-day
window (ending 3 days ago) is scored on that window's real questions next to the current
model; if not worse, the same recipe is refitted with the latest outcomes and promoted
(the current model may have seen part of the window, which favours keeping it). MLflow
3.18's plain file store is in maintenance mode and refuses to start without an opt-out,
so runs are logged to a SQLite file (`mlruns/mlflow.db`, still file-backed, no server).
The database is mutable and therefore not on the append-only ledger; each run's JSON
summary is written to `models/weekly/` on the ledger instead. MLflow (`mlflow-skinny`
with SQLAlchemy and Alembic) is pinned in `requirements/tracking.txt`, installed by the
weekly workflow and CI, not by `make setup`.
Made by: agent

## 2026-11-12 - No remote MLflow tracking server (T082)
Context: T082 asks whether a remote tracking server is worth a human item.
Decision: no. Each weekly run logs to a local SQLite file and publishes a JSON summary
to the ledger; the Experiments page (linked from Status) lists every summary. A server
would add an always-on service, credentials and cost (against SPEC 2.6) for information
the ledger already holds publicly. Revisit only if experiments grow beyond weekly runs.
Made by: agent

## 2026-11-12 - Drift report with Evidently, metrics on the ledger, HTML as an artifact
Context: SPEC 12 asks for a weekly Evidently drift report published on the site.
Decision: Evidently 0.7.23 (pinned with pandas 2.3.3 in `requirements/tracking.txt`; it
does not import with pandas 3) compares the power features and the model's median
prediction on the 28-day window with the year before. Its telemetry dependency is
disabled with `DO_NOT_TRACK` in code and in the workflow. The full HTML report is ~4 MB
of JavaScript, so it is kept as a 90-day workflow artifact; the computed metrics are
written to the weekly summary on the ledger and shown on the Experiments page (no
JavaScript on the site). Performance over time is the weekly Brier series in the
summaries.
Made by: agent

## 2026-11-12 · LLM forecasters run from the first real morning run

- Context: `build_forecasters` has always included `llm_plain`, `llm_context` and `agent`,
  recording `model_missing` skips while no key was set. With H04 done, the first real
  morning run (rehearsal, 2026-11-13) will make real calls, before T046/T065 are ticked.
- Decision: keep it. The calls run only in Actions, under the SPEC 9.4 caps (100
  requests, 400k tokens per UTC day), forecasts are written before lock like every other
  forecaster, and the rehearsal period is not part of the official record. T065 and T068
  are still ticked only after their own checks.
- Alternative: hide the LLM forecasters until T065 (rejected: no integrity gain, and the
  rehearsal is exactly where cost and failure modes should show up).

## 2026-11-12 · More interesting weather questions (owner approved ideas 1, 3, 4)

- Context: the owner asked for questions people would enjoy voting on and approved, from
  the proposal below, (1) plain-language titles, (3) city duels and (4) event-style
  weather questions.
- Decision:
  - (1) `arena.site.titles.plain_title` builds a short headline from template and
    parameters at site-build time. Display only: not stored in the ledger, not shown to
    forecasters; the exact text and rule stay on every question page. Titles always name
    the date (never "tomorrow", which would be wrong on archived pages).
  - (3) `warmer_than` and `wetter_than` for two fixed duels, Berlin vs Munich and Hamburg
    vs Frankfurt (fixed pairs keep the daily count small and the series comparable).
    Strictly greater; ties are NO. Two dry days are therefore NO.
  - (4) `frost_day` (DWD "Frosttag", daily minimum below 0.0 C) and `gust_gt` (adaptive
    threshold like `tmax_gt`; Bright Sky `wind_gust_speed`, km/h, maximum of the previous
    hour, verified in the OpenAPI document 2026-11-12). Berlin-Dahlem reports no gusts, so
    it has no gust question. The degeneracy rule (SPEC 7.0) skips a template when it is
    almost always YES or NO, so frost questions appear only in the cold season.
  - Not built: snow (no hourly snow observation at these stations through Bright Sky; the
    `condition` field is derived, not measured) and "tropical night" (a full-day minimum
    >= 20 C is so rare in Germany that it would always be skipped; DWD's own definition
    uses an 18-06 UTC window, which would need its own day boundary).
  - The v1 templates are byte-for-byte unchanged (frozen goldens
    `tests/fixtures/golden/weather/*_v1_frozen.jsonl`), and so is their forecaster
    context. The new templates get a richer context (minimum temperature, gusts, both
    cities).
  - `ml` for weather becomes `weather-rules-r2`: the r1 rules are unchanged, and fixed
    rules are added for the new templates before any of them resolved (I8). Documented in
    `src/arena/forecasters/ml_weather.py`.
  - Weather can now produce up to 19 questions a day (8 + 4 frost + 3 gust + 4 duels),
    so a full day is above SPEC 1's "about 25". The LLM sample per domain is unchanged (3),
    so LLM cost does not grow.
- Alternatives: all six city pairs (rejected: 12 duel questions a day, mostly
  redundant); a fixed storm threshold for gusts (rejected: almost always NO, so skipped as
  degenerate).

## 2026-11-12 · Site redesign (owner request: "looks very basic")

- Decision: new stylesheet and home page: a hero with the research question and the key
  numbers, question cards with one labelled bar per forecaster (the percentage is always
  printed, so nothing depends on colour), friendly forecaster and domain names (ids kept
  in tables and data), rounded cards and tables, light and dark themes.
- Still SPEC 11: static, no JavaScript, no cookies or trackers. No web fonts: loading
  Google Fonts would send every visitor's IP address to Google, which German courts have
  treated as a GDPR violation (LG München I, 2022); the system font stack avoids that.
- Checked with `make a11y` (axe-core, desktop light and phone dark): 0 serious/critical.

## 2026-11-12 · Crypto domain (owner request)

- Context: the owner asked for Bitcoin and other major coins and will create a CoinGecko
  account.
- Decision: a `crypto` domain with five fixed coins (Bitcoin, Ethereum, Solana, XRP, BNB)
  and two templates per coin, `up` and `bigmove`, about the UTC day D = B+1, built like
  the ECB markets domain (same threshold and degeneracy rules, same EWMA + Student-t `ml`
  rule as `crypto-ewma-t5-r1`, direction 0.5). Prices are CoinGecko's daily 00:00 UTC
  points, known from 01:00 UTC (docs: after 00:35). Resolution after D+1 01:00 UTC with
  revisions recorded (CoinGecko may revise for 2 days), the SMARD approach, rather than
  waiting 2 days.
- The Demo key travels only in a request header, never in a URL, log or the ledger.
  Without a key the domain is skipped with a warning (the keyless API is documented as
  unsuitable for scheduled use).
- Not live yet: the API terms page could not be read by the agent (see SOURCES.md), the
  key is the owner's, and passing a new secret to a workflow is not a standing approval.
  All three are in HUMAN_TODO H12; T045e waits for it.
- Alternatives: hourly prices for "close of the European day" questions (rejected: Demo
  hourly history is 100 days, too short for degeneracy windows); "above a round price"
  questions (rejected for now: the threshold choice would be arbitrary; `bigmove` plus the
  plain title already reads naturally).

## 2026-11-12 · Site improvements and EU compliance (owner request)

- Context: the owner asked to "follow all rules" (EU) and to make the site better
  "visually, functionally in all things".
- Decision (site): Guide & FAQ page; Imprint and Privacy pages linked from every page;
  question pages with a YES/NO verdict, "who was closest" (per-question Brier, display
  only), AI labels and collapsible raw forecasts; archive grouped by day with topic
  filters (static pages `questions/topic-<domain>.html`, no JavaScript); leaderboard with
  friendly names and score bars against the 0.25 coin-flip line, rehearsal scores first
  until the official start; "how it works" strip on Home; Atom feed `feed.xml` (last 7
  batches); favicon, share metadata; a 404 page; print styles.
- Decision (rules): `docs/COMPLIANCE.md` lists each rule, its status and the owner's part.
  Built: no scripts, cookies or third-party requests (tested), referrer off, an AI
  disclosure on every page, CC BY change notes in the credits. Not built (owner): the
  Imprint and Privacy text (H05).
- The per-question score is display only; leaderboards still come only from
  `arena.scoring` (SPEC 10 unchanged).

## 2026-11-12 · Frontier-model option and a tech-stack page (owner request)

- Context: the owner wants "advanced models" and a site that shows the stack to hiring
  managers.
- Decision: `ARENA_LLM_EFFORT` (Anthropic `output_config.effort`, unset = provider
  default) and the workflow variables `ARENA_LLM_MAX_OUTPUT_TOKENS` and
  `ARENA_LLM_MAX_TOKENS_PER_DAY` (defaults 400 and 400000 = SPEC 9.4). Current Claude
  models always think, and thinking tokens count against `max_tokens`; a larger model
  with the 400-token cap could stop before its answer, so the switch is documented with
  matching settings (HUMAN_TODO H13). The effort is recorded on every forecast.
- Server-side refusal fallbacks stay off (see the Anthropic adapter): a forecast must be
  attributable to exactly one model; a refusal is a recorded skip.
- A model switch is a version change visible on the site; it is not made because of how a
  live question resolved (I8).
- `stack.html` describes only what exists; library versions are read from the build
  environment and the live models from the ledger, so the page cannot overstate.

## 2026-11-12 · Cost ceiling: Haiku 5.5, about $1 a month at most (owner decision)

- Context: the owner does not want the project to cost money; asked, they chose to keep
  Claude Haiku 5.5 with tighter caps rather than switch the AI forecasters off.
- Decision: the workflows default `ARENA_LLM_MAX_TOKENS_PER_DAY` to 150000 (SPEC 9.4's
  400000 stays the code default and can be restored with the Actions variable). With 100
  requests x 400 output tokens and Haiku 5.5's prices ($0.10 / $0.50 per million), the
  worst case is about $0.03 a day. When the cap is reached, remaining LLM forecasts are
  `budget_exhausted` skips (I6), shown on the Status page. Frontier models (H13) and the
  model-size comparison proposal are withdrawn. Everything else stays free: public-repo
  GitHub Actions and Pages, free data sources, CoinGecko's free Demo plan.

## 2026-11-12 · Data-science additions (owner request: skills asked for in AI/ML/DS jobs)

- Context: the owner asked for an advanced, commonly requested stack at no extra cost.
  Only working features were added; nothing is listed on the site that is not used (I5).
- Decision:
  - DuckDB SQL over the ledger at every site build, with the queries and results shown on
    `data.html`, and the ledger tables published as zstd Parquet (`data/*.parquet`).
    New dependency `duckdb` (runtime): one wheel, no server.
  - Diebold-Mariano test (Newey-West long-run variance on daily-averaged loss
    differences, HLN correction, Student t) in backtest reports next to the day-block
    bootstrap. Supplementary only: SPEC 10 headline rules are unchanged.
  - Permutation feature importance for the promoted power model in the weekly job,
    stored in the weekly summary and shown on Experiments. Never blocks the job.
  - mypy in `make check` (and CI); 19 findings fixed with correct types, not ignores.
    New dev dependency `mypy`.
- Alternatives rejected: PyTorch/deep learning (a large install with no expected gain on
  these small tabular problems; would be listed without honest use), a paid dashboard
  host or vector database (cost), SHAP (heavier dependency; permutation importance is
  model-agnostic and enough here).

## 2026-11-12 · Legal text drafts (owner request)

- Context: AGENTS.md says the agent must not invent legal text; the owner then asked the
  agent to write the Imprint and Privacy text.
- Decision: drafts in `docs/legal/` that state only facts about this site (no cookies,
  no trackers, GitHub Pages IP logging, GDPR rights) and leave every personal detail as a
  `[FILL IN: ...]` placeholder. The site never publishes a file containing a placeholder
  (tested). The owner checks and completes them; they are not legal advice.

## 2026-11-12 · Quantile diagnostics and site round 4 (owner request)

- The weekly job also scores the promoted power model's full predictive distribution on
  the evaluation window: mean pinball loss over the 13 quantile levels and the empirical
  coverage of the central 80% and 90% intervals, after sorting the predicted quantiles
  (rearrangement) so they never cross. Published in the weekly summary and on
  Experiments. Display and monitoring only; question probabilities are unchanged.
- Site: leaderboard podium and a forest plot of Brier scores with their 95% day-block
  intervals (the same numbers as the tables), an HTML/CSS architecture diagram, and an
  About page with the owner's name and city (given by the owner for the Imprint).
- The ensemble (T090) is not built yet: it depends on T057 (ml live), and AGENTS.md says
  never to skip ahead of unmet dependencies.

## 2026-11-13 · Portfolio roadmap (owner approved)

- Context: the owner wants the project to win AI/ML/DS working-student interviews in
  Germany and approved `docs/ROADMAP.md` (Phase 10 in docs/project/TASKS.md).
- Decisions (owner): self-hosted JavaScript is allowed on the site (no cookies, no
  storage, no third-party requests, pages work without it); add measured ML challengers
  (LightGBM + Optuna + SHAP, a PyTorch network, statistical and foundation-model
  benchmarks, conformal intervals), LLM engineering (RAG tool, LangGraph agent, a local
  open-source LLM, tracing, an eval harness, an MCP server), recruiter, German and
  dashboard pages, engineering breadth (FastAPI, Docker, kind, dbt, an Airflow DAG mirror)
  and a public players' leaderboard with questions published the evening before.
- This supersedes the 2026-11-12 entries that rejected JavaScript, PyTorch and SHAP.
- Constraints that stay: zero extra cost (Haiku 5.5 under 150k tokens/day; everything
  else free), I1-I8, and I5 applied strictly: nothing is named on the site that CI does
  not run, and every challenger's measured result is published even when it loses.
- The official record starts only after these changes are live (T110), so it is not
  disturbed by version churn.

## 2026-11-13 · LightGBM + Optuna + SHAP challenger (T112)

- The power `ml` forecaster gets a second candidate family in the weekly job:
  LightGBM quantile regressors (`power-lgbq`) with hyperparameters tuned by Optuna (TPE,
  seed 0, 20 trials, two time-series folds with a 7-day gap, mean pinball loss at
  0.1/0.5/0.9). Features, calibration and question logic are the champion's, so only the
  learner differs. It is promoted only if it is not worse than the champion on the same
  recent questions (T111). SHAP (TreeExplainer) explains it when it is the champion.
- New optional dependencies in `requirements/ml.txt` (lightgbm, optuna, shap), compiled
  with `requirements/lock.txt` and `requirements/tracking.txt` as constraints (pandas
  stays 2.3.3 for Evidently). Installed by CI, the weekly and the deps workflows; tests
  skip without them, so `make setup` alone still works.

## 2026-11-13 · Health checks and incident issue (T033)

- `arena health check` implements the five SPEC 12 checks; "sources fresh" is measured by
  each domain's latest question time (96 h for markets, which publishes on working days);
  "overdue" means unresolved more than 5 days after `resolve_after` (longer than every
  domain's grace period). The parse-failure rate is only judged from 5 LLM answers on.
- One issue, deduplicated by its fixed title; the workflow token opens, comments on and
  closes it via `gh` (standing approval 5). The weekly workflow checks only real runs (a
  dry run has no ledger checkout). Pages still deploys when a check fails. A dispatch
  input `fail_health` adds a failing check for testing the alert path.

## 2026-11-13 · Test quality (T118)

- Hypothesis property tests and pytest-cov (dev dependencies only). The first property run
  found that `ledger verify` crashed on a file with invalid UTF-8; such a file is now a
  `LedgerError`, so verify reports it as a failure.
- "Schema checks on source responses" already exist as strict parsers that raise on any
  missing or malformed field (`parse_top`, `parse_weather`, `parse_daily`, the SMARD and
  ECB parsers, each with tests); pandera was not added, to avoid a second validation layer.

## 2026-11-13 · Official start: clean days and the not-before gate (T035, T110)

- A clean day: a real morning run succeeded, no real run failed, at least one health
  report was recorded and all passed (a failed report is what opens the incident issue,
  so this is the ledger-side record of "no open incident"), and the day is sealed. Health
  reports are written to `health/YYYY/MM/DD-<job>-<n>.json` and sealed with their day,
  so the streak is auditable from the public ledger alone.
- The official start is the day after the first 5 consecutive clean days, but never
  before `ARENA_OFFICIAL_START_NOT_BEFORE`. The workflows default that to 2099-12-31 until
  the roadmap's model and timing changes are live (owner decision); the agent then sets
  the real date in the workflow files. `meta/official_start.json` is written once, when
  the start takes effect; `Ledger.write_raw` refuses any second write.
- Only completed days count (up to yesterday); the decision runs after every real job.

## 2026-11-13 · Time-series benchmarks for power (T114)

- New optional file `requirements/ts.txt` (statsmodels 0.15.0, chronos-forecasting 2.3.2
  and their dependencies, including transformers), compiled with the lock, tracking, ML
  and torch files as constraints, and installed by CI.
- ETS, SARIMAX and Chronos-Bolt tiny are *local* benchmarks: each question is answered
  from the same 28-day as-of context the live forecasters see, with no training on other
  days and no calibration. They appear in the backtest table and model card only; they
  are not live forecasters and not promotion candidates (adding them live would need a
  SPEC 8 change).
- Chronos weights are pinned to a revision. The Hub download uses plain HTTPS
  (`HF_HUB_DISABLE_XET=1`), so only huggingface.co and us.aws.cdn.hf.co are needed.
  CI tests use a fake pipeline and never download weights.
- Alternatives: AutoGluon (far heavier); Chronos-2 or larger Bolt sizes (slower on CPU,
  no need for a benchmark); statsforecast (one more library for the same models).

## 2026-11-13 · RAG tool: similar past questions (T120)

- The agent gets one more read-only tool, `similar_past_questions(k, same_domain)`, with
  prompt version v2 for the agent only (`agent_system_v2` adds one paragraph; the other
  v2 files are copies of v1). llm_plain and llm_context keep v1. The forecaster version
  shows `prompt-v2` and `rag-<embedder>`, so the change is visible on the site.
- Embeddings: fastembed with BAAI/bge-small-en-v1.5 (ONNX, CPU, no API cost), cached in
  `data_cache/fastembed`. The index is rebuilt in memory at each morning run from the
  ledger (a few thousand short texts embed in seconds), so there is no separate index
  file that could drift from the ledger. The roadmap's Parquet/DuckDB index file was
  therefore not needed.
- Leakage rule (I3): only questions whose first resolution was recorded strictly before
  the forecast time, and that are not voided out of scoring, can be returned; open
  questions are never indexed; the question itself is excluded. Covered by a test.
- Switched on in the morning workflow (`ARENA_AGENT_RAG`, default 1). If fastembed is
  missing while it is on, the run fails instead of silently dropping the tool (I6).
- This is before the official start (T110 gate), so the record starts with v2.

## 2026-11-13 · LangGraph agent `agent_graph` (T121)

- A LangGraph `StateGraph` (plan -> retrieve -> research <-> tools -> critique, then
  parse with one repair) over the project's own `LLMClient`. Deviation from the roadmap
  text ("through langchain-anthropic"): a LangChain chat model would call the provider
  itself, outside `GuardedLLM`/`BudgetGuard`, and would need its own handling of thinking
  blocks. Keeping our client makes the daily caps hold by construction, keeps FakeLLM
  tests, and saves a dependency. LangGraph does the orchestration only.
- Same tools, output contract, skips and trace format as `agent`. The retrieve node
  fetches the base rate and the similar past questions automatically (two calls on top
  of the model's own tool budget). One question per topic per day: `daily_sample` with
  n=1 is a subset of the agent's n=3 sample, so the two agents are compared on the same
  questions (framework agent vs hand-written loop, same model and tools).
- Not part of the headline common set (`COMMON_GROUP`, SPEC 10 unchanged): with one
  question a day it would shrink that set. It is on the all-questions boards and has a
  power-analysis pair against `agent`.
- `langsmith` arrives as a LangGraph dependency; it sends nothing unless LangSmith
  tracing is switched on with its own key, which is never set.
- On in the morning workflow (`ARENA_AGENT_GRAPH`, default 1); a missing langgraph fails
  the run (I6). Before the official start (T110 gate).

## 2026-11-13 · Local open-weights LLM `llm_local` (T122)

- Qwen2.5-1.5B-Instruct (Q4_K_M GGUF, Apache-2.0, not gated) through llama.cpp on the
  runner CPU; same prompts and contract as `llm_context` (subclass), same daily sample.
  Greedy decoding, fixed seed, output constrained by llama.cpp's JSON-schema grammar (the
  parser still validates). Deadline 120 s per call, 900 s per run; a timeout is an
  `error` skip. Token usage is approximate (tokenizer count of the message texts, and
  one output token per streamed chunk) and never counts against the API caps.
- Alternatives: Llama 3.2 1B (gated licence acceptance: an owner action, S2); Qwen3
  small models (thinking mode adds tokens); Ollama (a background server, S9).
- Operations: installed in the morning workflow only (CI uses a fake backend), with the
  pip wheel cache and a fixed-key cache for the weights in `models_cache/` (kept out of
  the per-run `data_cache` cache). If the build or the load fails, `llm_local` records
  `model_missing` skips that name the reason and the other forecasters run normally;
  the batch is never put at risk for an optional forecaster.
- Colour: the validated palette has 8 slots, all taken; `llm_local` shares slot 6 with
  the not yet active ensemble until T134 adds a validated ninth colour.

## 2026-11-13 · LLM tracing and the LLM observability page (T123)

- `TracingLLM` wraps every model client (outside `GuardedLLM`, so refused calls never
  reach it and the cap logic is unchanged) and records one OpenTelemetry-shaped span per
  call: forecaster, question, prompt version, model, tokens, latency, requested tools,
  repair flag, error. No prompt or answer text. Scope comes from a context variable set
  around each forecast in the morning job. Times come from the injected `Clock`, so runs
  stay reproducible in tests.
- Spans are written into the existing `agent_traces/YYYY/MM/DD.jsonl` (one line per
  forecaster and question; already sealed with the day), not a new ledger family.
- No OpenTelemetry SDK or collector: it would need a backend to send to (an account or
  a service). The span shape matches OTel names so it could be exported later.
- Cost on the site is an estimate from recorded tokens and a dated list price
  (`site/llm_obs.py`); unknown models show "no price" rather than a guess.

## 2026-11-13 · LLM evaluation harness (T124)

- Golden set `evals/golden/power-2026-10.jsonl` (186 power questions, batch days
  2026-10-01 to 2026-10-31): generated and resolved by the production domain code from
  SMARD history, each with the as-of context of that morning and the benchmark base rate
  from replayed history before it. Frozen: its SHA-256 is in every result. Honest limit,
  stated on the page: the answers were known when an eval runs, so training-data
  contamination cannot be ruled out (daily auction prices are an unlikely thing to
  memorise, but the live record is the real test).
- Variants: `llm_plain` vs `llm_context` (same model; prompt and information differ),
  optionally `llm_local`. The agent is not evaluated offline (its news and Wikipedia
  tools would read today's web, which would leak).
- CI gate: a FakeLLM run on the committed set inside `make check` (every answer parsed
  and scored, metrics computed). Real runs only by manual dispatch of `llm-eval.yml`,
  with the eval's own hard caps (default 60,000 tokens; about one US cent on Haiku 5.5),
  separate from the live daily cap. The workflow writes no ledger; its artifact is
  committed to `evals/results/` by the agent and shown on `evals.html` under an
  EVALUATION banner, never in a leaderboard (I4).

## 2026-11-13 · Output cap 1024 per call, found by the first eval (T124)

- Evidence (`llm-eval` runs 43418758614 and 43420219082 on the golden set, not the live
  record): with 400 output tokens per call, Claude Haiku 5.5 at effort low stopped with
  `max_tokens` on 10 of 12 first answers of `llm_plain` and 6 of 12 of `llm_context`;
  the repairs then used up the eval budget. Thinking tokens count against the cap.
- Decision: forecasters now take the per-call cap from `ARENA_LLM_MAX_OUTPUT_TOKENS`
  (before, a hard-coded 400 inside each forecaster also applied), the cap is part of
  every LLM forecaster's version (`|out-N`, visible in the changelog), and the workflow
  default is 1024. The SPEC 9.4 code default (400) and the daily cap (150,000 tokens)
  are unchanged; fewer repairs mean fewer calls, so daily use should not rise much.
- This is a format and cost fix from an evaluation, not a change made because of how a
  live question resolved (I8). It happens before the official start.

## 2026-11-13 · MCP server `arena mcp` (T125)

- Official `mcp` SDK 2.3.0 (`MCPServer`), stdio only (no network listener, no hosting).
  Four read-only tools over a snapshot of the ledger loaded at start; tools carry the
  read-only annotation. SQL: a single SELECT/WITH statement, at most 200 rows, DuckDB
  external access off and the configuration locked after loading (tested: `read_csv` of
  a local file fails, `SET` is refused).
- The leaderboard tool scores every resolved question, rehearsal included, and says so;
  the site's headline boards keep the official-record rule.
- Installed by CI (`requirements/mcp.txt`); tested in-process and over a real stdio
  subprocess with the SDK's own client.

## 2026-11-13 · The game and the first JavaScript (T130)

- One self-hosted `static/app.js` (vanilla, no dependencies) for `play.html` only, per the
  SPEC 11 amendment. The game data is embedded as a JSON data block (never executed),
  so the page works from `file://` and under `script-src 'self'`; `data/game.json` is
  also written for other consumers. Without JavaScript the page shows a static table of
  resolved questions and every forecast.
- Decks: live resolved questions with every forecaster's published probability; and a
  practice deck of 60 past days from the golden evaluation set against the base rate,
  labelled practice everywhere (not a record, not a score). Scores stay in memory.
- CSP meta on every page: `default-src 'self'; script-src 'self'; style-src 'self'
  'unsafe-inline'` (a few templates use inline style attributes for bar widths). The
  accessibility checker injects axe with Playwright's `bypassCSP`, a test-only setting.
- `make a11y` also plays one round per deck in Chromium, checks the no-JavaScript
  fallback and fails on any request that leaves the site.

## 2026-11-13 · Question page data chart (T131)

- The chart is drawn from the morning snapshot (`snapshots/<domain>/.../morning_context`),
  so it shows exactly the as-of data the forecasters had, plus the observed value once
  resolved. Server-side SVG with a title, a description and a data table (no script).
- Per domain: power (the asked daily statistic, threshold), weather (the asked variable;
  both cities for duels, no threshold line), attention (daily views, threshold), markets
  and crypto (the rate or price series only: those questions are about changes, so no
  level threshold or observed level is drawn, which would mislead).
- The trace panel (T123) and previous/next links within the same topic complete the page.
  The retrieved similar questions (T120) are not shown: the tool's results are not
  stored (only call metadata), and recomputing them at build time could differ from what
  the agent saw.

## 2026-11-13 · Leaderboard matrices and sortable tables (T134)

- Skill-by-topic heatmap and a head-to-head matrix (row minus column, paired Brier
  differences with day-block 95% intervals, coloured only when the interval excludes
  zero). Display only; the boards and their wording rules stay the verdict (SPEC 10).
  Cells with fewer than 10 questions stay gray and say "few" or "–".
- Colours: the diverging blue/red pair and neutral grays of the dataviz reference
  palette (light #f0efec, dark #383835), three steps per arm mixed from the neutral
  towards each pole; contrast checked with the palette validator's WCAG function: every
  step is at least 5:1 against its text colour (#10162a in light, #ffffff in dark). The
  sign and the number are printed in every cell, so colour is never the only cue.
- Sorting is progressive (buttons added by app.js, `aria-sort` set); without JavaScript
  the tables are complete, just unsorted. Checked in Chromium by `make a11y`.
- Not done here: the cost-vs-accuracy scatter for LLMs from the roadmap; the LLM page
  already shows cost per forecaster next to the scores (proposal for later).

## 2026-11-13 · Home and global polish (T137)

- `app.js` now loads on every page (deferred, self-hosted, CSP `script-src 'self'`) for:
  a countdown to the 09:30 UTC lock from the visitor's own clock, a search box on the
  question archive, and a theme toggle (auto/light/dark) kept in memory only, so it
  resets on every page load: remembering it would need storage, which the site does
  not use. Without JavaScript: a static lock sentence, no box, no toggle.
- The CSS dark tokens now apply under `prefers-color-scheme: dark` unless
  `data-theme="light"`, and always under `data-theme="dark"`.
- Sticky header; a 1200x630 `og:image` (`static/og.png`, rendered once from an HTML card
  with Playwright) with an absolute URL.

## 2026-11-13 · Methods, Guide, Data depth and the notebook (T138)

- Methods: a worked scoring example (made-up forecasts, real arithmetic) that shows one
  overconfident miss outweighing two good calls. Guide: a five-command verification
  walkthrough. Data: a data dictionary generated from `analytics/sql.py` (a test fails
  if a column is undocumented).
- `notebooks/explore.ipynb` uses pandas and DuckDB on the open Parquet files. It is
  committed without outputs and executed in CI (`make notebook`, nbclient) on the offline
  e2e export, which is fixture data, so no fixture result is ever committed or published.
  Polars from the roadmap was left out: it is not a project dependency and nothing is
  listed that the code does not use. New pins in `requirements/nb.txt`.

## 2026-11-13 · Streamlit dashboard (T143)

- `apps/dashboard/streamlit_app.py`: topic and forecaster filters, Brier by forecaster, a
  running-average chart, a calibration table and skips, computed with DuckDB and pandas
  from the four open Parquet files. It reads `ARENA_DATA_DIR` (local) or
  `ARENA_DATA_URL` (default: the published site's data folder), so it needs no secret.
- Tested in CI with Streamlit's `AppTest` on the offline e2e export (renders, filters).
  Hosting (for example Streamlit Community Cloud) needs an account, so it is the
  owner's step (H19). The site links to it only when `ARENA_DASHBOARD_URL` is set.
- Pins in `requirements/dashboard.txt`; `apps/` is now linted.

## 2026-11-13 · REST API and Docker compose (T150)

- `arena api` (FastAPI): /health, /questions (filters), /questions/{id}, /leaderboard
  (per topic; official record once it starts, else rehearsal with its label) and /sql
  (one read-only SELECT via the same locked DuckDB as `arena mcp`). Response models are
  the static JSON API's pydantic models, so both APIs share one schema. OpenAPI at /docs.
- Read-only snapshot loaded at start; no writes, no auth needed, nothing hosted: it runs
  locally (`docker compose up`) and in CI, where the image serves the offline e2e ledger
  and curl checks four endpoints, including that a DROP statement gets 400.
- `requirements/api.txt` (uvicorn; FastAPI was already pinned through MLflow).

## 2026-11-13 · Kubernetes manifests validated on kind (T151)

- `deploy/k8s/`: a Deployment and Service for the read-only API (probes on /health,
  resource limits, no privilege escalation) and a CronJob mirroring the 12:30 UTC
  resolve slot with `concurrencyPolicy: Forbid` (one ledger writer, as in Actions).
- A CI job creates a throwaway kind cluster (helm/kind-action v1, version checked from
  the action's tags: v1.15.2, default kind v0.33.0), loads the image, applies the
  manifests, waits for the rollout, curls the API through the Service and runs the
  CronJob once (offline e2e ledger + `ledger verify`).
- First kind run failed (CrashLoopBackOff): Kubernetes injects service-link variables
  such as `ARENA_API_SERVICE_HOST` for a Service named `arena-api`, and the settings
  reject unknown `ARENA_*` keys by design. Fixed with `enableServiceLinks: false` on both
  pod specs and a Service name outside the prefix; the strict settings check stays.
- Stated everywhere as "validated in CI, not hosted": production scheduling stays on
  GitHub Actions (free); a hosted cluster would cost money (S1, owner rule).

## 2026-11-13 · dbt models over the open data (T152)

- `analytics/dbt/`: dbt-duckdb project. Sources are the four public Parquet files
  (`meta.external_location`), staging views, `fct_scored_forecasts` (clipped Brier per
  resolved forecast) and two marts (daily scores; forecaster x topic). Tests: unique and
  not-null ids, accepted values (domains, outcomes, skip reasons), a foreign key from
  forecasts to questions. `dbt build` runs in CI on the e2e export (21 of 21 pass).
- dbt runs in its own virtual environment (`requirements/dbt.txt`): dbt-common needs
  python-dateutil<3 while the main pins use 4.x. DuckDB is pinned to the same 1.5.6, so
  both read the same files. This file is left out of the combined pip-audit, because the
  combined resolution would conflict by design.
- The Data page "reads the marts" by executing the same mart SQL files in DuckDB at site
  build (`ref('stg_x')` resolves to the table `x`), so the published numbers come from
  the dbt definitions without making dbt a dependency of the daily jobs. A unit test
  checks that the marts agree with the scoring code (clipping included).

## 2026-11-13 · Airflow DAGs mirroring the jobs (T153)

- `orchestration/airflow/arena_dag.py`: three Airflow 3 DAGs (morning, resolve, weekly)
  that run exactly the CLI commands and the UTC schedules of the GitHub Actions
  workflows, sharing one pool so only one job writes the ledger (like the shared
  concurrency group). The morning run times out at the 09:30 lock as a second guard;
  the lock itself is enforced inside `arena daily morning`.
- Validated, not deployed: a CI job installs Airflow 3.4.0 with Airflow's official
  constraints file in its own virtual environment and parses the DAGs with DagBag
  (no import errors; task order, schedules and pool checked). A unit test in the main
  suite checks that every DAG command also runs in the matching workflow. Production
  scheduling stays on GitHub Actions (free; a hosted Airflow would cost money).
- API taken from the installed package (`airflow.sdk.DAG`, the standard provider's
  `BashOperator`, `airflow.models.dagbag.DagBag`), as recorded in SOURCES.

## 2026-11-13 · German summary (T141)

- `de.html` with `<html lang="de">` (the shared English header and footer carry
  `lang="en"`), linked as "Auf Deutsch" (hreflang) from every footer, plus a German README
  section. Live counts come from the ledger; the page states that a native speaker has
  not proofread it yet (H17), and repeats the "research project, not advice" notice.

## Proposals for the human

Ideas outside the specification. The agent lists them here and does not build them.

- **Audio input (owner request 2026-11-28, not built).** The Claude Messages API has no audio input
  (SOURCES, 2026-11-28). Audio would need a transcription provider (an account, cost and terms: S2, AGENTS 3) and a
  topic with public audio and no personal-data problem; none of the five domains has one. Video can only be sent as
  still frames. Needs a human decision (H54 covers real weather imagery; there is no audio item).
- **Open public participation ("players vs AI vs ML"), owner question 2026-11-12.** Today
  anyone in any country can *view* the site; nobody can *submit* forecasts. A free design:
  (1) the owner creates a Google Form (nickname, consent checkbox, one probability per
  question) whose responses sheet is published as CSV; (2) questions are published the
  evening before (about 18:00 UTC) instead of 05:30, so every time zone gets a window
  before the 09:30 UTC lock; (3) a pre-lock run (about 09:00 UTC) reads the CSV, keeps only
  answers time-stamped before the lock, and writes them to the ledger as player forecasts
  under a random player id; (4) the site gets a players' leaderboard on the same
  questions and scoring rules as the AI and ML forecasters, with a minimum number of
  answered questions before a player is ranked. The ledger stays the database (git +
  hash chain), DuckDB/Parquet serve the analysis; no server or paid database. Needs:
  owner decision (changes SPEC 4 timing and SPEC 8's forecaster list), the owner's form,
  a privacy notice and consent text (GDPR: nicknames are personal data; ledger entries
  cannot be erased later, so players must be told before joining), and an anti-spam
  rule (e.g. one entry per nickname per question, latest valid answer counts).
- **Human panel published only as an aggregate (GDPR).** The ledger is append-only and
  public, so a panel member's pseudonymous entries could never be erased (GDPR Art. 17).
  Safer: write only the panel median per question (the `human_panel` forecast) to the
  public ledger, and keep individual answers out of it (in the owner's form tool, which
  can delete them). Needs a human decision before T092.
- **Template-level base rate for attention.** SPEC 8.1 defines `base_rate` per template
  and entity. For attention the entity is an article that rarely repeats, so `base_rate`
  is always 0.5 there. A template-level variant (same template, any article) would be a
  more informative baseline. Needs a human decision because it changes a SPEC 8 rule.
- **Panel timing (needed before T092).** The batch is sealed by the first morning run
  (~05:30 UTC, SPEC 6), which is also when questions appear, so panel answers given before
  the 09:30 lock cannot join the sealed batch. Options: (a) panel members forecast the
  *next* morning's questions announced the evening before (needs questions generated
  earlier: changes SPEC 4); (b) add a pre-lock run (~09:00 UTC) that appends panel
  forecasts and only then seals (changes when the seal is written; seal still before lock);
  (c) keep the panel out of the batch and publish it as a separate, clearly labelled
  record. The agent recommends (b) with a hard rule that a late run writes nothing.
- **More interesting questions for people to vote on (owner request, 2026-11-12).** The
  owner finds the current questions dry for a human audience. Ideas, in order of how little
  they disturb the record. All need a human decision; any new question type is a new
  template (or `template_version`) added before the official start (SPEC 2.9), never a
  change to an existing one.
  1. *Plain-language titles* (no rule change): every question page already has a
     machine-made title; add a one-line human title such as "Will Berlin hit 20 °C
     tomorrow?" next to the exact resolution rule. The resolution rule stays the source of
     truth.
  2. *"Question of the day" for the panel* (needs the panel timing decision above): pick
     3-5 questions a day for people, chosen by a fixed rule written before the batch
     (e.g. the attention question with the largest recent jump, the closest-to-50/50
     weather question by the `ml` forecast) so the choice cannot be tuned on outcomes (I8).
  3. *Head-to-head weather questions* (new template): "Will Berlin be warmer than Munich
     tomorrow?", "Will it rain more in Hamburg than in Frankfurt?". Same stations and
     source as today.
  4. *Event-style weather questions* (new template): first frost, snow, a "tropical night"
     (minimum >= 20 °C), wind gusts above a storm threshold, from the same DWD data.
  5. *Wikipedia head-to-head* (new template): "Will article A get more views than article B
     tomorrow?" for two trending, non-person articles. Same source and person filter.
  6. *US stock index* (H08): researched 2026-11-12; no free source found whose terms clearly
     allow automated use and publication (S&P index values on FRED are marked
     "reproduction prohibited without prior written permission"). Only with written
     permission from the index owner, which only the human can request (S2).
  The agent recommends 1 now, 2 together with the panel, and 3-4 as the first new
  templates before the official start, because they reuse verified sources.
- **Money-related topics with a usable source (researched 2026-11-12, owner asked for
  topics like stock prices).** Search results only, official terms still to be read
  before building; each needs an account or key, which only the human can create (S2):
  1. *Bitcoin / crypto prices* via CoinGecko: the free Demo plan allows display with
     attribution ("Powered by CoinGecko API"); redistribution of the API itself is not
     allowed. Questions like "Will Bitcoin be above $X at 00:00 UTC on D?". Needs a free
     CoinGecko account and key.
  2. *German fuel prices* via Tankerkoenig (MTS-K data, labelled CC BY 4.0, older AGB
     forbid passing on raw datasets): "Will average diesel in Berlin be above X €/l on D?".
     Needs a free API key; confirm the current terms with Tankerkoenig first.
  3. *Stock prices (US, India, Germany)*: not usable. Index and exchange data (S&P,
     Nasdaq, NSE, DAX/STOXX) need a licence or written permission. Single stocks such as
     Google (Alphabet) are exchange data with the same problem. Publishing daily
     probabilities about named listed shares could also count as an "investment
     recommendation" under the EU Market Abuse Regulation (Art. 20), with disclosure
     duties; get legal advice before ever doing it.

## 2026-11-13 README results and skills are generated (T142)

- Context: T142 asks for a results table and a skills list in the README; hand-typed numbers
  would drift from the model cards (I5).
- Decision: `scripts/readme_sections.py` rewrites two marker blocks from `docs/models/*.md`
  (backtests, labelled as such) and from `arena.site.recruiters.PROOFS`; a unit test runs
  `--check`, so `make check` fails if the README is stale. No live numbers are in the README
  yet (the official record has not started). Screenshots are of the offline demo build and
  say so.
- Alternatives: `arena report cv` output pasted by hand (drifts); live leaderboard in the
  README (empty until the official start; the site already shows it).

## 2026-11-13 Evening publication of questions (T160)

- Context: the players' leaderboard (Phase 6) needs questions public well before the
  09:30 UTC lock; at 05:30 UTC most of the Americas are asleep.
- Decision: a new `evening` job (18:00 and 19:30 UTC on B-1, workflow `evening.yml`)
  publishes batch B's questions; the morning job only fills domains the evening missed and
  runs every forecaster as before. The lock, question texts and resolution rules are
  unchanged. Because thresholds are computed from data as of the evening (for example the
  Wikipedia reference day is a day older), evening questions are `template_version` 2;
  the version is derived from `created_at < batch day`, not from a flag, so it cannot be
  wrong. Methods shows a template-version table (SPEC 2.9 changelog). The evening job is
  refused before 16:00 UTC (the day-ahead auction for B is published around noon UTC) and
  on any day other than B-1. Its run manifest and health report count towards the
  clean-day rule: a failed evening run makes that day not clean (the stricter reading).
  The official record has not started (`ARENA_OFFICIAL_START_NOT_BEFORE` is 2099-12-31),
  so no official question changes version.
- Alternatives: run forecasters in the evening too (rejected: less data, and it changes
  every forecaster's information set); move the lock (rejected: the task says lock
  unchanged, and the lock must stay before the noon auction).

## 2026-11-13 Public players' intake (T161)

- Context: the players' leaderboard needs people's forecasts in the record, with the same
  forecast-before-lock guarantee as the machines, without collecting personal data.
- Decision: a `players` job (09:00 and 09:15 UTC, `players.yml`) reads the published form
  CSV (`ARENA_PLAYERS_CSV_URL`) and appends to a new ledger family `players/B.jsonl`. It
  cannot go into `forecasts/B.jsonl`, which the batch seal makes immutable at about
  05:30. Each player is `player_` + 8 hex of SHA-256 of a random player code (no
  nicknames or emails are read); consent must be `yes`. The latest valid row submitted
  before the run counts; once written, a forecast is never replaced (append-only), so a
  change of mind after the first intake does not count. `ledger verify` checks these
  forecasts against the lock like any other, and `verify --git` checks their commits.
  The scoring loader reads only `forecasts/`, so players never enter the machine boards
  (I4-style separation); T162 adds their own board, with at least 10 resolved answers
  before a player is ranked.
- Alternatives: nickname-derived ids (rejected: guessable from the nickname, personal
  data); HMAC with a secret salt (rejected: needs a new secret and players could not find
  themselves); replacing earlier records (rejected: I2).

## 2026-11-13 Anthropic adapter re-sends content blocks exactly (bug fix)

- Context: the first live morning run recorded `error` skips for every sampled `agent`
  question: the API rejected the replayed assistant turn because a thinking block was
  modified (our serializer dropped null fields).
- Decision: re-send `block.to_dict()` (the SDK's exact wire form). This is a bug fix, not
  tuning (I8): no prompt, model or threshold changes, and it was found from an API error,
  not from any outcome; the version strings stay the same. The recorded skips remain.

## 2026-11-13 Frequent scheduled runs behind a due-gate (T180)

- Context: on the first live day GitHub started every scheduled run about 8 hours late:
  both morning runs (05:30, 07:00) started after the 09:30 lock, so the batch exists only
  because of a manual run; the 18:00 evening run had not started by 19:29.
- Decision: schedule morning hourly 00:15-08:15 UTC, evening hourly 16:00-23:00, resolve
  every 3 hours, players at 08:40/09:00/09:15. A small `gate` job runs
  `arena schedule due --job <job> --sync` (pure function of clock and ledger) and the
  real job runs only when there is work; manual dispatches always run. Gate-only runs
  write nothing to the ledger. The lock and every job's own rules are unchanged.
- Consequence: forecasts can be made earlier than 05:30 (as early as 00:15) when GitHub is
  on time. That is still before the lock (I1) and the time is recorded on every forecast;
  the information set is whatever was public then (I3). With the shared concurrency
  group, a newer queued run can replace an older pending one; the frequent schedule makes
  that harmless.
- Alternatives: an external scheduler calling `workflow_dispatch` (needs an account,
  human item); moving the lock (rejected: SPEC and the noon auction).

## 2026-11-14 T190 result: caching and structured outputs both stay off live

- Same golden set (12 items, seeded), same model, run on 2026-11-14 00:52 UTC; results in
  `evals/results/eval-20261114T0052-{text,structured}.json` (both runs started in the same
  minute and share a run id; the file names tell them apart, and the harness now ids runs
  to the second). The page and `docs/interview/numbers.md` show every figure.
- **Structured outputs** (schema-constrained answers, version suffix `|so`): the first
  attempt (2026-11-13) failed on every call because the schema sent to the API carried
  `minimum`/`maximum`/`maxLength`/`maxItems`, which the API does not accept; fixed by
  sending a schema without them (`anthropic_schema()`; ranges are still checked after the
  call). The second attempt ran. It was not better: `llm_context` first-try valid JSON fell
  to 83% (two answers needed a repair, a rule the schema cannot express) and its Brier score
  was higher than in the text run; `llm_plain` was also higher. With 12 items none of this
  is a ranking (intervals include zero), but there is no evidence for switching. It stays
  off live; the capability and its tests stay in the code, labelled as evaluated.
- **Prompt caching** (automatic): for these one-shot calls each prompt differs, so almost
  everything was written to the cache (billed at 1.25x) and little was read back. Against
  the earlier uncached run on the same sampled items (`eval-20261113T1206`) the estimated
  cost of `llm_context` was higher and `llm_plain`'s about the same (both runs of
  2026-11-14 used the cache). The Brier scores of identical configurations also differ
  between runs, which shows how much noise 12 items carry. Off by default in the morning
  and eval workflows (`ARENA_LLM_CACHE=0`); the eval workflow has a `cache` input to
  re-measure. It may still pay for the multi-turn agent loop, which has not been measured.
- Two metric bugs found on the way, both fixed: an all-errors run reported 100% valid JSON
  (provider errors now leave the denominator), and result files did not say why a call
  failed (rows now carry the first 300 characters of the error).

## 2026-11-14 OTLP/JSON export and a Polars cell (T191)

- OpenTelemetry: the call spans (T123) are also published as OTLP/JSON (`data/otlp/`, one
  file per batch day, `llm/otlp.py`), written by hand against the OTLP specification and the
  GenAI conventions (docs/SOURCES.md) instead of adding the OpenTelemetry SDK: the spans
  already exist, the export is a pure function of them (deterministic ids), and no new
  dependency is needed. The site says "OTLP/JSON export", not "OpenTelemetry
  instrumentation", because nothing is instrumented through the OTel SDK.
- Polars: one notebook section recomputes the Brier table from the Parquet files and fails
  the CI notebook run if it disagrees with DuckDB. Pinned in `requirements/nb.txt` only
  (notebook extra; not in the core lock), installed by the CI a11y job that runs
  `make notebook`.


## 2026-11-15 Audit repairs (T193)

The owner requested implementation of the audited handoff. Preserve ledger bytes,
question meanings, clipping/statistical thresholds, the promotion rule and the owner-controlled
official not-before date. Repair missing execution paths and enforce the registered coverage
and evidence requirements. Do not backfill historical ML forecasts.

- ML inference uses each domain's promoted champion; unavailable or invalid artifacts produce
  explicit skips. Candidate inference failures disqualify that candidate on the fixed evaluation
  population instead of deleting questions for healthy models.
- Missing required common-set members make the headline incomplete. Hypotheses with absent
  comparisons or inconclusive evidence remain undecided; no equivalence margin is introduced.
- Public SQL exports omit excluded resolutions but retain source revisions' first outcomes,
  matching the canonical scorer. APIs preserve that outcome and expose revision diagnostics.
- Provider refusals carry structured usage to the guard. Unreported attempts reserve their
  estimated input plus full output cap in a separately named reserved_tokens field, while
  unreported_requests distinguishes this from provider-reported zero usage. Cache and reserved
  tokens count after restarts. Production adapters disable hidden retries; explicit compatible
  adapter retries reserve allowance for all possible attempts and report actual attempts.
- Workflow completion evidence is recorded independently from application manifests so missing
  setup/finalization and deployment failures cannot be assumed healthy. Historical ledger
  records remain readable and are never rewritten to add new fields.

## 2026-11-19 T220: backtest slices without negative-price days

- Context: the audit asked for Brier by template, season, holiday and negative-price days.
- Decision: `arena.backtest.slices` splits the stored power backtest records by template, month of
  the target day and target-day type (weekday, weekend, German national holiday), pairs `ml` with
  `persistence` on the same questions and uses the existing day-block bootstrap. Negative-price days
  are left out: the stored records do not carry realised prices, and re-reading the source data
  would add a second data path to a backtest card. Slices under 20 questions are never described.
- Alternatives: re-running the backtest with price metadata (rejected: changes the committed run);
  a combined season variable (months are finer and need no extra rule).
- Note: `docs/models/power-slices.md` is generated by `scripts/slices.py`, and a unit test checks
  that the committed card equals what the stored run produces.

## 2026-11-19 T222a: no SMARD forecast-vintage archive yet

- Context: the audit proposed archiving SMARD wind, solar and load forecasts with their fetch
  time so that a leakage-safe renewables ablation becomes possible.
- Finding: the questions lock at 09:30 UTC on batch day B and ask about delivery day B+1. The
  SMARD forecast series (123, 3791, 125) showed no values for B+1 at 16:06 UTC on B, and the
  latest chunk's `created` time (17:06 UTC the day before) suggests a daily update in the
  afternoon. One observation, not proof. If true, the target day's forecast does not exist
  before the lock, so it cannot be a feature, and an archive fetched in the morning would only
  hold forecasts for B. The spec lists no forecast load series either.
- Decision: do not build the archive as specified. T222b first measures the publication time
  (7 days of manifest warnings, no new ledger family, no model change). I8 stays intact.
- Alternatives: archive anyway (stores data the lock rule forbids using); move the lock later
  (changes the research design; owner only).
- Proposal for the owner: if D+1 forecasts turn out to appear only after the lock, drop the
  "missing renewables" caveat from the pitch and say instead that the target-day renewable
  forecast is not available before the lock, which is why the model uses calendar and price lags.

## 2026-11-19 T220: the slice-card reproduction test skips without the stored run

- Context: CI failed on the first slice PR because the test re-reads `backtests/<run>/forecasts.jsonl`,
  which is git-ignored and exists only on the machine that ran the backtest.
- Decision: the byte-for-byte check of `docs/models/power-slices.md` against the stored run now skips
  when the run is missing. CI still checks that the card names the same run as `power.md` and holds
  all three tables. Backtest runs stay uncommitted (I4: they live in their own place).

## 2026-11-19 T090/T093: the ensemble is built, tested and inactive by rule

- Context: SPEC 8.6 asks for a logistic regression on the other forecasters' logits plus domain
  indicators, retrained weekly on official-record forecasts only, active from 300 resolved
  common-set forecasts.
- Decision: `forecasters/ensemble.py` takes the common-set members (`COMMON_GROUP`) as features
  (probabilities clipped to [0.01, 0.99]) and one indicator per domain. The model for a week is fitted
  from rows of batch days up to 2 days before that ISO week's Monday and from the official start on,
  so rehearsal days never train it and every training outcome was known at the fit. A question
  becomes a row only if every member forecast it. The job passes the forecasts already written for
  the same question as `ctx["peer_forecasts"]`; the ensemble is listed last. A missing member or an
  unseen domain is a `model_missing` skip. Below the threshold it is simply not registered (inactive is
  not a failure), so the health roster is unchanged until it has run once.
- Alternatives: fit at forecast time on everything resolved so far (rejected: not weekly, and it moves
  daily); include `persistence` and the local/graph LLMs (rejected: not in the registered common set,
  and sampled forecasters would shrink the training set).
- Status: it cannot activate until the owner sets the official-start date, so T093 waits.

## 2026-11-19 T222b / T223b: measurement step and agent variant in the eval

- The SMARD probe only reads and prints; it adds no ledger family and feeds no model (I8). It runs
  after the morning and evening jobs with `continue-on-error`, so it can never fail a job.
- The eval agent has series and base-rate tools only: a replay of a past day has no as-of news or
  Wikipedia snapshot, and offering today's news would leak (I3). Its result will be labelled that way.

## 2026-11-19 T230: website usability decisions

- Race chart: only from 7 days of results (fewer points are noise); three coloured lines (ML model, base rate,
  best AI forecaster), the others grey; values in a sorted legend instead of colliding end labels; separate phone layout.
- Home: six cards chosen by `pick_cards` (most forecasters answered, then most disagreement, spread over topics);
  rows with no forecast replaced by one line. Display only; no number changes.
- Leaderboard: reordered and folded; the statistics and labels are unchanged. The "supported" wording under a
  "too early to tell" label is left for the owner (H25, SPEC 10).
- Public text no longer names owner items (H15, H20); the Status schedule describes the real gated hourly runs.
- Tests: browser checks for chart text (inside its picture, at least 10.5 px as rendered), the archive state filter and
  page width; the leaderboard heatmap test opens the disclosure first.


## 2026-11-20 T232: page polish keeps one component set
- Context: owner found the reference pages (Backtests first) "very basic": default-styled contents links, stuck-together paragraphs, a duplicated link list.
- Decision: restyle shared components only (contents chips, callout `.banner`, `.prose-card`, `.chips`, card spacing) instead of a new layout per page; at-a-glance chips on model cards are copied from the card text (`cards_page.card_stats`), never computed or typed, and absent when the card lacks them (I5).
- Alternatives: a dark hero on every page (rejected: competes with the home hero and adds height); hand-written summaries per card (rejected: numbers could drift from the card).

## 2026-11-20 T233: spacing is a zero-specificity layer, not per-page margins
- Context: boxes touched wherever a template forgot a margin (home, recruiters, findings, play).
- Decision: `:where(main > .wrap, .game) > * + *` and the same inside cards give every block the same gap, and any component that sets its own margin still wins; a browser audit (`tools/a11y/layout.js`) keeps it that way.
- Rejected: a sticky contents rail for long pages (narrows tables and the six-step diagram; the chip list is compact enough); rewriting each template's margins one by one.

## 2026-11-21 T234: dates are wrapped in the built HTML, not in the templates
- Context: tables broke dates and model versions at their hyphens ("2026-" / "11-21").
- Decision: one post-processing pass (`site/typography.nowrap_dates`) wraps ISO dates in the page body text in a no-break span; attributes, the head and scripts are never touched, and tests that compare page text strip the span.
- Rejected: non-breaking hyphens in the text (changes what is copied and searched), per-template spans (easy to miss).

## 2026-11-21 Experiments lab approved by the owner (Phase 14)
- Context: the owner asked to add fine-tuning (QLoRA) and other techniques used in industry, so a hiring manager sees broad experimentation; the repo rules ask for owner approval for features outside the SPEC (AGENTS.md section 3).
- Decision: the owner approved the plan in chat on 2026-11-21: GPU work on a free Colab T4 that the owner starts; up to about US$2 in total for paid Claude calls (distillation labels, LLM-as-judge), each as a capped manual run; the full program; a new Lab page plus model cards. SPEC section 17 adds the lab rules L1 to L7. Standing approval 2 in CLAUDE.md does not cover non-forecast API use, so H27 must be ticked before those two workflows are committed.
- Alternatives: a smaller top-5 program (rejected by the owner); results in docs only (rejected: the owner wants a Lab page).

## 2026-11-21 T244: fine-tuning with a small in-house loop, not TRL
- Context: the plan named TRL's SFTTrainer. The target here is a single answer token (YES or NO), so supervised fine-tuning is a binary cross-entropy on the logit difference of two tokens.
- Decision: a 100-line loop in `arena.lab.finetune.train` (PyTorch plus PEFT); no TRL. It is unit-tested on CPU with a tiny random Qwen2 model, avoids TRL's frequently changing API, and keeps the memory low by asking the model for logits at the last position only (`logits_to_keep=1`). New dependency: `peft==0.22.0` (Apache-2.0) in `requirements/lab.txt`; `bitsandbytes` is installed only in the Colab notebook.
- Alternatives: TRL SFTTrainer (more moving parts for a one-token target), Unsloth (not needed, adds a dependency), full fine-tuning (does not fit a 16 GB T4 for 1.5B: about 18 GB for weights, gradients and Adam states).
- Note found while building: the live prompts are about 2,300 Qwen tokens (numbers tokenize into many tokens), twice the first estimate, so the pre-registered run trains on 2,000 rows and uses a 2,560-token limit.

## 2026-11-21 The lab goes live (Phase 15): owner decisions
- Context: the owner asked that the fine-tuned model and the other lab techniques run as real forecasters, not only as separate experiments ("all these things can be deployed in this project").
- Decision (owner, in chat): (1) the fine-tuned model runs live as `llm_local_ft` whatever its backtest result is, frozen and pre-registered, labelled experimental; (2) the daily LLM token cap goes from 150,000 to 300,000; (3) all lab techniques also run live: cascade router, agent with hybrid retrieval and guards, weekly challengers (global LightGBM, Chronos-2), live monitoring on Status. SPEC 17 L1 is amended and the shadow-forecasting tasks T249 and T263 are superseded.
- Integrity: integrity rules I4 and I8 stay. Backtest first, then freeze the version and go live, as `ml` did; the model is trained on replayed days up to 2026-06-30 only. New forecasters have their own ids and versions, stay out of `COMMON_GROUP` and the ensemble, and follow the same sample, skip and budget rules (I6).
- Alternatives: keep everything offline (rejected by the owner); go live only if the backtest is not worse than `llm_local` (rejected by the owner: a loser is also a result).

## 2026-11-21 T272: three more series colours
- Context: the chart palette had eight validated slots; the three experimental forecasters need their own.
- Decision: slots 9 to 11 (teal, brown, olive; light and dark values) added to the stylesheet. They have not been checked for colour-blind separation like slots 1 to 8, so the forecaster name is always written next to the line (legends and labels), never colour alone.

## 2026-11-21 Monthly retrain of `llm_local_ft` on the owner's Mac
- Context: the owner asked why the fine-tuned model is not retrained automatically and chose their own machine (MacBook Air M5, 16 GB) with a monthly schedule over paid GPUs. Colab cannot be scheduled.
- Decision: retrain rule pre-registered in `lab/prereg/qlora-retrain.md`: replayed data only, promote only if not worse on a held-out window, promotion is a PR the owner merges. The Mac recipe is MLX LoRA (bitsandbytes is CUDA-only), accepted only after a smoke run.
- Alternatives: paid GitHub GPU runner or rented GPU (needs spending and an account, not pre-approved); daily Colab (manual); retrain weekly (versions too short-lived to evaluate).

## 2026-11-21 T277: ONNX export of the LightGBM power models
- Context: serving parity for the deployed container, no joblib or LightGBM needed at inference.
- Decision: `forecasters/onnx_power.py` exports `power-lgbq` and `power-glgbq` with onnxmltools 1.16.0 (Apache-2.0) and serves with onnxruntime 1.31.1 (the version rag.txt already pins) (MIT); `POST /predict/power` in the API (503 without `ARENA_ONNX_DIR`). New files `requirements/onnx.txt` (export, CI) and `requirements/serve.txt` (runtime, Docker). Parity tolerance 1e-4 (float32 trees give about 1e-6 on quantiles), not 1e-6 as first planned.
- Not done: the live champion `power-gbq` (scikit-learn HistGradientBoosting, quantile loss) does not convert with skl2onnx 1.20.0 (checked 2026-11-21, `TreeEnsembleRegressor` node cannot be built), so it stays on joblib. The ONNX hash is in the exported manifest, not yet in the weekly registry metadata; Docker CI proves the route and the runtime import, the numeric parity is proven by the unit tests in the `check` job.
- Alternatives: convert the champion by hand (risk of silent mismatch); export only to a file without an endpoint.

## 2026-11-21 T279: `experimental` input on the morning dry run
- Context: the experimental forecasters are switched by repository variables, which the agent cannot set or read; the launch plan needs a measurement of runner time and tokens before any variable is turned on.
- Decision: `morning.yml` gets a boolean `experimental` input that sets `ARENA_AGENT_HYBRID=1` only when `dry_run` is also true. A live run can never be switched on by it; scheduled runs ignore it. `llm_local_ft` is not measurable until its artefact is pinned (H26/H28).
- Alternatives: dispatching from a branch (not allowed); asking the owner to set the variable first (turns it on for live runs before measuring).

## 2026-11-21 T259: Chronos-2 as a backtest benchmark
- Context: the owner asked for the remaining lab tasks in one PR; Chronos-2 is the newer foundation model next to Chronos-Bolt.
- Decision: `ts_chronos2` joins the power time-series benchmarks (backtest only, zero-shot, revision pinned). It is not a live forecaster or a weekly challenger: the 120M-parameter weights would need a registry artefact and a per-question model call inside the lock-critical morning run, which T275b leaves open until the backtest says it is worth it.
- Alternatives: weekly challenger now (cost and risk without evidence); TimesFM (licence and CPU feasibility not checked).

## 2026-11-21 T258: the global LightGBM does not beat the champion
- Context: one LightGBM per quantile level over all five statistics (`power-glgbq`) was backtested over 365 days (run recorded in `docs/models/power-global.md`).
- Result: Brier 0.2079 against 0.1930 for the champion, difference +0.0149 [+0.0097, +0.0198], so worse with an interval that excludes zero. Not tuned (defaults, no Optuna), which is part of why it is weaker than the tuned per-statistic LightGBM.
- Decision: no live change (I8). It stays a weekly challenger; the weekly rule promotes it only if it ever scores no worse than the champion on the recent window.

## 2026-11-21 T275b: Chronos-2 is not made a weekly challenger
- Result (T259 backtest, 365 days): Chronos-2 zero-shot Brier 0.2073, Chronos-Bolt 0.2142, persistence 0.2205, champion 0.1930; Chronos-2 minus champion +0.0143 [+0.0045, +0.0235].
- Decision: it stays a backtest benchmark. A 120M-parameter model per question in the lock-critical morning run, plus a registry artefact, buys nothing while it is significantly worse. Reopen if a later backtest changes the picture.

## 2026-11-21 T284: CI `check` job timeout 15 -> 25 minutes
- Context: the push CI on the merge of PR #27 was cancelled by the job's own 15-minute limit (install about 2 min, `make check` about 13 min), so `promote` was skipped and `stable` did not advance. The same code passed on the PR run (check 13 min).
- Evidence (local, 763 tests, 8 min): the slowest tests are the weekly-job tests in `tests/unit/test_weekly.py` (9 tests, about 3.5 min together), then the ONNX, global-LightGBM and SHAP model tests (8-12 s each); the new lab tests are not the cause.
- Decision: raise only the `check` job limit to 25 minutes. No tests removed or weakened. Splitting or slimming `test_weekly.py` is a possible later proposal.
- Alternatives: delete slow tests (rejected: loses coverage); run tests in parallel (needs `pytest-xdist`, a new dependency).

## 2026-11-22 T245/T246: the QLoRA run is evaluated from its Colab scores; GGUF parity missed the limit
- Context: the owner ran the notebook on a free T4 and published release `lab-qlora-r1` (GGUF SHA-256 checked against the release digest). The first real llama.cpp scoring run exposed a bug in `LlamaScorer` (it read a per-position logits table that llama-cpp-python only fills with `logits_all`); it now reads the last token's logits and a regression test covers it.
- Decision: no `lab-eval.yml`. The Colab score files already contain per-question probabilities for all four variants, so `arena lab ft-eval` builds the result on identical items (paired day-block intervals against the untuned model, the base rate and the `ml` backtest). The GGUF is checked on a subset (`arena lab ft-parity`, every 9th test row, 31 rows).
- Result: pre-registered H-FT1 holds (tuned beats untuned), H-FT2 holds (does not beat `ml`), H-FT3 does not hold on the subset (Brier +0.0123 against a 0.005 limit; 31 rows is noisy, margin correlation 0.62). The tuned 1.5B model is also worse than the base rate; the 0.5B LoRA model is better than the 1.5B QLoRA model. Reported as is; nothing was tuned after seeing it.
- Open: whether the GGUF goes live as pinned, is first calibrated on its own validation margins (a few hours of CPU in a manual workflow), or waits (H32). The Colab run used transformers 4.57.6, not the pinned 5.22.2; the card says so.

## 2026-11-22 T246b: calibrate the GGUF on its own validation margins (owner chose option b)
- Decision: a manual workflow `lab-eval.yml` scores all validation and test rows with the pinned GGUF on four parallel free runners (each about 200 rows at about 30 s per row) and prints each shard's margins in its log; `arena lab ft-calibrate` merges them and refits the Platt map on the validation margins only (rule L3), reporting Brier of the old and the new map per split. Dispatch happens from `main` after the PR is merged (one dispatch, no secrets, no ledger write). The new map is pinned in a small follow-up PR, which changes the version string.
- Why logs and not artifacts: the artifact download action's current major version was not looked up (AGENTS.md section 7) and the agent cannot download workflow artifacts here; log lines avoid both.
- The result is reported whichever way it goes; going live still waits for the owner's reply after seeing it (H32).

## 2026-11-22 T271: `llm_local_ft` goes live now (owner decision)
- Context: the owner decided twice that the fine-tuned model runs live whatever its result ("whatever the backtest result", then "you can also go live fine tuned model" after seeing the evaluation: worse than the base rate, GGUF parity missed the limit).
- Decision: `ARENA_LLM_LOCAL_FT` defaults to `1` in `morning.yml`, so it publishes from the first morning run after the merge, with the pinned Platt map (fitted on the Colab margins). It is experimental, in no headline board and not in the ensemble; every failure (missing runtime, download, hash, load, time budget) is a `model_missing` or error skip with a reason, never a default probability (I6). The model is frozen (I8): when T246b pins a map calibrated on the GGUF's own validation margins, that is a new version string with its own record, decided before the live results of the old one are looked at.
- Honest expectation, written before the first live day: its live Brier will probably sit near or above the base rate and well above `ml`; the live board will say so.
- Switch off: set the repository variable `ARENA_LLM_LOCAL_FT` to `0` (the agent cannot change repository variables).

## 2026-11-22 T246b: the first lab-eval run failed because the scoring runners have no PyTorch
- Context: all four shards of `lab-eval.yml` (run 45008783161) failed in under a second at `arena lab ft-score`: `ft_gguf.py` imported `finetune.train`, which imports torch at module level, and the shard jobs install only the lock and local-LLM requirements.
- Decision: the import moves into `calibrate()` (run locally, where torch exists). A unit test imports the whole scoring path in a subprocess with torch blocked and reads all 828 rows, so a torch import on that path fails CI. No workflow change needed; the run is dispatched again after the merge.

## 2026-11-22 Phase 16: production skills (owner decisions)
- Context: the owner showed a chart of skills in 2026 AI-engineer postings and asked for the production skills the project lacks, as used in German and US AI/ML/DS product companies.
- Decisions (owner, in chat): cloud as code and run locally (Terraform for AWS validated in CI and an S3 path tested against MinIO; no account, no spending, so labelled "not deployed"); add all of Qdrant, bandit/online learning, unsupervised learning, observability and TypeScript; LLM work: DPO preference tuning (the owner runs it on Colab), offline prompt optimisation, self-consistency and the LLM judge (paid runs each need the owner's OK). "Something else" was ticked without a named item: nothing extra is added for it.
- Rules: each new technology gets a SOURCES line (version, licence, docs checked that day) and a DECISIONS line; anything that forecasts is a new experimental forecaster id (frozen version string, no headline board, not in the ensemble); servers (Qdrant, MinIO, Jaeger, Prometheus) run only in CI jobs or `make smoke-*`, never in `make check`.

## 2026-11-22 T293: `bandit_hedge` (Hedge expert advice) replaces "reinforcement learning" with its honest form
- Context: there is no environment to explore in a forecasting benchmark, only delayed feedback on how each forecaster did, which is the expert-advice / bandit setting.
- Decision: Hedge weights per topic from the Brier losses of resolved questions at least two batch days old (a pure function of the ledger, so restartable), blend of the peers' probabilities; Thompson sampling only in the replay study. Registered behind `ARENA_BANDIT` (default off), experimental, no headline board, not an ensemble member.
- Result of the replay on the live record (5 days): better than the equal-weight mean, not better than `ml`; reported as a mechanism check with wide intervals.

## 2026-11-22 T294: two unsupervised experiments, both with negative results, published
- Anomaly detection (`ops/anomaly.py`, `lab/anomaly_study.py`): an Isolation Forest fitted on 27 days finds fewer injected faults than a robust z-score (spike 56.6% vs 100%, unit error 28.7% vs 69.7%, flat feed 1.6% vs 18.9%, repeated day 9.8% vs 10.7%; false alarms 4.1% vs 7.4%). Decision: Status shows both with thresholds fixed on 2019-2024 clean windows; nothing fails a run (informational like the data contracts).
- Regimes (`lab/regimes.py`): k-means on standardised 24-hour shapes, k=2 by silhouette (about 49%/51% of days); adding the last day's regime to the champion's 37 features changes the pinball loss of tomorrow's mean price by -0.022 [-0.161, +0.107]: no demonstrable gain, so no `ml_regime` challenger is built.

## 2026-11-22 T291: Qdrant as a vector database; not switched on in the live agent
- Decision: `agent/vectorstore.py` adds `QdrantIndex` with the same `search` contract as `PastQuestions`; the leakage rule (`resolved_ts < asof`) is a payload filter inside the store. New pinned file `requirements/vectordb.txt` (qdrant-client 1.20.0 and its five new transitive packages). Unit tests run in local mode in `check` and, in the CI job `vectordb`, against a Qdrant v1.20.2 server.
- Result (`arena lab vectordb`, local mode, 143 queries): nDCG@5, MRR and precision@5 are identical to brute force and the top-5 id set is the same for 100% of queries. Local mode is not an HNSW index, so it gives no speed-up (p50 96 ms against 40 ms in this run); a server benchmark is a CI-log item, not a claim.
- Not done on purpose: the live `agent` keeps its in-memory retriever. Adding a network service or a new package to the lock-critical morning run is a retriever version change (I8) and the dense results are identical anyway, so there is nothing to gain yet; the owner can ask for it.

## 2026-11-22 T295: Prometheus metrics and Jaeger traces, tested against the real servers in CI
- Decision: `/metrics` on the REST API with `prometheus-client` (added to `requirements/api.txt`, so the Docker image has it). Labels are route templates, never ids (bounded cardinality); each app has its own registry. A new CI job runs Prometheus and Jaeger as containers on the host network and checks that the scrape shows the request counter and the ledger gauge and that Jaeger stores the three sample spans exported with the OpenTelemetry GenAI attribute names. Arize Phoenix (T255b) stays blocked on H34; Jaeger is the trace viewer that could be verified.
- Not claimed: dashboards or alerting rules (nothing is deployed for them to run on).

## 2026-11-22 T296: the site's script is written in TypeScript and compiled to the same single file
- Decision: `site_ts/app.ts` is the source; `src/arena/site/static/app.js` is its committed, generated output (the site stays one self-hosted file, no bundler, no runtime dependency). `make site-ts` compiles; CI recompiles and fails on any difference, so the two cannot drift. Strict mode with no `any`.
- Alternatives: a bundler such as Vite or esbuild (more tooling than a 350-line file needs); leaving JavaScript (the posting-skills chart lists TypeScript).

## 2026-11-22 Phase 17 requested by the owner: pandas, more topics, crypto, under EU and German rules
- Owner request (in chat, mid-work): add pandas, and other technology or topics such as crypto that make the project more interesting, following EU and German rules.
- Decision: recorded as T301 (pandas, as an interface next to Polars and DuckDB, not a replacement), T302 (new open-data topics, terms read first, rehearsal-only until 30 days) and T303 (crypto, blocked on the owner's CoinGecko key H12; no trading, no real money, not-advice notice, attribution). Nothing in the safety rails changes: S1 (no money), S2 (no accounts), S7 (source terms), S12 (research, not advice, no personal data).

## 2026-11-22 T292: AWS as code, not deployed; S3 path tested with moto
- Decision (owner: "AWS as code, run locally"): Terraform in `infra/aws` for a private S3 bucket served through CloudFront (origin access control), an ECR repository, an ECS Fargate service behind an ALB, a log group, task roles without permissions, and a monthly budget alarm. Nothing is applied: no account, no spending (S1, S2). CI formats and validates it. A budget alarm and an HTTP-only listener are stated limits; a certificate and a custom domain are listed as left out.
- `arena site publish-s3` uploads a built directory (content types, cache headers, skip unchanged, prune, dry run) and is tested with real boto3 calls against moto. A MinIO container was planned and dropped because the image is no longer on Docker Hub.
- The AWS provider documentation was not readable from this environment, so resource arguments follow the provider's well-known 6.x schema from memory and are checked only by `terraform validate` in CI; if that fails, the CI log shows the exact argument to fix.

## 2026-11-22 T301: pandas as an interface, not a replacement
- Decision: `analytics/frames.py` gives pandas views over the scored record (same numbers as `scoring.leaderboard`, a test proves it); pandas is imported inside the functions so the production jobs, which do not install it, never load it. DuckDB and Polars stay the query engines. pandas 2.3.3 is already pinned (`requirements/ml.txt`, via scikit-learn and MLflow tooling).
- `lab/stacking_study.py` shows the DataFrame stack end to end (ColumnTransformer + Pipeline + LogisticRegression, walk-forward). A first replay on the live record had only 2 test days (32 questions), so no result is published; the command refuses to write a result below 5 test days (T301b waits).

## 2026-11-22 T298/T299: self-consistency as an evaluation variant; DPO reduces to a margin loss
- T298: the Anthropic adapter does not send a temperature (current models reject it), so self-consistency relies on the provider's default sampling: five calls of the same prompt, mean probability, spread recorded. Evaluation variant only (`llm_context_sc5`, five times the tokens), never live; the paid run waits for the owner's OK (H36).
- T299: for a one-token YES/NO answer the log-probability difference is exactly the logit margin, so DPO is `-log sigmoid(beta * s * (m - m_ref))` and needs only the untuned model's margins on the training rows (computed once). It reuses the QLoRA training loop, data and budget, so the comparison is clean. Pre-registered hypotheses expect the same negative result as QLoRA.

## 2026-11-22 No pollen topic; crypto assessed under EU and German rules
- Owner decision (in chat): do not add the DWD pollen topic. T302 is closed without a new topic; the DWD terms stay recorded in SOURCES.
- Owner question: can crypto forecasts be offered under EU and German rules? Assessment (agent, not legal advice): yes, with conditions, as written in HUMAN_TODO H12 and `docs/COMPLIANCE.md` (free general forecasts, no trading or recommendations, not-advice notice, CoinGecko credit, honest record, complete Impressum, no personal data). The domain stays off until the owner completes H12; switching it on is then a repository variable the owner sets.

## 2026-11-22 GGUF calibration pinned (T246b): the live fine-tuned model has no measurable edge
- Context: owner chose option (b) of H32 (calibrate on the GGUF) and to go live whatever the result. Four CPU shards of `lab-eval` scored all 828 validation and test rows with the pinned GGUF.
- Decision: pin the Platt map fitted on the GGUF's own validation margins only (a=0.5903, b=0.1730; the test sets played no part in the choice). The old map came from the Colab 4-bit model and was wrong for the quantised model (test_nov Brier 0.2508 with it, 0.2473 with the new one). The forecaster version string changes (`platt-0.5903-0.1730`), so the record shows the change; history of other forecasters is untouched (I8: chosen on validation and replay, not on live results).
- Result, reported as is: test Brier 0.2474 (276 questions) for the GGUF against 0.2378 for the Colab 4-bit adapter, 0.2486 untuned, 0.2182 base rate, 0.1663 `ml`; margin correlation GGUF vs Colab only 0.54. H-FT3 (loss < 0.005) is not met (+0.0076). The merge-and-quantise step lost most of the fine-tuning gain; the live forecaster is expected to be near a coin flip. It stays live as an experimental forecaster as decided, and the negative result is the finding (card `docs/lab/qlora-r1.md`).
- Alternatives: keep the Colab map (worse and not fitted to the deployed model); drop the forecaster (the owner decided otherwise); try Q8_0 or fp16 GGUF as a new artefact version (proposal: a Q8_0 export is a cheap next run, 1.6 GB, if the owner wants the gain back).
- Cost: US$0 (Actions CPU).

## 2026-11-22 Prompt optimisation design (T297) and lineage record (T248)
- Context: the owner chose prompt optimisation (offline, free) in Phase 16. Every candidate costs CPU time on the open model (about 30 s per question), so a search over hundreds of prompts is out of reach.
- Decision: a small, pre-registered search: 4 instruction variants x {0, 4} shots = 8 candidates, scored by the single-token margin of the free local GGUF on a 48-question validation subsample, selected by cross-fitted Brier (Platt fitted on one half, scored on the other), winner and baseline evaluated once on the frozen test sets. In-house code (no DSPy: its optimisers need many sampled generations and a hosted model). Shots come from the train split only and contain only the question and the answer, because full prompts are about 1,100 tokens each. Ties and anything not strictly better keep the live prompt; no live prompt changes because of the result (I8).
- Lineage: one JSON record per fine-tuned artefact (`docs/lab/runs/qlora-r1.json`) with every hash, the Colab code commit and package versions and both Platt maps in order; a unit test fails when the pin file, the record and the evaluation result disagree.
- Alternatives: DSPy bootstrapped demos (needs paid or slow generations); a larger search (CPU budget); full prompts as shots (context limit 4,096 tokens).
- Cost: US$0 (Actions CPU).

## 2026-11-22 Crypto goes live; new topics join the overall boards after 30 days
- Context: the owner created a free CoinGecko Demo key, stored it as the secret `ARENA_COINGECKO_API_KEY` and asked for crypto to go live (CLAUDE.md approval 7 for this secret is not written yet; the request in chat is the authorisation for this one change, and the agent did not edit CLAUDE.md).
- Decision: morning, evening and resolve pass the secret to the process (a test limits it to those three workflows); the default topics now include crypto. Usage is about 5 calls per run, 40 a day, against 10,000 credits a month.
- Integrity: the official record starts on 2026-11-23, so crypto joins an already running headline. Conservative reading (AGENTS 3, I8): a topic first seen after the official start has its own board from day one and enters the overall boards after 30 days (`scoring.boards.settling_rule`, used by the site, the JSON API and the CLI summary); topics live before the start are unaffected. This protects the headline and changes no scoring formula.
- Regulatory framing (assessment, not legal advice, docs/COMPLIANCE.md, H12): free forecasts, no trading, no recommendation, notice and credit on every page; the Impressum street address (H14) is still the owner's.
- Cost: US$0; the secret is sent only to api.coingecko.com.

## 2026-11-22 DPO result (T299): no gain over plain fine-tuning; no GGUF, not live
- Context: the owner ran `dpo_qwen_forecast.ipynb` on a Colab T4 (release `lab-dpo-r1`, all four asset hashes checked against GitHub's digests, pre-registration hash matches the committed file).
- Result (276 frozen test questions, 46 days, paired day-block intervals): DPO Brier 0.2363; QLoRA 0.2378 (difference -0.0015 [-0.0032, +0.0005]); untuned 0.2486 (-0.0123, excludes zero); base rate 0.2182 (+0.0181, excludes zero); `ml` 0.1663. H-DPO1 and H-DPO2 hold as expected; H-DPO3 is untested.
- No GGUF: the notebook's optional export cell raised `NameError: gc` (my bug, fixed). Because the QLoRA export lost most of its gain, and DPO is no better than QLoRA, a DPO GGUF is not worth another Colab session now; DPO is not a live forecaster. If the owner wants one anyway it needs the export, a CPU calibration run and a new forecaster id.
- Cost: US$0.

## 2026-11-22 Paid lab runs approved (H27, H31, H36): judge, routing study, distillation labels, self-consistency
- Context: the owner approved in chat all four paid lab items and the free CPU ones (the global LightGBM and Chronos-2 rows of the Lab page were already built: model cards `docs/models/power-global.md` and `power-ts.md`; the planned list was stale and is updated).
- Decision: CLAUDE.md standing approval 2 covers the API key for forecasts only, so the owner's chat approval (H27) is the authority for three new manual, capped workflows that send `ARENA_LLM_API_KEY` for non-forecast purposes: `lab-judge.yml` (100 rationales, about US$0.10), `lab-routing.yml` (276 test questions, about US$0.15), `lab-distill-labels.yml` (1,200 training questions, at most 1,300 requests, about US$0.35). The self-consistency run uses the existing `llm-eval.yml` input. Total well under the US$2.00 lab budget (`docs/project/LAB_BUDGET.md`). Each workflow has read-only permissions, a token cap input, and refuses to run its command outside GitHub Actions in code (S8). Results are read back from one compact log line (`JG_SCORES=`, `RT_PROBS=`, `DL_PROBS=`) because the artifact host is blocked from the agent's sandbox.
- Pre-registered before any call: `lab/prereg/routing.md` (rule fixed: pair, delta 0.15, gamma 0.10), `distill.md`, `judge.md`. The judge items are frozen from the public ledger (`lab/judge/items.json`), the judge never sees the forecaster, and the owner labels 30 of them (H29) so the judge is reported with its agreement, not on trust.
- Honest limits: distillation stores only the teacher's probability (rationale text cannot be read back through logs); the student's Colab training (soft-label recipe) needs the labels first and is a later owner step. The router forecaster (T273) is only built if the routing study's hypothesis H-RT1 holds. GGUF validation and test margins are committed (`lab/artefacts/llm_local_ft.margins.json`) so the routing and evaluation numbers are reproducible.
- Cost: no spend yet. All runs are dispatches from `main` after the PR is merged.

## 2026-11-22 Prompt-optimisation result (T297): a better prompt, still worse than the base rate
- Context: pre-registered search (`lab/prereg/prompt-opt.md`), eight candidates scored with the free local GGUF on 48 validation questions (cross-fitted Brier), then one test evaluation. First dispatch failed at once (`huggingface_hub` missing in the shard venv); fixed and re-run.
- Result: winner `i3s0` beat the live prompt on 276 frozen test questions by -0.0076 [-0.0135, -0.0017] (Brier 0.2556 vs 0.2632). Both are worse than a coin flip's 0.25 and than the base rate 0.2182; the Platt maps were fitted on only 48 validation margins per prompt, which is noisy and is the main limit. Solved examples made things worse in every variant.
- Decision: published as a small positive and an honest overall negative. The live `llm_local` prompt is unchanged; adopting `i3s0` needs an owner decision and a new version string (I8). Cost US$0.

## 2026-11-22 Routing study result (T250): the pre-registered cascade saves nothing; a simpler one is a hypothesis
- Context: owner-approved paid run (H31): Claude `llm_context` on the 276 frozen test questions, US$0.1457, all answered. Rule fixed before the answers existed (`lab/prereg/routing.md`).
- Result: the primary `pair` rule (mean of `ml` and the open fine-tuned model when both are decisive and agree) escalates every question, because the GGUF model is never decisive. H-RT1 (at least 30% saved) is not met and H-RT2 (it escalates almost everything) holds. A live `llm_router` (T273) is therefore not built, as the pre-registration says.
- Findings worth keeping: Claude's probabilities are clearly better than the base rate on these questions (Brier 0.1802 vs 0.2182, interval excludes zero) and not distinguishable from `ml` (0.1663; difference +0.0139 [-0.0166, +0.0433]). Descriptively, answering with `ml` alone when it is decisive and escalating the rest (delta 0.15) avoids 76% of the paid calls at Brier 0.1565, better than either alone. That rule was picked from a grid after the fact, so it is a hypothesis: a new pre-registration with a frozen delta, tested on later days (the live shared sample or a new golden set), would be the next step. Proposal recorded; not started.
- Cost: US$0.15 of the US$2.00 lab budget.

## 2026-11-22 Self-consistency result (T298): no gain for five times the cost
- Run (owner approval H36): five samples of the `llm_context` prompt averaged, on the 24 frozen test questions, US$0.0871 in total. Brier 0.1961 against 0.1937 for one call: difference -0.0024 [-0.0161, +0.0110], so no measurable gain, at 5.2 times the cost (US$0.067 vs US$0.013 for 24 questions). 2 of 120 samples stopped at the output limit.
- Decision: self-consistency is not added to any live forecaster; the card stays in the eval table (small sample, wide interval). The variant and its tests stay in the code as a reproducible negative result.

## 2026-11-22 Distillation labels: first run stopped at its token cap; second run completes the sample
- Context: `lab-distill-labels` (owner approval H27) labelled 773 of 1,200 training questions (US$0.4117), then my own hard cap of 2.2M tokens stopped it: the real cost was about 2.8k tokens per question, not the 1.8k I planned for. A cap that stops a run is the guard doing its job; the estimate was wrong.
- Problem: the sample is sorted by id, so the labelled part covers only four templates (`evening_gt`, `max_gt`, `mean_gt`, most of `min_lt`). Training the student on that alone would teach it only part of the question mix. Nothing is committed as the final label file yet.
- Decision: keep the first run's probabilities (`lab/data/distill-run1-probs.json`, the logged sample hash matches), add `--start` to the command, raise the default cap to 3.6M, and label the remaining 426 rows (templates `min_lt`, `spread_gt`, `up_vs_today`) in a second run of about US$0.23. `arena lab distill-merge` then builds the final label file and refuses a label for a non-training row. Total label cost about US$0.64; the lab budget total stays under US$2.00.

## 2026-11-22 forecast-audit (owner brief): scope, labels and what is deliberately left out
- Context: the owner supplied a development brief for an open-source release that doubles as a hiring portfolio: an offline tool that compares two sets of binary forecasts and the alert decisions they trigger, including days with no on-time prediction, plus one German electricity case produced by the same engine.
- Decisions: (1) the engine is one standard-library module with a CLI wrapper under `examples/forecast-audit/`, not a package and not an `arena` subcommand, so a newcomer needs only Python 3.12; (2) the project's scoring conventions are used as defaults but verified by a test against `arena.scoring.core` rather than imported; (3) timing is labelled `declared`, `replayed` or `ledger-verified`, and the electricity case is `replayed` (the as-of time recorded in the frozen golden set), never presented as live; (4) the case uses the 46 evening questions of the two frozen golden sets with the stored GGUF margins and the base rate; the classical gradient-boosted arm is left out of v0.1 because the row-level predictions of its original backtest were never committed (a separately identified replay may add it); (5) only derived binary events and probabilities are shipped, no price series, because the SMARD page says the licensing of wholesale prices is under review; (6) costs 1:4 are illustrative and the result is descriptive, not a claim of real savings.
- Result recorded: the base rate has the better Brier (0.2337 vs 0.2499) yet both make the same 46 alert decisions (every probability is above the 0.20 cutoff): under these costs the extra model changes nothing. At a 1:1 cost ratio the model's loss is higher than always alerting.
- Not done by the agent (owner steps): outreach, volunteer pilot, GitHub About text and topics, any upstream pull request, CV and contact details.


## 2026-11-22 LLM-as-judge result (T252b): ranking only until the owner's labels exist
- Run: 100 stored rationales (20 per forecaster), Claude Haiku as judge, US$0.0364, no skips. Mean data-use score: `llm_context` 3.4, `agent_graph` 3.2, `agent` 3.1, `llm_plain` 1.85, `llm_local` 1.4; direction 4.9 to 2.35.
- Decision: report as an uncalibrated ranking with the same-family-bias caveat; no claim of agreement with humans until H29 (30 labels) provides kappa. No live change (I8).

## 2026-11-22 Ask the Arena: a chat over the published record, not a prediction service
- Context: the owner asked for a chatbot that predicts any question, for example the price of a stock on a given day. Declined: a stock is a financial instrument (investment-recommendation duties, possible licence for personal advice), an on-demand prediction breaks forecast-before-truth (I1), and a public LLM endpoint needs a server and an exposed key.
- Decision (owner choices 2026-11-22): a chat that runs free in the browser on the static site, answers only from the published forecasts, results, boards and documents, declines what is not forecast and shows the nearest published question. No new predictions, no stock or advice answers, nothing stored or sent.
- Design: a guard first; tier 0 looks up a published question (slots: date, topic, threshold) or a board; tier 1 searches the documents with BM25 and quotes the best sentences with citations; otherwise it declines. For a forecast answer the leading forecaster is chosen by difficulty: the ML model when decisive (15 points from 50%), else the forecaster with the best record on that topic (at least 20 questions), else the base rate; all locked forecasts are listed. That rule is the routing study's `ml_only` idea and is labelled a hypothesis.
- Rejected: an LLM behind a key (cost, abuse, S8), a server, embeddings in the browser (size) and a tier 2 browser model for now (T316 needs the owner's OK).
- Evaluation: `evals/golden/chat-v1.jsonl` plus lookups generated from the pack; honest limits are on the card.

## 2026-11-23 Distillation result (T247): the student keeps little of the teacher's skill; not live
- Run: the owner's Colab T4 session (release `lab-distill-r1`; labels hash, pre-registration hash and dataset hashes match the repository). 276 frozen test questions, 46 days, paired day-block intervals.
- Result: student Brier 0.2365; untuned 0.2486 (-0.0121 [-0.0156, -0.0084], excludes zero); hard-label QLoRA 0.2378 (-0.0012 [-0.0046, +0.0019], no difference); teacher Claude 0.1802 (student +0.0563 [+0.0352, +0.0766], clearly worse); base rate 0.2182 (student +0.0184 [+0.0054, +0.0321], clearly worse); `ml` 0.1663.
- Hypotheses (written before the labels existed): H-DS1 (closer to the teacher than QLoRA) holds only marginally: mean absolute difference 0.1688 against 0.1737. H-DS2 (does not beat the base rate) holds. H-DS3 (teacher not better than the base rate) is refuted: the teacher beats the base rate by -0.0379 [-0.0590, -0.0158].
- Cost: the teacher costs about US$0.53 per 1,000 questions at list price; the student costs nothing on CPU but gives up almost all of the teacher's gain on these 1,198 labelled questions. No GGUF, not a live forecaster, no change to any live prompt (I8). A larger label set or a bigger student would be a new pre-registered experiment.

## 2026-11-23 Profile README is a generated draft, not a push to the profile repository
- Context: the owner asked to present Forecast Arena properly on their GitHub profile. The profile page is the README of a separate repository (`JASHD12/JASHD12`); CLAUDE.md forbids pushes or pull requests to any other repository, and About text, topics and pinning are repository settings (S4).
- Decision: `scripts/profile_readme.py` generates `docs/profile/PROFILE_README.md` from the same sources as the main README (no hand-typed numbers); a test fails if it is stale; the owner pastes it (H42). Contact lines appear only from `recruiter_facts.json`; no personal fact (degree, city, hours) is invented.

## 2026-11-23 Ask the Arena tier 2: an opt-in in-browser model that may only reword (T316)
- Owner OK (chat, 2026-11-23). Adds the only third-party downloads of the site: WebLLM 0.2.87 (Apache-2.0) from jsDelivr, the Qwen2.5-0.5B-Instruct MLC weights (Apache-2.0, about 290 MB) from Hugging Face, runtime wasm from GitHub, all after a click and only in browsers with a WebGPU adapter.
- Safeguards: the library is fetched as text and refused unless its SHA-256 matches the pinned value; the extra hosts are allowed by a Content-Security-Policy on `ask.html` only (every other page keeps `connect-src 'self'`); the model never sees the question, only the facts of an answer already produced by lookup or documents; its wording is shown only if every number occurs in those facts and the guard passes it; declines and refusals are never reworded; nothing typed leaves the device. The privacy page says what is downloaded and that the browser caches it.
- Honest limits: the code is tested with a fake engine and a stubbed WebGPU only; it has not run against a real WebGPU browser, and the jsDelivr copy of the library was not reachable from the build environment to confirm its bytes. The tier-2 wording is not part of the golden evaluation (a 0.5B model's phrasing varies); the grounding check is the safety net, not a quality claim.

## 2026-11-23 First live morning run with the fine-tuned model and crypto (T279 measurement)
- Run `2026-11-23-morning-1` (scheduler start 07:41 UTC, 08:02 UTC end, 21 minutes; code 8df51ee; batch day 2026-11-23, 43 questions in five topics): sealed at 08:02 UTC, 88 minutes before the 09:30 UTC lock. All eight health checks passed (sealed, data contracts, nothing overdue, sources fresh, `forecaster_coverage` complete with 387 forecast-or-skip pairs, no ML skips, 0 of 80 LLM answers unparseable, ledger verify).
- `llm_local_ft` (version `qwen2.5-1.5b-qlora-r1|gguf-aecc8948|platt-0.5903-0.1730|prompt-v1-b60acd4b5b85`) wrote 15 forecasts (probabilities 0.44 to 0.57) and 28 `not_sampled` skips, no other skip reasons; the GGUF cache and download did not fail the run. Seconds per question cannot be read from the ledger (the forecasters run in one window); the whole run took 21 minutes.
- LLM tokens 199,608 (169,200 in, 30,408 out, 66 requests) against the 300,000 cap, so about 100,000 tokens of room before `agent_hybrid` is switched on.
- The first crypto day: all 10 crypto questions have base rate, persistence and `ml`; 3 have LLM forecasts, 1 the LangGraph agent. The official start file now reads 2026-11-23 (not-before date used correctly, not 2099).
- Decision: no cap or budget change. `agent_hybrid` stays off until its own launch check; one flag per day.

## 2026-11-23 The `ml`-first routing rule gets a pre-registration for fresh days (T327)
- Context: the routing study's pre-registered rule saved no paid calls and the live router was closed; a simpler `ml`-first rule looked good but was picked from a grid after the fact.
- Decision: `lab/prereg/routing-ml-only.md` fixes the rule (delta 0.15), the 30 evaluation days (2026-11-24 to 2026-12-23), the hypotheses and the decision rule before any of those days exist. The evaluation waits until 2026-12-24 (T327). No live change (I8).
- `agent_hybrid` (T279): a dry run of `morning.yml` needs an unsealed batch day, so it was scheduled for the early hours of the next batch day instead of being run against today's sealed batch; the flag stays off until that measurement is clean.

## 2026-11-23 A second LLM judge is an LLM-against-LLM check, never a substitute for the owner's labels (T328)
- Context: the owner asked the agent to label the 30 judge items. Refused: the labels are meant to be human, so an agent's ratings would be another language model's, and calling the result human agreement would be a fabricated number (I5).
- Decision: (1) readable labelling cards (`lab/judge/label-cards.md`) make the owner's 30 labels faster; (2) with the owner's yes (chat, 2026-11-23) one small paid run lets Claude Sonnet 5.5 grade the same 30 items; `arena lab judge-compare` reports weighted kappa and exact match between the two models, labelled "not agreement with a human". Same-family bias is a stated limit. Cost estimate about US$0.22 at the list price read on 2026-11-23, hard token cap 100,000, budget after the run about US$1.2 of 2.00. H29 stays open.

## 2026-11-23 Agent ratings of the 30 judge items: a labelled third rater, not the owner's labels (T328)
- Context: the owner asked the agent to fill the 30 labels with assumptions because they would not label them. Filling the human-label file with invented numbers was refused (I5); instead the agent read each of the 30 cards and rated them on the three scales, saved as `lab/judge/ratings-agent.json`.
- Result (`evals/results/lab-judge-agent.json`, card `docs/lab/judge-agent.md`): weighted kappa between the Haiku judge and the agent rater 0.771 (data_use), 0.767 (direction), 0.723 (hedging); exact match 43% / 67% / 67%, on 30 rationales. Labelled "not a human" everywhere; limits: same model family, not blind to the judge, small sample.
- The agent's ratings are never written into the owner-label path (`labels.csv` for `judge-eval`); H29 stays open and the judge on the Lab page stays "uncalibrated against humans".

## 2026-11-23 Second LLM judge result (T328): the two models agree with each other, which is not calibration
- Run (owner approval, chat 2026-11-23): Claude Sonnet 5.5 graded the 30 labelled items, `lab-judge` run 45258529928, US$0.134 (estimate was US$0.22), 30 of 30 scored, no skips. Lab budget US$1.09 of 2.00.
- Agreement between the Haiku judge and the Sonnet judge: weighted kappa 0.80 / 0.75 / 0.76 and exact match 50% / 50% / 77% (data_use / direction / hedging). Between Sonnet and the agent's own ratings the kappas are higher (0.85 / 0.81 / 0.81, computed once, not published as a separate card). Three LLM raters broadly agree, which only says the rubric is reproducible across models; it does not say they agree with a human. H29 stays open.

## 2026-11-24 The 2026-11-24 morning batch was missed (scheduler delay) and the agent_hybrid dry run could not measure
- Fact: no scheduled `morning / live` run started between 00:15 and 09:30 UTC; the first one (45369339220) started at 09:52 UTC, after the lock, and its gate rightly said "not due". The ledger has no morning run, forecasts or health file for 2026-11-24. This is the known GitHub scheduler delay (HUMAN_TODO H20). Nothing was written late and nothing was backfilled (I1, I2); the clean-day rule records the day as not clean.
- The `agent_hybrid` dry run (run 45373645437, 10:19 UTC) therefore ran past the lock: the morning step refused in 23 seconds and the missing-batch health check failed. No runner time, token or skip measurement exists, so the launch check (T279) is not done and the flag stays off.
- Next: the owner's external dispatch (H20) is the real fix; until then a dry run must be dispatched before 09:30 UTC on a day with no sealed morning batch.

## 2026-11-24 Race chart: every forecaster keeps its own colour (owner feedback)
- Context: the redesigned race chart coloured only three lines (ML model, base rate, best AI forecaster) and greyed the rest, so the owner could not tell the other forecasters apart.
- Decision: all eight lines use their fixed identity colour (the validated categorical palette, same as the legend, forecaster pages and leaderboard); the three important lines stay thicker; the three hues that sit closest on the screen (same as last time, LangGraph agent, open model on CPU) also get a dash pattern so the chart does not rely on colour alone; every line has an end label with a coloured leader in the wide layout; the phone layout keeps the legend with coloured keys. No score or ranking changed.

## 2026-11-24 More scheduled slots for the morning and evening jobs (T329): the first scheduled run came after the lock
- Evidence (the `morning.yml` scheduled runs): GitHub fires only about two of the nine hourly slots a day and starts them late: 07:26 and 17:14 (18 Nov), 07:24 and 17:22 (19 Nov), 07:12 (20 Nov), 07:05 (21 Nov), 06:45 (22 Nov), 07:35 (23 Nov) and 09:52 on 24 Nov, after the 09:30 UTC lock. Nothing could be written (I1), so the 2026-11-24 batch was lost and incident #42 opened. The `agent_hybrid` dry run (45373645437) failed only because it was dispatched at 10:19 UTC, after the lock ("late run ... is at or after lock"), so it measured nothing.
- Decision: morning slots `7,27,47` of every hour from 19:00 UTC the evening before to 08:59 UTC (42 slots instead of 9), evening slots at :07 and :37 from 16:00 to 23:59 (off the busy top of the hour). The due-gate decides when a run actually starts, so extra slots cost one short gate job and are idempotent. This raises the odds that some run lands before the lock; it cannot guarantee it, because GitHub controls when scheduled runs fire. The external dispatch (H20) remains the reliable fix and stays an owner step (account and token).

## 2026-11-24 · T325 LLM engineering page; T255b dropped; profile work experience

- Context: the owner picked "AI / LLM engineering" as the role for the deferred T325 follow-up, and "drop it" for T255b.
- Decision: `llm-engineering.html` is generated by `arena.site.llm_engineering` from `evals/results/lab-*.json`, the self-consistency eval file and the `LAB_BUDGET.md` cost table. Only the one-line decision per experiment is typed text and contains no figures. The page is omitted when the result files are missing. T255b is closed as dropped (tracing is verified against Jaeger in CI, T295). T084b stays blocked: CLAUDE.md approval 8 is the owner's to add (H11).
- Profile README: work experience is the owner's own text, read from `site_content/profile_cv.md` when it exists; the agent does not write employment facts (I5). Alternative rejected: reconstructing it from memory of an earlier draft.

## 2026-11-24 · Health checks: no false failure for a run before the evening window; clearer coverage message

- Context: the owner's test dispatches (morning #35, resolve #56/#57, evening #22, all red) failed their final "Fail the run when a health check failed" step. Cause, from the run logs and the ledger health reports: the 2026-11-24 batch genuinely does not exist (no evening run on 23 Nov, no morning run before the 09:30 UTC lock; incident #42), so `batch_sealed`, `sources_fresh` and `forecaster_coverage` fail on every run that day. Two of those failures were misleading, not real: (1) the evening job dispatched at 12:40 UTC correctly did nothing ("too early", window opens 16:00 UTC) but `next_batch_published` still failed it; (2) `forecaster_coverage` printed "complete" next to FAIL when there were no questions.
- Decision: `next_batch_published` passes ("not due before 16:00 UTC") when the run is before `EVENING_EARLIEST` and nothing is published yet; after 16:00 it fails as before. `forecaster_coverage` keeps failing on a missing batch but says "no batch for <day>". The lost day itself is still reported truthfully by `batch_sealed` (I1, I6); nothing is backfilled or silenced.
- Alternatives rejected: making resolve/evening ignore a lost day (hides a real failure); a retry that creates the batch late (breaks I1).

## 2026-11-24 · Stale-text sweep of the README and every site page

- Context: the owner asked for a full re-check. Method: rebuilt the site from a fresh clone of the `ledger` branch on `main` (29 pages, link check pass), extracted the visible text of every page, searched it for time-sensitive, jargon and contradiction patterns, and read the README against the live facts.
- Real defects found and fixed: (1) Status said "Missed days: None" and "All recent runs succeeded" although the 2026-11-24 batch was never made; `missed_days` now counts today once the 09:30 UTC lock has passed, and the banner shows the latest recorded health result. (2) The Lab page said "0.32 spent so far" while `LAB_BUDGET.md` totals US$1.09; the spend now comes from that table (`budget_spent`), and the LLM engineering page no longer double-counts the second judge. (3) The Status token cap depended on which job built the site (150,000, 300,000 or the 400,000 default); resolve and evening now use the live cap of 300,000. (4) Privacy said "no third-party requests" without the opt-in model download, and was dated 12 November. (5) Data-source and schedule text still said five sources, "4× resolve" and no evening job; crypto/CoinGecko is the sixth source. (6) Internal ids (H29, H41) were in public Lab text. (7) Home said "today" for the latest batch and "answer due" for answers already past due; it now says what is true. (8) The recruiter page shows city and languages from the owner's CV (`site_content/recruiter_facts.json`; no contact details).
- Left alone on purpose: the German summary page (needs the owner's proofreading, H17), and the guide/methods sentences on the official start, which already state that it began on 2026-11-23.

## 2026-11-26 · Two experimental agents, no change to the existing ones (T340-T343)

- Context: on 86 live questions the tool-using agent trailed `ml` on weather and electricity, tied it on Wikipedia and crypto. It had a `get_ml_forecast` tool since the first version and never called it (0 of 588 traces); its prompt did not mention it; it hedged toward the base rate. The weather `ml` model is a fixed normal-error rule (sd 2.0 C, 8 km/h), so a calculator makes the LLM converge to `ml` there.
- Decision: new ids `agent_quant` (reference estimate and calculator, prompt v3) and `agent_analyst` (starts from `ml`, prompt v4), same model, limits, sample and peers as `agent`, off by default (`ARENA_AGENT_QUANT`, `ARENA_AGENT_ANALYST`; on only for experimental dry runs). The existing `agent`, `agent_graph`, `llm_context` and `llm_plain` keep their prompts and version strings (I8); a test pins that per-file prompt versions do not change their fingerprint. Pre-registered first (`lab/prereg/llm-quant-tools.md`); weather is judged only on live days because it cannot be replayed.
- Two new colour slots (`--s13`, `--s14`) because all twelve were used. The LangGraph variant was left out on purpose (about double the cost); it can follow if these help.
- Evaluation: replayed `ml` probabilities for the 186 frozen items are committed (`evals/golden/ml-probs-power.json`, built from the champion backtest run, hash recorded); the analyst arm is refused without them.

## 2026-11-26 · Recruiter pages after the owner's Codex change (PR #47)

- Context: #47 removed the link between the Werkstudent and the full-time recruiter pages and the line pointing to the LLM engineering page. `recruiters-ml.html` and `llm-engineering.html` are still built and tested.
- Decision: leave the owner's change as it is. `recruiters-ml.html` is reachable by URL only; `llm-engineering.html` is in the More menu and the README role table. The AI-engineering role card on the recruiter page could link to it (conditional on the page existing) if the owner asks.

## 2026-11-26 · Forecasting skills as an in-repo progressive-disclosure tool (T350-T354)

- Context: the owner asked for agent skills that improve the tool-using agent. Options were Anthropic's hosted Agent Skills (code-execution container per request, a new service, not testable with `FakeLLM`) or our own mechanism with the same progressive-disclosure pattern.
- Decision: own mechanism: `src/arena/agent/skills/<name>/SKILL.md`, a one-line index in the prompt, a `load_skill` tool (at most two loads per question, not counted against the four research calls so `agent_skills` and `agent_quant` have the same research budget). New experimental forecaster `agent_skills` on top of `agent_quant` so the evaluation separates skills from the calculator; existing agents keep their prompts and versions (I8). Only tool-calling Claude agents can use skills; the non-LLM forecasters, the 1.5B local models (4,096-token context, no tool calls) and the fine-tuned model (fixed training prompt) cannot.
- Content rules: general domain knowledge plus tables generated by `scripts/skill_tables.py` from backtest rows with target days up to 2026-10-31 (the last backtest batch asks about 1-2 Nov and is excluded); no number typed by hand (I5); nothing written because of how a live question resolved (I8); a fingerprint of all skill files is part of the version, so any edit is a visible version change. A test forbids dates after the cut-off in skill text. The October golden items fall inside the tables' window, so the pre-registration judges the November items first.
- Crypto has no generated table (no stored history before the cut-off); weather and Wikipedia have none (no faithful replay), so their skills are qualitative.

## 2026-11-26 · Skills variants of `agent_graph` and `agent_hybrid` (T357, T358)

- Context: the owner asked for the skills to be usable by the other two tool-using agents. `agent_graph` builds its own `ToolBox` and loads its prompts by one version; `agent_hybrid` is a subclass of the same base as `agent`.
- Decision: new ids `agent_graph_skills` and `agent_hybrid_skills` = base agent + `estimate_probability` + `calculate_probability` + `load_skill`, same limits, sample and peers as their base, off by default. The existing forecasters are untouched: `GraphAgentForecaster` was refactored to use the `_toolbox`, `_system` and per-file `_pv` hooks of `AgentForecaster` (default behaviour identical), and tests pin the exact version strings of `agent`, `agent_graph` and `agent_hybrid`, so no live version changes (I8). A shared mixin carries the three tools and the version suffix. One retriever and one reranker are shared by `agent_hybrid` and `agent_hybrid_skills`; a missing reranker is a visible `model_missing` skip for both.
- Skill text is trusted operator text and bypasses the hybrid guard; estimate and calculator results still pass through it like any tool result. Graph prompts: `graph_system_v2` (skills index, estimate first, confidence rule) and `graph_critique_v2` (consistency with the estimate); the other graph prompts stay v1.
- No offline evaluation for these two (replay has no LangGraph runtime or retriever); they launch only if `agent_skills` passes and are then judged live against their base forecasters (addendum in `lab/prereg/agent-skills.md`). Two more colour slots (`--s16`, `--s17`).

## 2026-11-26 · llm-eval.yml: golden-set and variants inputs, 90-minute limit (T355)

- Context: the workflow could only run `power-2026-10.jsonl` (inside the skill tables' window) while the pre-registrations (`llm-quant-tools.md`, `agent-skills.md`) name `power-2026-11a.jsonl` as the primary set; its `quant` input always added `agent_analyst`; and 40 minutes is too short for about 1,080 sequential requests.
- Decision: input `golden` (choice of the two frozen sets, default unchanged), input `variants` (explicit comma-separated list that replaces the defaults, validated against the six known names before use, passed through an environment variable, never interpolated into the script), `timeout-minutes: 90`. With `variants` empty the old boolean inputs behave as before. The run itself (agent, agent_quant, agent_skills on the 90 November questions, hard cap 3,000,000 tokens, about US$0.30) is a single dispatch the owner approved.

## A2A and a multi-agent forecasting committee (T360-T366), 2026-11-26
- **Context.** AI-engineering job posts list multi-agent systems, A2A and MCP together. The project already has MCP (agent to tool: `mcp_server.py`, read-only ledger tools). A2A is the agent-to-agent counterpart, so the project can show both, correctly separated. Two real uses, no demos: (1) `agent_committee`, an experimental forecaster built from specialist agents that talk over A2A; (2) `arena-oracle`, the benchmark itself as a read-only A2A agent next to the REST API.
- **Dependency.** `a2a-sdk` 1.3.1 (Apache-2.0), pinned with the `http-server` extra in `requirements/a2a.txt` (compiled with the other requirement files as constraints; no pin of the core lock changes), installed by CI, the morning workflow and the Docker image. Facts and gaps in `docs/SOURCES.md` (the specification site was not reachable, so only SDK-verified behaviour is used).
- **No public server.** Agents run in-process (ASGI transport, no socket) inside the morning job and in tests, on localhost for `arena a2a serve`, and in Docker/kind in CI. No hosting, no account, no new secret (the only key is `ARENA_LLM_API_KEY`, standing approval 2). Calls across the in-process transport still go through the real JSON-RPC route, so the card, the task lifecycle and the serialisation are exercised exactly as over HTTP.
- **Committee design (fixed before any run).** Members: `quant-analyst` (the deterministic reference estimate and the topic skill, no model call), `historian` (base rate and similar past questions through the existing guarded tools, no model call), `news-scout` (as-of headlines and Wikipedia text through the existing tools and guards; one model call to select evidence, returns items with links and **no probability**), `skeptic` (one model call, no tools, red-teams the draft), `chair` (the orchestrator, two model calls: draft, final). Flow per question: chair → quant-analyst, historian, news-scout in parallel → chair draft → skeptic → chair final. Rejected: free-form agent chat (unbounded cost, unreproducible), members that see each other's answers early (not a test of specialisation), a model call for every member (cost, and the two numeric members have nothing for a model to add).
- **Integrity.** `agent_committee` is a new id, experimental, off (`ARENA_AGENT_COMMITTEE`), outside `COMMON_GROUP`, the ensemble and the headline board; `agent`, `agent_graph`, `agent_hybrid`, `agent_quant`, `agent_skills` and their version strings do not change (I8, pinned by tests). Every member sees only the as-of context and the as-of tools handed over in the A2A message (I3). A failed member is a trace entry; the chair answers without it only if the quorum rule in `lab/prereg/agent-committee.md` allows, otherwise the committee records a skip with the reason (I6). All model calls go through the shared guarded client and the 300,000-token daily cap.
- **Not in this PR.** The paid evaluation (T365; needs `main` and the owner's OK with an exact estimate) and any launch (T367).
- **Chair is the client, not a server (2026-11-26).** Only the four members are served as A2A agents with cards; the chair is the orchestrating A2A client and is the forecaster itself (the plan's "chair" row). Serving it would add a hop that nothing calls. `arena-oracle` is the only agent that is also served over real HTTP (inside the REST API at `/a2a`, `ARENA_A2A_PUBLIC_URL` sets the URL its card announces). The A2A client pins interface URLs to the URL it fetched the card from, so a card cannot redirect it.
- **SDK is an optional requirement (2026-11-26).** `arena.a2a` and the committee import the SDK lazily or only when used; the CLI group `arena a2a` prints a clear message without it; the REST API mounts `arena-oracle` only if the SDK imports; the morning job installs `requirements/a2a.txt` only when `ARENA_AGENT_COMMITTEE=1`, so the lock-critical job does not depend on it while the flag is off.

## Result of the skills and committee evaluation (T355, T365), 2026-11-26
- **Run.** `llm-eval` run 45883972017 on `power-2026-11a.jsonl` (90 questions, 15 days): `agent`, `agent_quant`, `agent_skills`, `agent_committee`, one dispatch from `main`, 2,956,832 tokens (cap 4,500,000), about US$0.41; lab budget US$1.50 of 2.00. The run's own file is `evals/results/eval-20261126T195707.json`; the two lab results and cards are generated from it by `arena lab agent-eval` (`src/arena/lab/agent_eval.py`), which applies the pre-registered rules to the stored numbers. The job log was cut at its start and the artifact host is blocked here, so the owner supplied the file.
- **Skills (H-S1, H-S2): not met.** `agent_skills` Brier 0.1279 against 0.1369 for `agent_quant` and 0.1302 for `agent` (base rate 0.2030). The paired difference to `agent_quant` is -0.0090 with a 95% day-block interval of -0.0204 to +0.0028, which includes zero (H-S1 needs the whole interval below zero); cost per question was 1.31 times `agent_quant`'s against a limit of 1.30 (H-S2). The point estimate favours skills and the evidence is too weak to say so. `agent_skills` stays off; T356 and T359 do not start. Nothing is concluded about weather, Wikipedia, currencies or crypto (not replayable).
- **Committee r1 (H-C1 not met, H-C2 met): it answered 37 of 90 questions.** The other 53 were recorded skips: the skeptic's JSON failed to parse after its one repair (29 not a bare object, 15 invalid JSON, 9 wrong keys), and 119 of the committee's 316 model calls ended at the output limit (300 tokens for the scout and the skeptic), which is the likely cause. On the 37 answered questions the committee scored 0.1470 against 0.1289 for `agent_skills` on the same questions (paired difference +0.0181, interval +0.0034 to +0.0334): worse, interval above zero. Cost per question asked was 1.02 times `agent_skills`', per answered question about 2.5 times. `agent_committee` stays off; T367 does not start. The quorum rule did what it was written for (a skip with a reason, never a filler number).
- **Not tuned on the result (I8).** The skeptic's output budget and format are not patched in place. Proposal for the owner: `committee-r2` (larger output budget for the scout and the skeptic, a tolerant parse of the critique), as a new version string under its own pre-registration and a new, separately approved run.
- **Tooling fix.** `scripts/readme_sections.py` took the first and last eval run for its JSON-validity sentence and failed on a run without `llm_plain`; it now uses only runs that have it.

## committee-r2 (T368), 2026-11-26
- **Owner decision.** "Yes, try" (HUMAN_TODO H43). The r1 result stays published; r2 is a new version of the same, still switched-off forecaster (it has no live record), pre-registered in `lab/prereg/agent-committee-r2.md` before any run.
- **What changed (only what r1's failure pointed at).** The scout's and the skeptic's output budget 300 -> 1,024 tokens (119 of 316 r1 calls ended at the limit) and their replies are read by taking the outermost JSON object (a code fence or sentence around it is allowed; content checked as before). Version strings: `committee-r2`, `scout-r2`, `skeptic-r2`; prompts, flow, quorum, tools, quant analyst, historian and chair unchanged. A new hypothesis H-C5 checks the fix mechanically (at least 90% of the questions answered).
- **Cheaper design.** Only the committee arm is run; the `agent_skills` arm of run 45883972017 is reused on the same golden file (hash checked by `arena lab agent-eval --reference-run`), so pairs are on identical questions and a second `agent_skills` run is saved. Estimate US$0.15-0.25, token cap 1,500,000, lab budget about 1.7 of 2.00 afterwards.
- **Two PRs are unavoidable:** this one (code and pre-registration, must be merged so the paid workflow can run from `main`) and the result PR after the single dispatch.

## Result of committee r2 (T368b), 2026-11-27
- **Run.** `llm-eval` run 45905311845 (committee arm only, 90 November items, 1,003,169 tokens of a 1,500,000 cap, about US$0.18; lab budget US$1.68 of 2.00); file `evals/results/eval-20261126T224957.json`, lab result and card `docs/lab/agent-committee-r2.md` (the converter applies `lab/prereg/agent-committee-r2.md`; the `agent_skills` arm is reused from run 45883972017 on the same golden file).
- **H-C5 (the fix worked): met.** The committee answered 87 of 90 questions (r1: 37); the 3 skips are recorded (1 error, 2 parse failures); 9 of 304 calls still ended at the output limit.
- **H-C1: not met.** Brier 0.1351 for the committee against 0.1291 for `agent_skills` on the same 87 questions: difference +0.0060, 95% day-block interval -0.0036 to +0.0152, which includes zero (the point estimate is worse, and the evidence cannot separate them). **H-C2: met**: cost per question asked 1.44 times `agent_skills`' (per answered question 1.49 times), limit 2.5.
- **Decision by the pre-registered rule: not launched.** `agent_committee` stays off (T367 closed as decided). On this replay a committee of specialists is not better than one agent with skills, and it costs about 1.4 times as much; the replay has no news backend, so the news scout, the member most likely to add something, was not tested. No further change is made on the strength of this result (I8); a next version would need its own pre-registration, ideally with a replayable news archive.

## Retire `llm_plain` ("AI, question only"), 2026-11-27
- **Owner decision** (chat, 2026-11-27): keep only the AI forecasters that get data, tools or a graph, to reduce token cost. `llm_plain` stops forecasting (flag `ARENA_LLM_PLAIN`, default off; the repository variable can bring it back); its forecasts and skips stay in the ledger (I2) and on the pages, named "AI, question only (retired)".
- **Honest size of the saving:** about 1.1k tokens per question, roughly 14k of the roughly 210k tokens used a day (about 7%; under US$0.01 a day). The large costs are `agent` and `agent_graph`; they are kept.
- **What is lost:** the "no data" control arm (it scored close to the base rate: it showed what the model knows without data). That comparison remains in the ledger and the eval results up to today.
- **Common-set group** (SPEC 10, headline board) becomes `base_rate`, `ml`, `llm_context`, `agent` (from five members). Without this the board would never receive a new question, because it requires every member. It applies to the whole history (so earlier days gain questions that `llm_plain` had not answered), it is an owner design decision and not a result-driven change (I8), and the scoring rules, the 30-day and 300-forecast thresholds and the "too early to tell" wording are unchanged.
- **Consequences:** the ensemble (not live yet) and the `bandit_hedge` replay use the four members; the ensemble's activation needs 300 common-set forecast rows, which is now 75 questions (was 60). Health roster, `morning.yml`, site names, Methods and Guide texts, README and explainer 05 were updated; the home page lists a retired forecaster only while it still has rows there.
- **Token cap shown on Status (2026-11-27).** The Status page read the code default (400,000) while the live workflows enforce 300,000 (owner decision 2026-11-21), so it showed "52% of cap" for a day that used about 70% of the real cap. The code default is now 300,000 (SPEC 9.4 updated), so the page and the enforcement agree; no enforcement changed.

## Crypto sentiment forecaster, GDELT only (T370), 2026-11-27
- **Owner request** (hand-off plan, Part 1): a forecaster that uses what is said online to predict crypto moves. Honest expectation written first: social and news sentiment has at best weak next-day predictive power for crypto; "no skill" is a valid result, as H3 is for currencies. The value is the pre-registered test (`lab/prereg/sentiment.md`).
- **GDELT first, Reddit not built.** GDELT's terms (free, cite the project) are verified and its history reaches back years through `TimelineTone` and `TimelineVolRaw`, so the model can be trained and backtested before any live day. Reddit has no history through the API, and its Data API Terms 3.2 restrict training a machine-learning model on User Content, its rate limits could not be read, and deleting derived models on termination is required (SOURCES, 2026-11-27). Task T371b stays `BLOCKED(needs H44)`; the recommended outcome is "no Reddit". The Reddit variant `sentiment-social-r1` and hypothesis H-SE3 are therefore parked, not deleted.
- **Sentiment model: `mrm8488/distilroberta-finetuned-financial-news-sentiment-analysis` (Apache-2.0, 82M, revision pinned in SOURCES).** The plan's first candidate `ProsusAI/finbert` is CC-BY-NC-SA-4.0 (non-commercial and share-alike), which does not fit a public portfolio repository whose outputs may be reused. Alternatives kept: `ElKulako/cryptobert` (MIT), `cardiffnlp/twitter-roberta-base-sentiment-latest` (CC-BY-4.0).
- **What the NLP model is for.** The historical features of the forecaster are GDELT's own tone and article counts (no texts needed, years of history). The title-level model scores only recent GDELT titles (titles, outlet, URL and time only, S7; the text is discarded after scoring) so its daily aggregates can be archived in the morning context and compared once with Claude Haiku labels (T375). It has no history, so it is not a feature of the first model.
- **No change to live forecasters (I8).** New id `sentiment-gdelt-r1`, flag off, outside the headline board and the ensemble.
- **Branch.** Developed on `claude/elegant-noether-e5b2qq` (the session's assigned branch) instead of the plan's `claude/sentiment-forecaster`; the earlier scaffold commit of a previous session was never pushed and is not reused.

## X (Twitter) not used for the sentiment forecaster, 2026-11-27
- **Question** (owner, chat): can X or other social platforms' user data be used for crypto sentiment. The X Developer Policy, Developer Agreement, Restricted Use Rules and pricing page were read (SOURCES, 2026-11-27).
- **Decision: not built.** The API is paid per Post read (about US$150 a month for 1,000 Posts a day), needs an account and a payment card (S2: the owner's step, and "no spending" is a standing limit), and has no free history for a backtest, so a pre-registered test could not run before a live record exists. The terms also ban training a foundation model on X content, require deleting content that is deleted on X, and limit redistribution to Post IDs. Allowed in principle: aggregate scores computed in memory and no stored text, which is what the GDELT path already does.
- **If the owner wants it:** the owner opens an X developer account, buys credits and decides the budget (HUMAN_TODO item to add then); a new forecaster version is pre-registered first, trained on days of archived aggregates only, as with the Reddit variant (H44).

## Owner decision: GDELT only, 2026-11-27
- Answer to H44 (chat): no Reddit, stay GDELT only. Task T371b is closed, the Reddit variant and hypothesis H-SE3 of `lab/prereg/sentiment.md` are not tested, and no Reddit secrets are created. X is also not used (decision above). The pre-registration is not edited: H-SE3 stays listed as parked, which is now final.

## GDELT recording workflow, 2026-11-27 (T371)
- **Owner OK** (chat): build `gdelt-record.yml`, because the agent's sandbox gets 429 or resets from GDELT. It uses no secret, does not push, and writes no ledger; it saves raw responses as an artifact and prints them in the job log. It runs by hand and when the workflow or its script is pushed to the sentiment branch (so it can run before anything reaches `main`). It records raw bodies only; the parser is written afterwards against them, and a failed chunk is recorded as failed, never filled (I6).

## Sentiment forecaster: no live wiring before the backtest result, 2026-11-27 (T373)
- The pre-registration (`lab/prereg/sentiment.md`) keeps `sentiment` off unless H-SE1 is met, and even then a launch needs a dry run and the owner's OK. Wiring a flag, a fitted-model artefact and a daily GDELT snapshot into the morning job touches about ten places (SPEC, config, wiring, health, site lists, `morning.yml`) and would be dead code if the result is negative. So T373 delivers the forecaster module, its as-of GDELT context builder and tests; the live registration is done only if the pre-registered result justifies it.
- Questions without usable GDELT numbers (a day with no articles, or a day in an unrecorded chunk) are skipped for every arm, so the arms are scored on identical questions; the card shows how many were skipped.

## Result of the sentiment backtest (T374), 2026-11-27
- **Run.** `scripts/run_sentiment_backtest.py` on 50 of 50 recorded GDELT chunks and the 365-day CoinGecko history; result `evals/results/lab-sentiment.json`, card `docs/lab/sentiment.md`; the pre-registration hash is in the result.
- **H-SE1 (big move) not met.** 1,000 scored questions (above the 800 minimum). Brier 0.2407 for the news-tone model against 0.2372 for `ml`: difference +0.0035, 95% day-block interval [-0.0005, +0.0077], which includes zero, and the point estimate is worse. It is better than the base rate (-0.0166) only because `ml`'s probability is one of its inputs.
- **H-SE2 (direction) consistent with the null, but inconclusive.** 305 scored questions (below 800): Brier 0.2592 against 0.25 for a flat 50%, difference +0.0092 [-0.0017, +0.0207].
- **About 18% of the big-move test questions had no usable GDELT numbers** (a day without matching articles or without a tone) and are not scored for any arm.
- **Decision by the pre-registered rule: `sentiment` stays off and is not registered live.** No change to any live forecaster (I8). The `ARENA_SENTIMENT` archive is optional and off; if the owner switches it on, 60 days of archived aggregates would allow a fresh-days check.

## T382: new forecaster ids and reporting for the Part 2 evaluation, 2026-11-27
- **`llm_context_cal` built (off).** One logit map (slope 1.566, intercept 0.257) fitted once, after the pre-registration was committed, on Claude Haiku's `llm_context` answers for 1,198 lab training questions (`scripts/fit_llm_context_cal.py`, artefact `lab/artefacts/llm_context_cal.json`; a test refits it and compares). A slope above 1 says the raw answers were too timid; the in-sample Brier moves from 0.184 to 0.178, which only describes the fit. The test is the pre-registered one (H-C1, paid, owner's tier H46). It reads `llm_context`'s answer from the peers (so it is listed after it), costs no tokens, calibrates power questions only and passes other topics through unchanged (recorded in the forecast's meta), and records `not_sampled` when `llm_context` did not answer. Flag `ARENA_LLM_CONTEXT_CAL` (off); new colour slots 19 and 20 (the second is `sentiment`), checked for contrast on both surfaces.
- **`agent_graph_v2` not written.** The plan offered a new LangGraph variant that replaces the automatic base-rate anchor with the estimate and the ML forecast as tools; `agent_graph_skills` (built, off) already does that with `graph_system_v2` and `graph_critique_v2`. A third near-identical variant would only add to the variant sprawl T383 is meant to remove. If the graph agent is to be tested, launch `agent_graph_skills` (dry run first, owner's OK); there is no LangGraph replay, so it is judged live after 30 official days.
- **Reporting.** Every new eval run file carries `by_topic` per variant, `paired_by_topic` and `cost_usd_per_answered`; the lab result and card show per-topic rows and intervals and "US$ per 1,000 answered" when a run has more than one topic. Existing single-topic results are unchanged.

## T383: one catalog of forecasters, 2026-11-27
- **One table** `src/arena/forecasters/catalog.py` (id, name, kind, colour slot, AI / experimental / retired labels, flag, core, display and race order, information set). `site/titles.py`, `site/content.py`, `site/charts.py`, `site/shaping.py` and `ops/health.py` now import their lists from it (about 220 hand-kept lines removed). The table was generated from the previous lists and `tests/unit/test_catalog.py` compares every derived value with the frozen snapshot `tests/fixtures/forecaster_catalog_snapshot.json`: no name, colour, order, label or roster changed. The same test checks that every colour slot has CSS in the three blocks, that every flag is a `Settings` field and that ids are unique (the only shared colour is `llm_local` with `ensemble`, as before).
- **Factories stay in `ops/wiring.py`.** `build_forecasters` is now small functions per family (`_llm_family`, `_agent_variants`, `_open_models`, `_graph_family`, `_peer_readers`) around a shared `_Build`; moving the factories into the table would not remove a list and would hide the registration order, which `tests/unit/test_wiring_order.py` pins (peers before the forecasters that read them, the readers form the tail, the registered ids equal the catalog roster).
- **Version strings pinned** by `tests/fixtures/forecaster_versions_snapshot.json` (library versions normalised): a prompt, tool-set, skill or map change now shows up as a deliberate diff (I8).
- **Token cap** is one number: `tests/unit/test_token_cap_single_source.py` fails if the code default, the three workflows or SPEC 9.4 disagree.

## T383, the rest of the maintainability items, 2026-11-27
- **`lab_cmds.py` split** (1,333 lines) into `lab_cmds.py` (497), `lab_ft.py`, `lab_prompt.py` and `lab_study.py`; the private helpers moved with their commands. `tests/fixtures/lab_commands_snapshot.json` pins the set of `arena lab` commands, every command answers `--help`, and `arena lab card` regenerates every committed card byte for byte.
- **Prompt diffs:** `scripts/prompt_diff.py` writes `docs/prompts/CHANGES.md` (what changed between consecutive prompt versions; three prompt families have versions with identical text, which the report says); a test fails if it is stale.
- **Broad `except Exception`:** all 29 read, none narrowed (each records a skip, warning or error field at an open-ended boundary); `docs/project/EXCEPT_AUDIT.md` lists them, with a new test for the failure boundaries.
- **Agent variant dataclass: not done.** `agent/quant.py` already shares the version suffixes and tool sets through one mixin (`_QuantSkillsTools`) and three small classes; what made a new variant cost ten edits was the registration lists, which the catalog removes. A dataclass per variant would add a layer without removing an edit.

## Part 3: hiring impact, 2026-11-28 (T390 to T395)
- **Subtraction, not new technology.** The README first screen is now the one-line pitch, a generated standings chart, generated result bullets (where the ML model wins, where the AI agent wins, a negative result, the news-tone result), "What I built" in five lines, the recruiter link and the owner's own contact facts; everything else sits behind one `<details>` block. The 30-row skills and lab tables were **collapsed, not moved to `docs/`**: the generators and tests that own them keep working, and the stack line now lists ten core items. The skills table moved from the recruiter page to the stack page.
- **No number is typed.** `scripts/standings_snapshot.py` (run by hand on a ledger checkout, like the screenshot script) writes `docs/data/standings.json` and `docs/img/standings.svg`; the README bullets, the model cards and `numbers.md` are generated from that snapshot and the committed lab results. A snapshot of 2026-11-28 covers 36 official common-set questions over 4 official days, so every board still says "too early to tell".
- **Site:** the home hero has one sentence and two buttons; the recruiter page has three role cards (what, a number computed from the backtest card, the eval results or the ledger counts, and one code link) and the German page has the same three cards (still marked as not proofread); a one-page `case-study.html` is printed to `docs/case-study.pdf` by `scripts/case_study_pdf.py`.
- **EU AI Act and GDPR note** (`docs/EU_AI_ACT.md`, a Methods section): the author's reading, not legal advice; Article 50 and Annex III were read on 2026-11-27 (SOURCES). One model card per forecaster plus a data sheet, generated (`scripts/model_cards.py`, test that they are current).
- **Interview kit:** `stories.md` (five STAR stories from the decision records and result files) and the 15 questions a German interviewer is most likely to ask; `numbers.md` now also holds the paired intervals and the standings snapshot.
- **Not done:** the measured "AI + ML" result (T394) needs the paid evaluation of Part 2 (H46). Nothing about the candidate was invented; the owner's facts are in HUMAN_TODO H47.

## 2026-11-28 · Profile README follows the new CV (T396)
- Context: the live profile README said "M.Sc. in Data Science" (reads as completed; the CV says expected Oct 2028), and the generated draft was 8.9 KB.
- Decision: `site_content/profile_cv.md` now holds the new CV's wording; `scripts/profile_readme.py` renders a shorter page in this order: headline, contact, one badge row, what I work on, two project cards, experience, skills table, education. The owner asked to show the CV email and to be open to all roles; phone number, visa status and LinkedIn are not shown. The email is in `site_content/recruiter_facts.json`, so it also appears in the README contact line and on the recruiters page (same owner fact, H16).
- DataPilot figures from the live profile (6,548 reviews, macro-F1 0.6475) are not used: they cannot be checked from this repository; the CV bullets remain.
- Alternatives rejected: a hand-written profile README (numbers would drift from the record, I5); third-party stats widgets (flaky, nothing verifiable).

## 2026-11-28 · Label run: diagnose before amending (T388)
- Context: three `lab-sentiment-labels` runs stopped before any paid call (US$0). Runs 1 and 2: HttpError for 3 of 5 coins (109 of 200 headlines). Run 3, after per-coin retries (T387): ripple failed, 132 headlines from four coins, so the 7-day pool per coin is thin and 200 may be out of reach even with all five.
- Decision (owner, 2026-11-28): keep the pre-registered rules (7-day window, 100 per coin, floor 200). The run now prints `SL_FETCH=` (counts per coin, failed coins, sample size; no titles, S7) and waits 120, 180, 240 and 240 s between retries of a failed coin. If the counts show 200 is unreachable, the owner decides on an amendment (14-day window or a lower floor) before any paid call.
- Alternatives rejected for now: widening to 14 days or lowering the floor to 120 without the counts (an amendment on a guess).


## 2026-11-28 · agent_skills live as an experiment, daily token cap 500,000 (owner decision, T356)
- Context: `agent_skills` (agent_quant plus `load_skill`) missed its pre-registered rule on the 90 November electricity items (`lab/prereg/agent-skills.md`: H-S1 Brier interval includes zero, H-S2 cost 1.31x against the 1.30x limit; `docs/lab/agent-skills.md`). The owner asked to launch it anyway (2026-11-27, confirmed 2026-11-28 after the dry-run report). This is an owner override of an unmet rule, recorded as such; nothing is claimed from the replay.
- Decision: workflow default `ARENA_AGENT_SKILLS=1` (the repository variable `ARENA_AGENT_SKILLS=0` switches it off), still experimental: outside the headline board, the common group and the ensemble; prompt, skills and version are frozen (I8). Daily token cap raised from 300,000 to 500,000 in `morning.yml`, `evening.yml`, `resolve.yml`, `config.py` and SPEC 9.4 together (`tests/unit/test_token_cap_single_source.py` keeps them equal). If the repository variable `ARENA_LLM_MAX_TOKENS_PER_DAY` is set it overrides the default and must be 500000 or deleted (H-item note).
- Why 500,000: real use is about 195-209k tokens a day; the lab replay put `agent_skills` at about 11.6k tokens per question, a daily sample of about 15 questions adds about 170k, so about 380k in total with about 30% headroom. Anything above the cap becomes visible `budget_exhausted` skips (I6), never a silent substitute.
- Measurement gap found: the T279 dry run of 2026-11-28 (run 46087721346: 20 min, morning step 14.4 min, 645 forecast rows, 0 warnings) could not measure tokens, because a dry run gets no LLM client (`build_forecasters`). The first live morning run is therefore the measurement; read its manifest the next day.
- Judged how: live comparison with `agent` on the same questions after at least 30 official days, per topic, with paired intervals; no prompt or skill edits meanwhile.
- Not changed: `agent_graph_skills`, `agent_hybrid_skills`, `agent_quant`, `agent_analyst`, `agent_committee` stay off; `ARENA_SENTIMENT` is not part of the `experimental` dry-run switch.

## 2026-11-28 · Stale text on the README and the site (T397)
- Context: the README standings picture and caption were a committed snapshot (36 questions) while the live site had moved on (45); nothing refreshed it. Three agent evaluations (calculator, skills, committee) are decided, but several pages still said "switched off until their pre-registered evaluations pass"; the stack page said the committee evaluation was still to come; the Methods page showed internal task ids.
- Decision: the site build writes `standings.svg` (same `build_snapshot` and `render_svg` as the committed snapshot), and the README image points at the published site, so the chart is as fresh as the site. The README caption now says the chart is live and that the comparisons below it are a dated snapshot with their own question count. Agent status text names what was evaluated and not launched; no hand-typed figures were added (I5). The committed `docs/data/standings.json` and the snapshot script remain for the README bullets.
- Not changed: the README bullets still come from the dated snapshot (run `scripts/standings_snapshot.py` and `scripts/readme_sections.py` to refresh); a workflow that pushes README changes to `main` is not pre-approved (CLAUDE.md), so this stays a manual step.
- Until the next Pages deploy of `main` the README image URL answers 404.

## 2026-11-28 · A dry run cannot measure tokens; `only` input for the morning dry run (T398)
- Context: the T279 launch check was written as "dry run measures runner time and tokens". `ops/wiring.py` gives dry runs no LLM client (their manifests never reach the ledger, so usage could not be counted against the caps), so every API forecaster skips with `model_missing`; tokens can only be measured on a live day. A dry run only works between 00:00 UTC (the batch is today's UTC date) and the first live seal.
- Decision: `morning.yml` gets a choice input `only` that, like `experimental`, applies only when `dry_run` is true (a test pins the guard on all seven flags), so one forecaster's install, model download and index build can be checked alone. The launch of `agent_hybrid` is then one live day with the flag set by the owner, after the daily token and request headroom (300,000 tokens, 100 requests) was read from the ledger runs; its coverage, skips and parse failures are checked the next morning. The SPEC timing table is corrected to the cron in `morning.yml`.
- Alternatives rejected: a new "measure" mode that spends tokens on a throwaway ledger (spends money outside the caps' accounting); switching the flag on first and measuring live without a headroom check (a cap hit would put `budget_exhausted` skips on the core forecasters).

## 2026-11-28 · `agent_quant` r2: a better estimate, a prompt that may move away from it (T399)
- Context: `agent_quant` r1 lost to `agent` on the 90 November items. A code read found a weak estimate (one third of it is about 0.5 by construction), a mis-specified `up_vs_today` (the latest day was compared with itself, so "latest day crossed" was always false), and a prompt that only allowed moving for news, which the replay does not have.
- Decision: pre-registered first (`lab/prereg/agent-quant-r2.md`, committed before any code), then: persistence with a normal error for the threshold templates, a same-weekday change model for `up_vs_today`, prompt `agent_system_v6`, weekday names and distance-in-sd inside the estimate result (not in the shared context, so no live forecaster changes), revision `quant-r2`. Design chosen on the 186 October items by the registered rule (lowest mean Brier, one rule for all threshold templates); card `docs/lab/quant-estimate-r2.md` is generated by `scripts/quant_estimate_study.py`.
- Consequence for other forecasters (all off): `agent_skills`, `agent_graph_skills`, `agent_hybrid_skills` and the committee's quant member now use the r2 estimate, so their version strings change (the pinned snapshot is updated deliberately). The committee's version member string is `quant-r2` until its own r3 (T401).
- One-time H-Q5 check on the November items (estimate alone, r2 against r1): not met, the paired interval includes zero (numbers on the card). The estimate is not changed because of it (I8). The paid H-Q6 and H-Q7 runs need the owner's OK and lab budget (H46).
- Disclosure: the author had seen r1's November aggregates and an in-sample estimate check before choosing the design, and recorded it in the pre-registration; the choice itself rests on October.

## 2026-11-28 · `agent_skills` r2: smaller index, skill text matching the new estimate, loads measured (T400)
- Context: r1 missed H-S1 (interval includes zero) and H-S2 (1.31 times against 1.30). The overrun was almost all input tokens (+3,081 per question), mostly the six-skill index and the skill text re-sent on every call; the electricity skill called the r1 estimate "a good anchor" and said nothing about the mis-specified `up_vs_today`; the harness did not save which skills were loaded (H-S3).
- Decision: pre-registered first (`lab/prereg/agent-skills-r2.md`). The prompt lists only the question's topic skills plus `forecasting-core` (`skills.index_text(domain)`; `_system` now takes the question, optional and unused by the live agents); electricity skill revision 2 (persistence estimate, weekday tables for `up_vs_today`); prompt `agent_system_v7` for `agent_skills` and `agent_hybrid_skills`, `graph_system_v3` for `agent_graph_skills`; eval rows carry `skills_loaded` (names only). Revision `skills-r2`; pinned version snapshot updated deliberately.
- Alternatives rejected: shortening the skills until the cost passes (tuning to the rule); turning prompt caching on for the evaluation (the live setting is off, and the registration fixes it).
- The paid comparison (H-S1', H-S2') needs the owner's OK and lab budget (H46); the committee (T401) follows.

## 2026-11-28 · `agent_committee` r3: repairs that work, a fair comparison, a skeptic that sees the data (T401)
- Context: r2 answered 87 of 90 and scored +0.0060 [-0.0036, +0.0152] against `agent_skills` (H-C1 not met) at 1.44 times the cost. The chair's repair omitted the failed reply, so 32% of chair calls needed a repair that referred to nothing; the prompts asked for member names in an 80-word rationale; the committee never saw skill text although its comparison arm does; the skeptic never saw the stored data.
- Decision: pre-registered first (`lab/prereg/agent-committee-r3.md`). The chair's repair now sends the failed reply as an assistant turn; the skeptic's retry quotes its previous reply; prompts v2 for chair, brief, final and skeptic; the topic skill text goes to the chair as project-team guidance; the skeptic gets the rendered stored data. Revision `committee-r3` (members `quant-r2,hist-r1,scout-r2,skeptic-r3`).
- Not done, on purpose: structured outputs for the chair (the adapter's schema is the answer schema for the whole client and is switched by `ARENA_LLM_STRUCTURED` for every arm, so it is an evaluation-wide setting, not a committee change) and a replay retriever for the historian (needs the embedding model in the eval workflow). Both are stated on the pre-registration as limits.
- The paid comparison needs the owner's OK and lab budget (H46).

## 2026-11-28 · `sentiment`: why it found nothing, two input bugs fixed, no relaunch (T402)
- Context: the pre-registered backtest (r1) found no gain for news tone and left `up` inconclusive (305 of 800). A code read and the generated lag note (`docs/lab/sentiment-lag.md`, from `scripts/sentiment_lag_study.py`) show why: the as-of rule lets a question on day B see GDELT day B-2 for the move of day B+1, and at that distance volume and tone have no relation to the move, while the day after the move they react to it. For `bigmove` the model also spends almost all its weight on `logit(p_ml)`, and `up` is short because the question generator needs 250 past returns and CoinGecko gives 365 days.
- Two input bugs found: GDELT returns `value: 0` with count 0 for some days without articles, which entered as a news tone of 0 (the "no articles" skip never fired); and GDELT outages (identical days for all five coins) entered as zero articles, which dragged down the volume feature's baseline.
- Decision: fixed as version `sentiment-gdelt-r2` (`gdelt_context(..., unknown_days=...)` with the r2 rules; `outage_days` cross-coin rule; the morning provider passes the outages). The r1 backtest and its result file keep the r1 behaviour (the default of `gdelt_context`), so the pre-registered result stays reproducible. No new backtest is claimed and `sentiment` is not registered live; a re-test on fresh days needs the owner to set `ARENA_SENTIMENT=1` for about 60 days (archive of aggregates only) and a new pre-registration (HUMAN_TODO H50).
- Limits stated: the pooled correlations are descriptive (days and coins are not independent); a GDELT day that is quiet for all five coins at once would be taken for an outage (not observed in the recorded data).

## 2026-11-28 · Where each forecaster that is not live stands; extreme answers shown as >99% and <1% (T403)
- Context: the owner asked why more forecasters cannot simply be added. The answer is in rules, not code: each experimental forecaster has a pre-registered launch rule, the repository variable that switches it is the owner's, and all LLM forecasters share one daily cap of 300,000 tokens and 100 requests. Status read from the catalog, the workflow and the code: `llm_local_ft` is already live (`ARENA_LLM_LOCAL_FT` defaults to 1); `ensemble` registers itself at 300 resolved common-set forecasts (now 75 questions, four members; the docs said 60 and five); `human_panel` is not wired at all; `bandit_hedge` is complete and off (replay: beats the equal-weight mean, not `ml`); `llm_router` is closed (T327 re-evaluates on 2026-12-24); the skills variants of the graph and hybrid agents wait for `agent_skills`.
- Decision: documentation corrected as above; HUMAN_TODO H51 lists the owner's choices. The open model's "100%" on a Bitcoin question is not a scoring defect: scoring clips to [0.01, 0.99] (`scoring/core.py`) and the raw value is kept (SPEC 3). The question page rounded 0.995 and above to "100%", which reads as certainty, so it now shows `>99%` (and `<1%`); other templates and the ledger are unchanged.

## 2026-11-28 · Update to the `agent_skills` launch after PR #64: what goes live is `skills-r2` (T356)
- Context: the owner's launch decision (entry above) was taken on the evaluated first version (`quant-r1`, `skills-r1`, prompt `agent_system_v5`; H-S1 interval includes zero, H-S2 1.31 against 1.30). PR #64 then changed the experimental code under the same flag: the estimate is `quant-r2` (persistence with a normal error; the `up_vs_today` defect fixed), the prompt lists only the question's topic skills (`agent_system_v7`), the electricity skill is revision 2 (`lab/prereg/agent-skills-r2.md`). Merging this PR on top of it therefore launches **`agent_skills` r2, which has not been evaluated** (H-S1' and H-S2' of its pre-registration were not run).
- Decision for the record: the owner's override of the unmet rule is kept for the launch, now of the r2 version; what is true of it is that its estimate alone is not better than r1's on the November items (H-Q5 not met, interval includes zero, `docs/lab/quant-estimate-r2.md`) and that its prompt is shorter, so its token use should be lower than the 11.6k per question measured on r1 (the 500,000 cap keeps its headroom). The lines above that say "prompt, skills and version are frozen" and "no prompt or skill edits" apply from the launch on: from the first live morning run the r2 version string is frozen (I8) and any later change is a new revision.
- Not claimed: nothing about r2's accuracy is established offline; it is judged live against `agent` after 30 official days, per topic. **Update (same day, later):** r2 has since been evaluated once (entry "The r2/r3 agents evaluated" below): H-S1' not met, H-S2' met, so the launch in PR #65 is an owner override of an unmet rule for an evaluated version.

## 2026-11-28 · Tier A and B evaluated: `agent_analyst` and the calibrated `llm_context` (T404)
- Context: `lab/prereg/analyst-and-calibration.md` (registered 2026-11-27, before any paid run and before the map was fitted). The owner approved paid runs and raised the lab limit to US$2.50 on 2026-11-28. Tier A: `agent_analyst` and raw `llm_context` on the 90 November electricity items (run 46146533142, US$0.1326). Tier B: raw `llm_context` on the 186 October items (run 46161529335, US$0.1030), a second test of the map; no question of either set is in the map's training data (checked by id). Card: `docs/lab/analyst-and-calibration.md`, all numbers generated from the stored eval files.
- Result by the pre-registered rules: **H-A1 met**: `agent_analyst` scores better than the replayed `ml` on these items (the interval is entirely below zero). **H-A2 not met**: its difference to `agent` includes zero. **H-A3 met**: cheaper per answered question than `agent_skills` r1. **H-C1 not met** on November and on October: the calibrated answers are not better than the raw ones (both intervals include zero).
- Decisions by the rules: `llm_context_cal` stays off (the registered rule). `agent_analyst` has no registered launch rule beyond H-A1 to H-A3; launching it is a separate owner decision after a dry run and the daily token headroom check (HUMAN_TODO H49 shows the steps), and it goes live only as an experiment outside the headline board.
- What the result does not show: electricity only, one topic a replay can reproduce, 90 questions from 15 days, one run, replayed rather than live `ml`; the November set had been used for other arms before (three comparisons here, no correction). The honest headline: on this set, an LLM that starts from the classical model's number and adjusts it did better than that number, with intervals this small; whether it holds on live days is to be judged live.

## 2026-11-28 · The r2/r3 agents evaluated: none meets its pre-registered rule (T399, T400, T401)
- Context: one `llm-eval.yml` run (46162162189, US$0.4942, owner-approved, lab limit raised to US$2.50) on the 90 November items with `agent`, `agent_quant` r2, `agent_skills` r2 and `agent_committee` r3, per `lab/prereg/agent-quant-r2.md`, `agent-skills-r2.md` and `agent-committee-r3.md`. Cards: `docs/lab/agent-quant-r2.md`, `agent-skills-r2.md`, `agent-committee-r3.md` (all generated from `evals/results/eval-20261128T162658.json`). Deviation, stated on every card: the replayed `ml` probabilities were not passed to the arms (the workflow passes them only when `agent_analyst` is in the run; the agent never called `get_ml_forecast` in 588 stored traces). The token cap I set for the run (3,500,000) was used up during the last arm.
- **`agent_quant` r2: H-Q6 not met** (Brier difference to `agent` -0.0046, interval includes zero) **and H-Q7 not met** (cost 1.85 times `agent`, limit 1.75). Stays off.
- **`agent_skills` r2: H-S1' not met** (difference to `agent_quant` r2 -0.0014, interval includes zero) **and H-S2' met** (1.18 times, limit 1.30; the topic-only index worked on cost). By the registered rule it stays off. **The launch in PR #65 therefore rests on a second owner override of an unmet rule, this time for an evaluated version**; the evaluation shows no measurable accuracy gain over `agent_quant` r2 and no measurable gain of either over `agent` at this sample size. The flag is the owner's; the agent does not change it.
- **`agent_committee` r3: H-C5'' not met** (66 of 90 answered), **H-C1'' not met** (difference to `agent_skills` r2 +0.0047, interval includes zero, on the 66 answered), **H-C2'' met** (1.71 times, limit 2.5). Of the 24 skips, 12 are the run's own token cap being used up by the arms before it (a setting of this run, not a property of the forecaster) and 12 are the skeptic returning no JSON object ("skeptic failed: no JSON object in the reply"): the skeptic's failure mode r3 did not fix. Without the cap skips the answered share would have been at most 78 of 90 (87%), still under 90%. Stays off; a committee re-test needs the skeptic fixed and its own registration.
- Honest summary: on these 90 electricity questions the three tool-using agents scored within about 0.006 Brier of each other and of `agent` (0.1305, 0.1259, 0.1245; the committee 0.1391 on its 66 answered), with intervals that include zero; the clearest result of the whole evaluation is `agent_analyst` against the replayed `ml` (T404), not the skills or the committee. No prompt, skill or threshold is changed because of these results (I8).
- Budget: US$2.41 of US$2.50 spent; Tier C, the October re-tests and a committee re-run (about US$0.21) need a larger limit.

## 2026-11-28 · Tier C and the live comparison pre-registered; lab limit US$3.00 (T406)
- Context: the r2/r3 electricity evaluation (T405) met none of its accuracy rules; the owner asked whether the test questions were the right ones and whether to change them. Decision: no (changing the set after seeing results is the forking path rule I8 forbids); instead two separately pre-registered tests on different ground: Tier C (weather and Wikipedia attention, a replay of live days, `lab/prereg/tier-c-weather-attention.md`) and the live comparison (`lab/prereg/live-agents-comparison.md`, judged on the forecaster's 30th official day, no interim looks).
- Decision (owner, 2026-11-28: "yes pls dispatch"): lab limit raised to US$3.00 (US$2.41 spent; Tier C about US$0.50, worst case about US$0.59 at its token cap of 4,500,000). The pre-registrations are committed before any code of Tier C and before any run; the run is dispatched from `main` after this PR is merged.
- Code: `sample_per_topic` and `arena eval run --per-topic` (seeded, spread over batch days, drawn from the questions with a live `ml` forecast), workflow input `per_topic` and the replay golden file with its `ml` probabilities (a test pins the hash).
- Alternatives rejected: a bigger electricity set (the poorest value: about US$0.5 per extra 90 questions for these arms); dropping the cap (a cap that runs out silently skews an arm, as in the committee run).

## 2026-11-28 · Tier C result: weather and Wikipedia attention (T406)
- Context: `lab/prereg/tier-c-weather-attention.md`, registered before any code or call; one run (46172996456, US$0.4515, owner-approved, lab limit US$3.00) of `agent`, `agent_quant` r2, `agent_skills` r2 and `agent_analyst` on 60 weather and 60 attention questions of a replay of live days (seeded, 9 batch days, questions with a live `ml` forecast); the `ml` arm is the live forecast of each morning. No skips, 3.23M of 4.5M tokens (the cap did not skew an arm). Card: `docs/lab/tier-c-weather-attention.md`, generated from `evals/results/eval-20261128T182621.json`.
- By the registered rules: **H-T1 met on both topics** (`agent_analyst` not worse than `ml`; on attention it is better, -0.0223 [-0.0478, -0.0012], on weather +0.0049 [-0.0008, +0.0151]). **H-T2 not met** for `agent_quant`, `agent_skills` and `agent_analyst`: none beats `agent` on attention (intervals include zero). **H-T3 as expected**: `agent_quant` is not different from `ml` on weather. **H-T4 met**: costs 1.34 to 1.61 times `agent`.
- Descriptive, not a registered test: on weather all three tool arms beat `agent` clearly (differences -0.027 to -0.045, intervals below zero) and come within about 0.005 of `ml` (skills and analyst); the live `ml` is better than `agent` on weather by 0.048.
- Decision: per the registration Tier C alone launches nothing and switches nothing off. It does say something about where the tools help: a reference estimate and the `ml` number matter on weather, not measurably on Wikipedia attention at this sample size. `agent_analyst` has now been better than or equal to `ml` on three topics' replays (electricity, weather, attention); launching it is a separate owner decision after a dry run and the token headroom check (HUMAN_TODO H49 shows the steps) and its live window would follow `lab/prereg/live-agents-comparison.md`.
- Limits: 60 questions per topic from 9 days, one run, replayed tools only, six confirmatory tests without correction; the questions were also seen by the live forecasters.
- Budget: US$2.86 of US$3.00 spent.

## 2026-11-28 · Tier D: crypto and currencies tested from price history (T408)
- Context: the owner asked to check the experimental forecasters on crypto and currency questions. The live record is far too small (30 resolved crypto questions, 9 answered by the language models; 32 currency questions, 23 answered) and every forecaster scores near 0.25 there. Owner decision (2026-11-28): a paid test on a bigger set built from price history, lab limit US$3.50.
- Decision: pre-registered first (`lab/prereg/tier-d-crypto-currencies.md`), then the set was built offline from the recorded fixtures with the production domains: 60 crypto and 60 currency questions, drawn by the seeded per-topic sampler from the pool of resolved questions of batch days 2026-07-21 to 2026-11-10 (60 distinct days per topic), contexts as of the morning (no later information), outcomes from the same history, `base_rate` from the production base-rate forecaster, `ml` the replayed production model of each topic. Arms: `agent`, `agent_skills` r2, `agent_analyst` (`agent_quant` has no estimate for these topics; the committee is not run). Hypotheses H-D1 to H-D4; the honest expectation is that nobody beats the base rate (H-D3). Tier D alone launches nothing.
- Code: `scripts/build_golden_history.py`, golden and `ml` files under `evals/golden/replay-crypto-markets-history.*`, `src/arena/lab/tier_d_eval.py` and `arena lab tier-d-eval`, workflow option, tests (set hash, as-of discipline, rules on a synthetic run).
- Not in scope: a free offline look at `bandit_hedge`, `llm_context_cal` (fitted on power only) and the live fine-tuned model on the live ledger's crypto and currency questions; descriptive only and reported separately.

## 2026-11-28 · T409 · Multimodal forecasters: images drawn from the as-of context, no audio, no video

- Context: the owner asked for forecasters that take non-text data. The API takes text, images and PDFs only (SOURCES, 2026-11-28). The research question is whether *seeing* the data helps compared with the same data as text.
- Decision: (1) images only; (2) the images are charts rendered from the morning context snapshot, so no new data source and no leakage (I3); (3) image bytes are not stored in the ledger, the forecast records hash, size and renderer version, and `arena vision rebuild` redraws them (SPEC 15); (4) renderer Pillow `ImageDraw`, default bitmap font, no randomness, so the same context gives the same bytes; Pillow 13.0.0 (already pinned for the RAG extra) becomes a core dependency, the only new one; (5) a provider that cannot take images records `modality_unsupported`, never a text answer under the same id (I6); (6) `llm_vision`, `llm_vision_only` (evaluation arm only) and `agent_vision` are experimental, off, outside the headline board and the ensemble, evaluated by `lab/prereg/vision-charts-r1.md` (the paid run waits for the owner, H53); (7) real weather imagery (DWD radar) is only a feasibility note (H54).
- Alternatives rejected: sending the SVG as text (it is what the text forecasters already see); matplotlib or a headless browser (heavy new dependency, non-deterministic bytes); storing PNGs in the ledger (size, SPEC 15); a local vision model (needs a projector file and a new model entry; later if wanted); audio (see proposals).
- Date: 2026-11-28.

## 2026-11-28 · T410 to T413 · Implementation choices of the vision forecasters

- Decision: (1) a tool result's images are carried in `ToolResults.images` (pairs of call id and images) and the text result stays a string, so no existing code that reads tool results as strings changes; (2) the skip for a missing chart or a client without image support uses the existing reason `error` with the detail prefix `no_chart:` or `ModalityUnsupported:`, so the ledger schema (`SkipReason`) is unchanged; (3) `get_chart` counts as one of the agent's research calls; (4) the version strings carry the vision revision and the renderer version (`chart-r1-pillow<version>`), so a Pillow upgrade is a visible version change; (5) `llm_vision_only` is an evaluation arm only and is not in the catalog or wiring; (6) colour slots 21 and 22 were added for the two live-capable vision forecasters.
- Also: on the home page the two notes under "Questions for ..." used the dark-card note class, whose text colour is meant for a dark background, so the text was nearly invisible on the light page; they now use the normal `note` class. The electricity card says "answer due" one day earlier than the others on purpose: the day-ahead prices of day D are published at midday of D-1, the other topics resolve the day after.
- Date: 2026-11-28.

## 2026-11-28 · T408 · Tier D result: crypto and currencies; nothing launched or switched off

- Context: `lab/prereg/tier-d-crypto-currencies.md`, registered before the set was built or any call; one run (46184507665, US$0.33, 2.52M of 3.5M tokens, one parse failure of `agent`), card `docs/lab/tier-d-crypto-currencies.md`.
- Result (replay from price history, 59 to 60 questions per topic): H-D1 met (the analyst is not worse than `ml` on either topic; it follows `ml` closely: -0.0010 and -0.0019). H-D2 met on crypto for `agent_skills` (-0.0111) and `agent_analyst` (-0.0164) against `agent`, not met on currencies (+0.0029, +0.0023, intervals include zero). H-D3 met on crypto (the best arm beats the base rate, -0.0348) and not met on currencies, where the base rate is the best forecaster (0.252) and no arm beats it. H-D4: `agent_skills` costs 1.88 times `agent` per question, above the 1.75 limit; `agent_analyst` 1.36 times, within it.
- Reading, carefully: on crypto the replayed `ml` (0.226) beats the base rate (0.260) and `agent` (0.2415; difference to `ml` +0.0155, interval excludes zero), so the crypto gains of the analyst and skills arms come from following `ml`, not from the language model adding information; on currencies nothing beats the base rate. This is one replay of one regime, not the live record (I4).
- Decision: Tier D alone launches nothing and switches nothing off (as Tier C). The live comparison (`lab/prereg/live-agents-comparison.md`) decides.
- Date: 2026-11-28.

## 2026-11-28 · T414 · Lab limit raised to US$5.00; vision evaluation builder

- Context: the owner answered H53 (2026-11-28): the lab limit is US$5.00 for the vision evaluation (US$3.19 spent; estimate about US$1.0, worst case about US$1.4). `BUDGET_LIMIT_USD`, `LAB_BUDGET.md` and SPEC L5 now say 5.00.
- Decision: the result builder `arena lab vision-eval` (`src/arena/lab/vision_eval.py`) was written after the pre-registration and before any call, from the pre-registered rules; eval rows of `agent_vision` carry the number of charts requested (`charts`) for the attribution rule. The paid runs are dispatched from `main` after PR #69 is merged.
- Date: 2026-11-28.

## 2026-11-28 · Every wired experimental forecaster goes live (owner decision, staged)

- Context: the owner asked (2026-11-28) for all forecasters to be live and chose "all on, cap raised to a measured number". Dry runs of `morning.yml` from `main` (`only=agent_hybrid`: installs, models and the index build finished in about four minutes, the morning job itself in 22 seconds; `only=agent_committee` for the A2A install) showed no install or time problem; a dry run has no LLM client, so tokens were computed from the stored evaluations.
- Measured per sampled question (evaluation runs, tokens): `agent` 4.0k to 4.2k, `agent_quant` 7.7k to 9.3k, `agent_analyst` 6.7k to 7.1k, `agent_skills` 8.2k to 11.3k, `agent_committee` 14.3k; requests per question 1.2 to 3.1. With 3 questions per topic (15 a day) the live set needs about 1.2 million tokens and about 360 requests a day (today's live set used about 207,000 tokens and 66 requests).
- Decision: the daily token cap is 1,500,000 and the request cap 600 (workflows, code defaults, SPEC 9.4); the morning job timeout is 90 minutes; flags default to `1` in `morning.yml` (not repository variables, S4) for `agent_hybrid`, `agent_quant`, `agent_analyst`, `agent_graph_skills`, `agent_hybrid_skills`, `agent_committee`, `agent_vision`, `llm_vision`, `llm_context_cal` and `bandit_hedge` (`agent_skills`, `llm_local_ft`, `agent_graph`, `llm_local` already were). Setting a repository variable to `0` switches one off. Each stays experimental with its frozen version, outside the headline board and the ensemble (L1, I7 unchanged). Cannot go live: `llm_vision_only` (evaluation arm), `sentiment` (backtest only), `human_panel` (never wired), `llm_router` (closed), `llm_plain` (retired by the owner).
- New safeguard: the lock discards a whole batch if it passes while forecasting, so an experimental forecaster that would start less than 15 minutes before the lock records a skip (`error`, detail `run_time_budget`) instead (`EXPERIMENT_GUARD` in `ops/jobs.py`, tested); the core forecasters never stop.
- Alternatives rejected: turning on only the forecasters that passed (the owner asked for all); keeping the 500,000 cap (later forecasters would hit `budget_exhausted` on busy days); setting repository variables (not allowed for the agent).
- Risk to watch the next morning: coverage and skips per forecaster, `budget_exhausted` on any core forecaster (must be none), `run_time_budget` skips, parse failures, version strings.
- Date: 2026-11-28.

## 2026-11-29 · T414 · Vision evaluation result (vision-charts-r1): neither vision forecaster beat its text counterpart; nothing launched or switched off

- Context: the pre-registered test (`lab/prereg/vision-charts-r1.md`) ran on 330 replayed questions in three runs from `main` (US$0.87, no skips, no cap reached); the first dispatch was refused at no cost because the workflow whitelist lacked the vision names (fixed in #75). Card `docs/lab/vision-charts-r1.md`.
- Result (pooled, day-block 95% intervals): H-V1 not met (`llm_vision` minus `llm_context` -0.0019 [-0.0117, +0.0083]); H-V2 not met (`agent_vision` minus `agent` -0.0005 [-0.0102, +0.0083]); H-V3 met (`llm_vision_only` minus base rate -0.0446 [-0.0601, -0.0248]: the model forecasts better than the base rate from the chart alone, so it does read charts, though the chart-only arm is worse than `llm_context` by +0.0257 [+0.0060, +0.0458], clearly so on weather); H-V4 met for all three arms (cost ratios 1.04, 0.74 and 1.06, no parse failures). Both attribution rules are not met: no gain exists to credit, and `agent_vision` never completed a `get_chart` call in 330 questions (0%).
- Limit stated on the card: the stored rows count successful `get_chart` calls only, so a failed attempt would also read as 0%; the token use per question (about 4,350 to 4,620 against 3,970 to 4,300 for `agent`) is consistent with the model never asking for a chart. If the owner wants this settled, a small change records failed chart calls too (proposal, not built).
- Decision: a replay result alone launches nothing and switches nothing off. `llm_vision` and `agent_vision` stay live as experiments by the owner's decision of 2026-11-28 and the live comparison after 30 official days judges them (their frozen versions are unchanged, I8).
- Date: 2026-11-29.


## 2026-11-30 · Four experimental forecasters retired (owner decision, cost and usefulness)

- Date: 2026-11-30.
- Context: the owner looked at the live leaderboard (20 rows) and asked to retire the experimental AI agents that cost money and do not help a reader. The first full batch with every flag on (2026-11-30) ran 13 experimental forecasters; only `agent_analyst` met a pre-registered rule.
- Decision: `agent_quant`, `llm_vision`, `agent_vision` and `llm_context_cal` stop forecasting: `retired=True` in the catalog, status "retired", flag defaults 0 in `morning.yml`. `agent_hybrid`, `agent_hybrid_skills` and `agent_graph_skills` have no evaluation of their own and the replay harness cannot test them (no retriever; the LangGraph skills agent is `agent_skills` through another runtime); on the owner's answer they stay live for the pre-registered live comparison (`lab/prereg/live-agents-comparison.md`) and are retired afterwards if no edge shows. Kept live: also `agent_analyst`, `agent_skills`, `agent_committee`, `llm_local_ft`, `bandit_hedge`, and the headline `agent`, `agent_graph`.
- Why this is not tuning on the live record (I8): the reasons are cost and the pre-registered replay results (rules not met, no gain over the text counterpart), not how any live question resolved.
- Records: nothing is deleted or edited (I2); earlier forecasts, scores, cards and the Lab entries stay; ids are never reused. Retired rows leave the live board because the site shows a retired id only when it forecast in the latest batch.
- Token cap: left at 1,500,000 until the first retired-set day's usage is read from the manifests; lowering it is a separate measured step (I5).
- Alternatives: keep everything running (clutter and cost); retire all seven (loses the live comparison for three agents).

## 2026-11-30 · T419-T422 · Track-record memory for an agent (`agent_memory`); lab limit US$6.50

- Date: 2026-11-30.
- Context: the owner asked for some kind of agentic memory in the forecasters, to show agent engineering that goes beyond tools and prompts. The project already has `similar_past_questions` (a retriever over resolved questions), skills, and `bandit_hedge` (a learner under a frozen algorithm).
- Decision: a new experimental forecaster `agent_memory` = `agent_skills` plus `recall_memory`, a memory of the agent's own record built **by code** from resolved questions (no language model writes it, so it cannot hold hindsight prose): a calibration card for the kind of question (own mean forecast against the YES rate, own Brier against the constant YES rate, a reading only from at least 8 earlier forecasts) and the closest earlier cases. Leakage rule (I3): only cases whose answer arrived before the forecast time, never the question itself; a unit test with a planted future resolution proves it. Flag `ARENA_AGENT_MEMORY` default 0; no live forecast until its pre-registered walk-forward replay (`lab/prereg/agent-memory-r1.md`, written before any call) is read and the owner decides.
- I8 reading: the memory grows as questions resolve, but the algorithm, constants and prompt are frozen under `memory-r1` and versioned, like `similar_past_questions` and `bandit_hedge`; this is a designed learning mechanism, not tuning on a specific live result.
- Rejected: an LLM that writes lessons after each resolution (Reflexion-style): a paid call per resolved question, and the lessons can carry hindsight; kept as a possible `memory-r2` after r1 is read. A vector store of memories: `similar_past_questions` already covers retrieval and the memory is small.
- New component, no new dependency. Lab limit raised from US$5.00 to US$6.50 by the owner (US$4.06 spent) for one run of about US$1.1 (US$1.6 at the caps), dispatched from `main` with the owner's OK.

## 2026-11-30 · T422b · The first agent-memory run was cut off by the provider's account limit; it is repeated unchanged

- Date: 2026-11-30.
- What happened: the three runs (46451031246, 46451037410, 46451043731) finished "successfully" as jobs, but the Anthropic account's own API usage limit was reached during them (every failed call says: "You have reached your specified API usage limits. You will regain access on 2026-12-01 at 00:00 UTC"). `agent` answered all 330 questions; `agent_skills` answered 63; `agent_memory` answered none (each unanswered question is a recorded `error` skip, I6). About US$0.31 was spent (LAB_BUDGET).
- Decision: no result is built or published from these runs; the arms are not comparable (different question sets answered) and the cause is infrastructure, not data. `lab/prereg/agent-memory-r1.md` says "one run, once"; a run invalidated before it produced data for the arm under test, by an external limit, is repeated **unchanged** (same sets, arms, seeds, caps, code) once access is back, and this entry is written before the repeat. Nothing is tuned between the attempts (I8).
- Cost: total US$4.37 after the attempt; the repeat is about US$1.1 (US$1.6 at the caps), inside the approved US$6.50 limit.
- Note for the owner: the provider-side limit is separate from the arena's own caps; it is set in the Anthropic console, and the daily forecasts share it with lab runs (HUMAN_TODO H58).

## 2026-11-30 · T422b · Agent memory result (agent-memory-r1): the memory was not used, so nothing is credited to it; stays off

- Date: 2026-11-30. Runs 46453490952, 46453495594, 46453501244 (the repeat after the provider limit was reset; US$1.06; total US$5.43 of US$6.50). Card `docs/lab/agent-memory-r1.md`, result `evals/results/lab-agent-memory-r1.json`.
- Result (330 questions, day-block 95% intervals): H-M1 not met (agent_memory minus agent_skills +0.0029 [-0.0037, +0.0092]); H-M2 met (minus agent -0.0168 [-0.0302, -0.0031]), but the same gap exists for agent_skills (-0.0197 [-0.0336, -0.0037]), so it comes from the skills, not the memory; H-M3 not met: the agent called `recall_memory` on 3 of 330 questions (0.8% of the 132 answered questions after the first ten batch days of each set; the rule needed 50%); H-M4 met (1.02 times the cost of agent_skills, 0% parse failures).
- Reading: the experiment mostly compared agent_skills with itself. The model preferred loading skills (it loaded one on 196 of 330 answers) and almost never used a tool it was merely offered, even with an instruction to call it once early. This is a tool-use result, not evidence about whether a memory of the agent's own record could help.
- Decision: nothing launches and nothing changes (I8). `agent_memory` stays off (status "evaluated, off"). The pre-registration allows one run; a `memory-r2` would need a new pre-registration and the owner's OK. Proposal for the owner (not built): put the calibration card into the prompt (no tool call needed), keeping the same code-built memory and the same as-of filter, and test it the same way.

## 2026-12-01 · T424-T428 · vLLM as an evaluation-only serving benchmark (owner request)

- Date: 2026-12-01.
- Context: the owner asked to add vLLM to raise the project's impact on hiring managers. The live open models run on llama.cpp on the runner CPU. GitHub runners have no GPU; vLLM has an x86 CPU backend (SOURCES).
- Decision (owner chose "CPU serving benchmark in CI" and "evaluation only"): vLLM is a lab component, not a live forecaster. `arena.llm.vllm_server.VllmServer` starts `vllm serve` inside a job and always stops it (S9); `arena lab vllm-bench` runs the same `llm_context` prompts on the live llama.cpp setup and on vLLM (1, 4, 16 concurrent requests) and writes a labelled `LabResult`; the manual workflow `vllm-bench.yml` runs it (no secret, no cost). Pre-registered in `lab/prereg/vllm-serving-r1.md` before any run (H-S1 to H-S4).
- New dependency: `vllm` 0.34.0 (Apache-2.0), pinned in `requirements/vllm.txt`, installed only in that workflow, never in `make setup` or `make check`; unit tests use fake processes and clients, so nothing imports vLLM in CI.
- Rejected: replacing llama.cpp in the live job (runtime risk, a heavy dependency, and no GPU to justify it); a GPU run (needs the owner's account and spend, S2: possible later as a HUMAN_TODO with a notebook); LoRA serving (not stated for the CPU backend).
- Limits stated: one CPU runner, 24 questions, bf16 against Q4_K_M, llama.cpp measured sequentially as the live job runs it.

## 2026-12-01 · T428 · vLLM serving result (vllm-serving-r1): faster at concurrency, cold start 120 s; llama.cpp stays live

- Date: 2026-12-01. Run 46493845766 (free; no secret, no API call). Card `docs/lab/vllm-serving-r1.md`, result `evals/results/lab-vllm-serving-r1.json`. The first two attempts failed in the install and start steps before any vLLM measurement (wheel URL 404, `vllm` not on PATH); fixes were operational (wheel index, executable path, model pre-download, request and job timeouts), and the pre-registration text changed only in its cost line (job timeout 150 minutes). No threshold or rule changed.
- Result (24 questions, one 4-vCPU CPU runner): H-S1 met (vLLM at 16 concurrent requests answered 8.85 times as many requests per second as llama.cpp one at a time: 0.3123 against 0.0353); H-S2 met (24 of 24 answered on both); H-S3 **not met** (cold start stored as 120.0 s, rule under 120 s, a hair over; the stored value is rounded to 0.1 s); H-S4 met (Brier 0.2321 against 0.2498, descriptive: bf16 against Q4_K_M).
- Reading: at one request at a time vLLM was about as fast as llama.cpp (0.0385 against 0.0353 requests per second); the gain comes from batching concurrent requests, which the live job does not do (one question at a time per forecaster). Latency per request rises with concurrency (median 41 s at 16 against 27 s at one).
- Decision: nothing changes live (I8): `llm_local` and `llm_local_ft` stay on llama.cpp. A serving change would need a design where several questions are answered at once, a new pre-registration and the owner's OK.

## 2026-12-03 · T429 · Committee skeptic cut off at its output limit: `skeptic-r4` (owner decision)

- Date: 2026-12-03. Cause, from the stored traces of 2026-12-01 to 2026-12-03: on the 18 questions that ended as an `error` skip ("skeptic failed: no JSON object in the reply", 16 of 18; the other two an invalid or incomplete object), both the skeptic's first call and its repair stopped with `max_tokens` at the 1,024-token output limit, so the JSON object was cut off. The prompt (`committee_skeptic_v2`) and the parser (`extract_object`, `parse_critique`) behave as designed. The failures were recorded as skips, never guessed (I6).
- Decision (owner chose to apply it): `SKEPTIC_MAX_TOKENS` 1,024 to 2,048 and the skeptic revision `skeptic-r3` to `skeptic-r4`, so the committee's version string changes visibly (I8: a new frozen version; no prompt, threshold or outcome-based change). The committee stays experimental, outside the headline board and the ensemble. Effect: the next morning run from `main`; the 4 Dec ledger is read afterwards for `error` skips.
- Cost: the skeptic is one call per question; the larger limit only matters on replies that would have been cut off.

## 2026-12-03 · T222b · SMARD publishes the next day's generation forecasts after the lock, every day: the renewables idea is closed

- Date: 2026-12-03. Read the `arena data smard-forecasts` probe lines of the morning and evening runs from 2026-11-21 to 2026-12-03 (132 observations over wind onshore, wind offshore and solar).
- Result: every forecast chunk was created at about 17:06 UTC (all 132). In the 81 morning checks (before the 09:30 UTC lock) tomorrow was covered 0 times; in the 51 evening checks it was covered 45 times. So the forecast for day D+1 appears at about 17:06 UTC on day D, after the lock of the batch that asks about D+1.
- Decision, as the task says: D+1 renewable forecasts are not available at forecast time (I3), so a feature built from them would either leak or be empty. The idea of renewables forecasts as ML features for next-day questions is closed; a vintage archive is not designed. Reopen only if SMARD changes its publication time (the probe keeps running).

## 2026-12-03 · T301b · Stacking on the live record (lab result, free)

- Date: 2026-12-03. `arena lab stacking` on the ledger of 2026-12-03: 472 questions answered by every peer, walk-forward with a two-day outcome lag. The pandas and scikit-learn Pipeline stacker had Brier 0.1502 against 0.1826 for the equal-weight mean (difference -0.0324 [-0.0490, -0.0192], interval below zero) and 0.1520 for `ml` (difference -0.0018 [-0.0087, +0.0047], interval includes zero). Card `docs/lab/stacking.md`, result `evals/results/lab-stacking.json`.
- Reading: learning weights beats averaging the forecasters, and matches `ml`, not more; a mechanism check of the DataFrame stack, not a proposal for a new forecaster. Nothing launches (I8).

## 2026-12-03 · T093 · The ensemble registers itself on Monday 2026-12-07, not before

- Date: 2026-12-03. The ensemble needs 300 resolved common-set forecasts (75 questions answered by all four members) among the batch days up to 2 days before the ISO week's Monday and from the official start on. For the week of 2026-11-30 that cutoff was 2026-11-28 with 36 official questions (below 75), so it was correctly not registered; for the week of 2026-12-07 the cutoff is 2026-12-05 and the official record already has 114 common questions (standings snapshot of 2026-12-03), so it registers with the batch of Monday 2026-12-07. No action is needed beyond reading that batch; T093 waits until then.

## 2026-12-03 · T440 · `llm_own`: Qwen3.5-4B (licence verified); the Claude-teacher part is blocked on the owner (H62)

- Date: 2026-12-03. Context: the owner asked for the project's own trained LLM forecaster, started from Qwen3.5-4B, improved with an accuracy programme (plan Part B), learning daily, and trained on Claude Haiku 5.5.
- Step 0, licence: `Qwen/Qwen3.5-4B` is Apache-2.0 and ungated (SOURCES). **Licence verified.** No official Qwen GGUF; `ggml-org` and others publish Apache-2.0 GGUF builds and the fine-tuned model must be converted by us in any case. The architecture is new (hybrid linear attention, vision tower); the first CPU timing run and the notebooks' first cell confirm that it loads and trains with the pinned tools, else the fallback is Qwen3-4B-Thinking-2507, then Qwen3-1.7B (each with its own Step 0).
- Terms gate: Anthropic's current Usage Policy and Commercial Terms restrict using outputs to train other models without prior authorization (quotes in SOURCES, item H62). The agent does not interpret them and does not use Claude outputs for training until the owner decides. The code path exists (`own_teacher.py`) but refuses to run without an explicit decision id. The plan's fallback (real outcomes, the `ml` teacher, code-written as-of rationales) is what PR 1 prepares, so everything else proceeds. This also affects how the earlier distillation experiment (2026-11-22) should be read: noted in H62 for the owner.
- Honest scope stays: no from-scratch pre-training; mid-training, SFT with a probability head, RL with a Brier reward, a daily update, all pre-registered (`lab/prereg/llm-own-r1.md`); free GPU notebooks run by the owner; zero spend.


## 2026-12-03 · T444/T445 `llm_own`: notebooks, probability head, RL, daily update

- **Context.** The owner asked for our own trained LLM forecaster (Part B), on free GPU notebooks the owner runs, zero spend.
- **Decision.** The shipped probability comes from the YES/NO logit margin (one forward pass, no parse failures), trained with binary cross-entropy against soft targets; the RL stage (GRPO, Brier reward) trains a text probability, so it is kept only if gate R (validation Brier below the SFT model, calibration not worse) says so, and the stacking layer is refitted afterwards. The notebooks are generated by `scripts/make_own_notebooks.py` so they are reviewable and compile-tested; each starts with a GPU, bf16 and flash-linear-attention check and defaults to `DRY = True`. The daily update is a promote-or-keep rule (margin 0.003, 14-day window, drift alarm 7 days); `own-update.yml` is manual and a dry run only, because the adapter step has not been shown to fit the CPU runner (H61).
- **Alternatives.** Hand-edited notebooks (drift, no tests); text-only SFT imitating rationales (the earlier fine-tune answered near 50%); scheduling the update before a smoke run.
- **Registration.** `llm_own` is catalog slot 24, status `built_off`, flag default 0, outside the board and ensemble (SPEC L1). The dataset export (T444b) is still open, so the owner cannot start the notebooks yet.

## 2026-12-03 · T444b dataset export: scope and prompt match

- **Context.** The pre-registered pool names history replay for all five topics and several thresholds per question day.
- **Decision.** The first export replays **power** (walk-forward `ml`, refit every 91 days on targets up to the day before), **crypto** and **currencies** (the unfitted production models) from recorded sources, plus the **three frozen comparison sets** as `test` (the same subsets the agent evaluations used; every day of those files is removed from train and validation). Weather and Wikipedia attention cannot be replayed: past DWD forecasts are not archived, so their only training rows would be live resolved days (few). Threshold augmentation is left for T444c. A row whose `ml` probability is missing is dropped and counted (I6), never given a stand-in. `sft` is the train block only; `val` is separate (the stacking layer, mixture weights and gates are chosen there); `rl` is the train rows with sample weight above 1 (`ml` wrong or within 0.15 of 50%; on crypto and currencies almost every row qualifies because their `ml` sits near 50%).
- **Prompt match.** History has no peer forecasts and no track-record memory, so training prompts carry `ml`, the base rate and the digested numbers only (`own_features.TRAIN_FEATURES`). The live forecaster is wired with the same switches (peers and memory off), so the model sees at serving what it saw in training; adding them is a new `FEATURES_REVISION` and a retrain.
- **Alternatives.** Replaying weather with today's forecast as a stand-in (leaks the future, I3); filling a missing `ml` with 0.5 (I6); committing the 55 MB plain history (compressed deterministic files instead).

## 2026-12-03 · T449 open-model teacher for `llm_own`: Qwen3.5-9B

- **Context.** Claude (H62), OpenAI and Gemini restrict using outputs to train other models, and calling them costs money. The owner asked which open model can be the distillation teacher.
- **Decision.** `Qwen/Qwen3.5-9B` (Apache-2.0, verified 2026-12-03, revision pinned). It is the 4B student's sibling (same tokenizer and template, so margins are comparable), fits a free 16 GB GPU in 4-bit, and thinking can be switched off. It gives probabilities only (YES/NO margin on the student's prompt), no rationale text, so it cannot write hindsight. Its labels are used only for rows after its release (2026-03-02) because the card states no knowledge cutoff and its pre-training may contain real outcomes. The arm is pre-registered as an ablation (amendment to `lab/prereg/llm-own-r1.md`).
- **Alternatives.** gpt-oss-20b (Apache-2.0 weights, but OpenAI's usage policy on "OpenAI models or outputs" may reach it: left for the owner); Kimi and DeepSeek (licences not verified); anything above about 14B (does not fit the free GPU); rationales from the teacher (text can carry hindsight and is slower).
- **Expectation, stated in advance.** A 9B model reading the same numbers may be no better than `ml`; then the arm is dropped and that is reported.

## 2026-12-03 · T460-T474 · AWS: Bedrock, Amazon Ergo, serverless, at minimum cost (owner request)
Context: the owner asked for real cloud infrastructure for its hiring impact (Amazon Bedrock with Amazon Ergo, Lambda and other AWS components), the account and a US$10 monthly cap being theirs, Ergo evaluated by a pre-registered replay first, and all of: a serverless Ask API, a shadow copy of the jobs, keyless GitHub OIDC with Terraform applied, Bedrock batch and Guardrails. Until now `infra/aws` was validated in CI and never applied (2026-11-22, T292).
Decision: (1) Keyless access only: GitHub OIDC, three roles scoped by `sub` (plan: pull requests and `main`, read-only; deploy and bedrock: the GitHub environment `aws` only), no access key anywhere (a unit test fails if one appears). (2) The hard cost cap is a budget action that attaches a deny-all policy to the deploy and Bedrock roles at 100% of US$10; the layers below it are API throttling, reserved concurrency, a DynamoDB meter and max tokens. (3) The ECS service and its load balancer stay designed but off (`enable_container_api = false`): the load balancer alone costs about US$16 a month, over the cap; Lambda and an HTTP API replace it. (4) Ergo is a lab arm first (`ergo-r1`), never live from a replay alone; only batch days after its May 2026 knowledge cutoff count (I3). (5) Ergo's outputs are not used to train `llm_own`: the pages read name no output-use terms and no weights licence, so "not allowed" until read (SOURCES). (6) The Ask API is opt-in and off until the owner decides H68, because it changes the promise "nothing you type is sent anywhere"; it only rewords facts, falls back to the facts when a number is not grounded, and logs no question text.
Alternatives: EC2 or Fargate for the API (cost, and always on); a long-lived IAM user key in repository secrets (rejected: S3, and OIDC is the standard); self-hosting the 1.1T open weights (fits no hardware here, licence unnamed); making the estimate or Ask path call Ergo for forecasts (rejected: a forecast of record exists only before its answer, I1).
Not built, stated plainly: the shadow job runner (T470) and Bedrock batch inference (T466). The runner needs the replay-from-stored-snapshot step designed first; deterministic forecasters can be recomputed from the stored morning context, but a live re-fetch at 09:05 UTC would see different data, so parity would measure the data, not the code. The comparison (`arena health shadow-parity`) is built. Terraform could not be run in this session (a downloaded `terraform` binary was blocked by the permission system, so no workaround was tried): `terraform fmt` and `validate` for both stacks run in the CI job `terraform`, and a failing line there is the first thing to fix.
Made by: agent (scope and the US$10 cap by the owner)

## 2026-12-04 · T460 · AWS region: eu-north-1 (the organization's policy decides)
Context: the owner's account was created inside an AWS Organizations organization whose service control policy (`AdvancedModeRegionRestrictionSecurityControlPolicy`, read by the owner 2026-12-04) denies every action except Bedrock model calls outside `eu-north-1`, `us-east-1` and `us-west-2`, and in `us-east-1` and `us-west-2` allows only a list of mostly global actions (IAM, STS, Budgets, CloudFront and so on) that excludes `s3:CreateBucket`. The first `terraform apply` of the bootstrap in us-east-2 failed with an explicit-deny error on `s3:CreateBucket`. A second policy (`ManagedAccountSecurityControlPolicy`) blocks `sso:CreateInstance`, leaving the organization, and roles under the path `/managed/`; our roles are outside that path.
Decision: every region default moves to `eu-north-1` (Stockholm): the bootstrap, `infra/aws` (it was eu-central-1, also denied), the S3 backend and the workflow fallbacks. Model calls get their own optional setting (`bedrock_region`, repository variable `AWS_BEDROCK_REGION`), because Bedrock InvokeModel and Converse are allowed from any region; the Guardrail and batch jobs can only be created in `eu-north-1`, so the Ask API keeps its model calls in the same region unless Ergo is not offered there.
Alternatives: editing the owner's policies (rejected: it is an intended guardrail, and the owner holds the account's cost safety net there); a second account (rejected: it avoids the control instead of using it).
Not verified: whether Amazon Ergo (or its global inference profile) is available from eu-north-1; the owner checks Bedrock model access in Stockholm.
Made by: agent

## 2026-12-04 · T460 · OIDC subject uses immutable claims
- Context: `aws-plan` could not assume the plan role. The repository uses GitHub's immutable subject claim (Settings, Actions, General, OIDC), so the token `sub` is `repo:<owner>@<id>/<name>@<id>:...`, not `repo:<owner>/<name>:...`.
- Decision: the trust policies are built from `var.github_subject_prefix` (default `JASHD12@77898132/forecast-arena@1455059307`). The owner edited the three roles by hand in the console; Terraform now matches, so an apply does not revert it.
- Alternatives: switching the repository back to the default template (a repository setting, S4; and the immutable form survives renames, which is safer).

## 2026-12-03 · T430-T434, T455-T459 · Ask any question: labelled estimates, a trained selector and a router (owner request)
Context: the owner asked for "Ask any question" on the five topics, with the forecaster chosen by a trained, pre-registered selector (D2) and a router that decides which path and model answers (added the same day). Decision D1 of the owner reverses the 2026-11-22 decision, which declined any threshold nobody had published.
Decision: (1) Estimates for a typed threshold are allowed as labelled estimates, computed in the browser from `meta["dist"]` of the morning `ml` forecast; they are never forecasts of record, never in the ledger or a board (I1, I4), and `ml`'s probability is unchanged (tested byte for byte). (2) The selector (`arena.lab.selector`) is evaluated walk-forward before the page uses it. (3) The router (`arena.lab.router`) routes by intent with the guard regexes as a hard override; a route trace is shown on every answer.
Results (all free, read-only on the ledger, published whatever they show): selector: H-SEL1 not met (select minus ml -0.0094, 95% interval [-0.0192, +0.0018], 371 official questions), H-SEL2 met (blend beats the equal-weight mean), H-SEL3 and H-SEL4 met; so locked questions still lead with `ml`, and estimates use the P2 selector. Estimates: H-EST1 not met for crypto (ECE 0.123), currencies (0.100) and weather (0.138); power is not yet measured because its forecasts carry no `dist` before 2026-12-04. Router: H-RT1 not met (accuracy +0.103, interval [-0.073, +0.319]), H-RT2, H-RT3 and H-RT4 met, so the page routes with rules.
The estimate gate is conservative on purpose and it is my own reading of the pre-registered rule, flagged for the owner: D1 allowed estimates, but the pre-registration says a topic is offered only where H-EST1 is met or not yet measured, so with today's record the feature is effectively open only for power, as "not yet measured", from the morning run of 2026-12-04. The owner may override this with a recorded decision; I did not, because showing a probability the replay found miscalibrated (weather, for example, is under-confident) would put a number on the page that the project's own test rejects (I5).
Alternatives: a fixed lead rule (kept as the fallback); showing all topics with a warning (rejected, see above); the classifier alone as router (rejected by H-RT1); estimates up to 7 days (not started: proposal T435, needs a per-lead backtest gate and, for weather, an archive of multi-day forecasts first).
Re-run note: `arena lab router` is deterministic, so a re-run after a formatting change reproduces the same numbers; the selector and estimates results are re-run on later ledger data, which may open more topics. No threshold or prompt was changed because of a live outcome (I8).
Made by: agent (D1 and D2 by the owner)

## 2026-12-04 · T467 · EU and German data rules for the AWS parts (owner instruction)
- Context: the owner asked that all EU and German data rules be followed. The stack is in eu-north-1 and the replay uses public, non-personal data (S12). The risk is the Ask API: typed text could be personal data, and Ergo is only available through `us.` and `global.` inference profiles, which may route outside the EU.
- Decision: the Ask API stays off until an EU-only Ergo profile exists or the owner accepts the transfer (H68, H69). Any live version needs an explicit consent checkbox, a privacy notice and Impressum, no question text in logs (already designed) and the existing research-and-not-advice notice. Replays send only public as-of data. No legal advice is given by the agent.
- Alternatives: route Ask API calls through a EU-region Claude/other model (not in scope, SPEC); drop the Ask API (owner's call).

## 2026-12-04 · T467 · Ask API can go live only on an EU inference profile, with consent
- Context: the owner asked whether the Ask API can go live under EU and German rules. Ergo is offered only as `us.` and `global.` profiles (no `eu.` profile found 2026-12-04); AWS says global routing may process prompts in any commercial Region and is unsuited to GDPR-scoped data, while geographic EU profiles stay in EU Regions.
- Decision: the Ask API does not need Ergo (it only rewords published facts). It is built to run only on an `eu.*` profile: Terraform refuses another id (`ask_model_id` validation, a precondition, IAM limited to `eu-*`), the handler refuses a non-EU `MODEL_ID` and any request without `consent: true`, and the cost meter needs explicit model prices. Ergo stays a lab arm that sees only public as-of data. The model id and prices are left empty until the owner picks an EU model after checking the Bedrock console (not guessed, I5).
- Still open before go-live: owner's privacy notice and imprint (H69), `ask.html` opt-in checkbox and the updated privacy and SPEC wording (T469), H68. Not legal advice.
- Alternatives: accept `global.` with a notice (not recommended); wait for an EU Ergo profile.

## 2026-12-04 · T460 · The default apply must not read the VPC
- Context: the first `aws-apply` run planned 12 resources, then failed with `ec2:DescribeVpcs` not allowed for the deploy role. The default VPC data sources were read on every run but only used by the container API (ALB, ECS), which is off.
- Decision: the data sources are guarded by `enable_container_api` (`count`), and the deploy role gets no EC2 rights. If the container API is ever turned on, its rights are added then, with the owner's approval.
- Alternatives: `ec2:Describe*` on the deploy role (needs a manual bootstrap re-apply and widens the role for something that is off).

## 2026-12-04 · T460 · The deploy role may modify the monthly budget only
- Context: the second `aws-apply` created the S3 bucket, ECR repositories and CloudFront origin access, then failed on `budgets:ModifyBudget` for the 80 percent alert budget `forecast-arena-monthly`.
- Decision: a statement `MonthlyBudget` on that one budget ARN. The kill-switch budget `forecast-arena-hard-cap` and its deny-all action stay out of the deploy role's reach. Applying it needs the owner (H71), because it changes a role.
- Alternatives: `budgets:*` on `*` (too wide); dropping the 80 percent alert (the bootstrap hard-cap budget already mails at 50, 80 and 100 percent, so this is the fallback if the owner prefers no change).

## 2026-12-04 · T429 · Committee check after the skeptic fix (scheduled check, no change made)
- Finding: the 2026-12-04 ledger batch shows `agent_committee` on `skeptic-r4` but `out-1024`, not the expected `out-2048`; 11 forecasts, 4 skips `skeptic failed: ValueError: no JSON object in the reply`, 32 skips `not in today's LLM sample`. Before the fix the failures were 2 to 8 a day, so they persist at the low end. Site rebuilt (Built 2026-12-04 09:21 UTC); morning, evening, resolve green.
- Decision: no change (I8). Whether to raise the output cap to 2048 is for the owner, as a new forecaster version with a backtest.

## 2026-12-04 · T460 · No second budget in the main stack (H71 dropped, owner's choice)
- Context: the deploy role could not create the 80 percent alert budget (`budgets:ModifyBudget`), and fixing it needed the owner to re-apply the bootstrap (H71). The bootstrap already has the hard-cap budget that mails at 50, 80 and 100 percent and attaches the deny-all policy at 100 percent.
- Decision: the duplicate budget and its two variables are removed from the main stack, and the deploy role gets no budget write rights (the `MonthlyBudget` statement of the earlier decision is withdrawn; it was never applied). Nothing about the cost cap is weakened.
- Alternatives: grant `ModifyBudget` on the monthly budget and re-apply the bootstrap (H71).

## 2026-12-04 · T476 · Opt-in LangSmith export; LangGraph surfaced, no more LangChain (owner choice)
- Context: the owner asked whether LangChain, LangGraph or LangSmith add hiring impact. LangGraph is already a real forecaster (`agent_graph`), `langchain-core` and `langsmith` are installed as its dependencies, and tracing is already OpenTelemetry GenAI spans.
- Decision: no LangChain chains (they would duplicate the project's own client wrapper that carries the budget guard and the fake LLM). LangGraph is made easier to find (recruiter rows, README). An off-by-default export sends the existing spans to LangSmith over OTLP, EU API URL, **metadata only** (a whitelist of attribute names; free-text status messages dropped), https only, key only by name (`LANGSMITH_API_KEY`, mapped from the secret `ARENA_LANGSMITH_API_KEY`; the `ARENA_` prefix is not used for the env name because `Settings.from_env` rejects unknown `ARENA_` keys). Needs the owner's account, terms, secret and approval (H72); the agent never runs it before that.
- Encoder: the OTLP protobuf for the few messages used is written by hand (about 80 lines) instead of adding `opentelemetry-proto` to the pinned set the `check` job installs; its bytes were decoded with the official package in a scratch directory, and a test repeats that when the package is present. If LangSmith refuses the first real send, the message is printed and the encoder is fixed from it.
- Alternatives: LangSmith as the primary tracer (a US-based dependency for what OpenTelemetry already does, rejected); `opentelemetry-exporter-otlp-proto-http` (more dependencies in the locked set); sending OTLP/JSON (acceptance not stated).

## 2026-12-04 · T440 · Qwen 35B-A3B as the base of `llm_own`: considered, not adopted (owner choice)
- Context: the owner asked whether "Qwen4-35B-A3B" (open weights, Apache 2.0, 3B active parameters, 1M context, a quantized build for one GPU) can be the base of `llm_own`. Two web searches on 2026-12-04 found no announcement or model card for a Qwen4. The model that matches the description is **Qwen3.6-35B-A3B** (April 2026, reported Apache 2.0, 35B total and 3B active, multimodal, 262K native context extendable to about 1M; third-party pages and a Hugging Face mirror). The official model card was **not read**, so the licence and sizes here are not yet verified (Step 0 would do that, SOURCES).
- Decision: keep `Qwen/Qwen3.5-4B` as the base (`lab/prereg/llm-own-r1.md`). Reasons (size figures are my estimates, not measurements): (1) training runs on free notebook GPUs, and 4-bit weights of a 35B model need about 20 GB before activations, more than a free T4; LoRA on a mixture-of-experts model is also less routine than on a dense 4B; (2) `llm_own` is meant to run on the GitHub runner's CPU, which cannot hold a 35B model; (3) the base is fixed by the pre-registration, so a different base is a new pre-registered round (`llm-own-r2`) that the owner decides (AGENTS.md section 3), not an edit.
- What a future round would need: the official model card (licence, exact size, architecture, supported training and inference tools), a bigger GPU session or a hosted endpoint with its cost, its own Step 0 and pre-registration. Possible roles: a teacher in place of Qwen3.5-9B, or a reference arm that is not trained.
- Alternatives: swap the base now (breaks the pre-registered comparison); use it only as a teacher (needs a larger GPU).

## 2026-12-04 · T466b · Batch smoke before any batched replay
- Context: the owner asked for all remaining work in one PR. The batch flow can be built offline, but whether Ergo accepts Converse-type batch jobs, and the per-job record minimum, are unknown until a real job runs.
- Decision: `arena lab ergo-batch` and the opt-in `batch_smoke` input send three fixed public questions as one job and print the service's own message if it refuses. The pre-registered replay stays on the real-time path until the smoke shows the batch path works (no result depends on an untested path). Bucket and role names are derived from the account id (bootstrap naming), so no new repository variable is needed.
- Alternatives: batching the replay straight away (risks a wasted, capped run).

## 2026-12-04 · T470 / T444c / T435 · Proposals, not built (design needed first)
- **T470 shadow runner.** Recomputing deterministic forecasters from stored morning inputs means a replay path next to the as-of gateway (I3). Proposal: the shadow job re-runs `arena morning --dry-run` against the frozen morning snapshot files of the day (the same code and data, a different clock injected through `Clock`), writes the probabilities to the shadow bucket, and a parity check compares them with the ledger after the fact; it must never write to the ledger. It needs a Lambda container image (so a push to ECR after the stack exists), cannot be tested before T462, and the owner decides whether the shadow job is wanted at all. Left open.
- **T444c threshold augmentation.** The `ml` models expose only `probability(question, context)`, not their predictive quantiles, so repricing at the model's own quantiles needs a quantile accessor on each model first (a change to models whose live versions are frozen, I8). `threshold_levels` already exists for when that accessor exists. Left open.
- **T435 horizon addendum.** Already a proposal for the owner (DECISIONS); it needs a pre-registration per topic and lead and changes the question set (SPEC 2.9), so it waits for the owner's tick.

## 2026-12-04 · T477-T486 · Inference-engine brief and a project review (owner request)
- Context: the owner asked for a plan another agent can execute around vLLM, SGLang and TensorRT-LLM (after reading a post on building an inference engine), and for a review of everything built so far for cost, performance, efficiency and technique.
- Decision: the brief (`docs/project/handoff/inference-engines.md`) builds on the existing `vllm-serving-r1` code (generalise `VllmServer`, reuse `vllm_bench`) and starts with a free offline simulator of paged KV, chunked prefill and the two prefix-cache designs on the project's own prompts; GPU arms are the owner's (TensorRT-LLM is NVIDIA-only and no free GPU runner exists). The review (`docs/project/REVIEW-2026-12-04.md`) is ranked; every impact figure is an estimate from reading code. Reliability of the lock-time jobs comes first (`workflow-evidence` shares the ledger concurrency group). Hidden LLM retries stay off as decided earlier; an explicit, budget-reserved retry is listed as a trade-off, not a bug.
- Alternatives: building the engines into the live record (rejected, I4 and I8); a full rewrite of the ledger reader to a dataframe store (deferred: indexes and a sealed-day cache first, same outputs).

## 2026-12-04 · T444c · Threshold augmentation built (the 2026-12-04 proposal note was stale)
- Context: the proposal said the `ml` models expose no quantiles; since T431 they publish `dist`, which is enough.
- Decision: augment only the two-sided big-move templates of crypto and currencies, whose threshold appears in the text in a fixed format; power and weather are skipped and counted. Thresholds come from the model's distribution with a seed (never the outcome); the source's base rate is not carried to a synthetic row. Off by default, so existing training files stay byte-identical.
- Alternatives: all topics (needs per-template text rewriting, error-prone); a quantile accessor on the frozen models (unneeded, I8).

## 2026-12-04 · T092a · Human panel wired behind a flag, no allowlist
- Context: `forecasters/panel.py` (intake, pseudonyms, median of at least 3) existed, but nothing registered it.
- Decision: `panel` flag (off) plus `ARENA_PANEL_CSV_URL`; `ops/wiring._panel_forecaster` reads the published CSV when the morning job builds its forecasters, so only answers submitted before that run count (the evening job publishes the questions, so the window is evening to morning). A missing, unreadable or malformed sheet gives a `model_missing` skip with the reason, never a guess (I6). No token allowlist is configured: SPEC 8.7 says "if configured", and inventing a setting is the owner's call (add `ARENA_PANEL_ALLOWLIST` later if wanted). The public players keep their own pre-lock job (T161).
- Alternatives: a separate panel job like `players` (more code, same data); registering with the flag on by default (no panel exists yet).

## 2026-12-04 · T435 · Estimates up to seven steps ahead, crypto and currencies, double gate
- Context: the owner approved the horizon addendum for crypto and currencies. The live ledger has too few resolved days for leads of 2 to 7, and the next-day replay (H-EST1) already rejects the calibration of both topics on the live record.
- Decision: the lead estimate widens the published Student-t scale by sqrt(lead); nothing is fitted (I8). The pre-registered check (H-HOR1) is a **backtest** on the pinned fixtures (five coins for one year, ECB USD and JPY since 2019), labelled so everywhere (I4); result: every lead 2 to 7 met for both topics (ECE 0.016 to 0.049). The page answers a lead only if that lead is met **and** the topic's live next-day check is not `not met`, because the lead estimate rests on the same model. With today's record both topics are `not met` at lead one, so the site still declines every later day; the feature opens by itself if a later replay of the next-day check is met or not yet measured. This is stricter than the owner's request and is recorded so the owner can override it with a decision.
- Alternatives: opening the leads on the backtest alone (rejected: it would show a probability for day five that the project's own live test rejects for day one, I5); fitting a per-lead scale (a new versioned model, not a live tweak).
- Limits: crypto has one year of data; returns overlap at long leads (the origin-day rule limits but does not remove this); ECE at crypto lead 7 is 0.0486, close to the 0.05 limit.

## 2026-12-04 · T470 · Shadow runner replays `ml` of a sealed batch from a baked ledger copy
- Context: the shadow Lambda exists in Terraform (off) but nothing ran in it. At 09:05 UTC today's morning snapshots do not exist yet, and the Lambda has no GitHub access and no network by design.
- Decision: the runner replays a **sealed** batch (default: the newest in the image; `event.batch` overrides) from `snapshots/<domain>/<date>/morning_context.json.gz`, with the model time set to the `created_at` of the ledger's own `ml` record (so registry champions are chosen as they were). It is a reproducibility check of the model code and artefacts on another cloud, one batch behind the ledger, not a live second forecaster, and it never writes a forecast of record (I1, I2). `base_rate` and `persistence` are excluded: their history reads prices and load from the network. A question without a stored context gives a row with no probability and a reason (I6). The image carries the ledger as of the build; rebuild with `shadow-image.yml` to compare newer batches.
- Alternatives: fetching the ledger from GitHub inside the Lambda (needs network and a token, rejected); replaying today's batch at 09:05 (no snapshot yet); including the base forecasters (needs network).
- Limits: the image grows with the ledger (rebuilt by hand, cost only ECR storage of 3 images); one parity check per image build.

## 2026-12-04 · T480 · Install-free gates, own evidence group, per-day data cache
- Context: review B1. The gate jobs (66 slots a day) each ran `make setup` only to read two file names; `workflow-evidence` (about 70 triggers a day) shared the `arena-ledger` group, where a queued run can replace a pending `morning` run; `data_cache` keys were per run.
- Decision: `scripts/gate_due.py` (standard library and git) fetches only the ledger tree and answers exactly like `arena.ops.schedule.is_due` (a test compares both over a time grid and every ledger state; constants are tested against the library). An unreadable ledger means "due" (a wrong "due" costs an empty run, a wrong "not due" could lose a batch). `workflow-evidence` has its own group and skips runs whose trigger concluded `skipped`; ledger pushes already pull-rebase and retry (SPEC 6). `data_cache` is keyed per UTC day (the cache action saves only when the key is new, so the first run of a day saves, later runs restore).
- Alternatives: cron-only evidence (loses the per-run reconcile); keeping `make setup` in the gate (wasted minutes).
- Limit: the first real morning cycle after the merge must be checked; the old `arena schedule due --sync` command stays for manual use.

## 2026-12-04 · T481 · CI speed: pip cache only; the riskier levers stay proposals
- Context: review B1 items 4 and 5. CI on main takes 15 to 23 minutes (measured from the run list, not profiled).
- Decision: `cache: pip` with `cache-dependency-path: requirements/*.txt` on every `setup-python` that installs packages (the pattern `morning.yml` already uses); not on `forecast-audit`, whose contract is a bare Python.
- Proposals for the owner (not built): (a) `paths-ignore` for docs-only changes: `promote` advances `stable` from a green CI run of the pushed commit, so a skipped CI would stall it; needs a change to `promote` first. (b) `COVERAGE_CORE=sysmon`: on Python 3.12 it does not measure branches; measure the effect and the coverage figure before adopting. (c) pytest-xdist: new dependency and tests that share files or ports must be checked. (d) one Docker build shared by the `docker` and `kind` jobs through a build action or an artifact.

## 2026-12-04 · T482 · Ledger id index built; scoring vectorisation left as a proposal
- Decision: `Ledger.ids` is remembered per object and reused while the family's files keep the same names, sizes and modification times; an append updates it. A file changed behind its back changes the signature and forces a full read; `ledger verify` always reads everything. The duplicate-id refusal is unchanged (tested through a stale object).
- Not built: replacing the Python sums in `scoring/core.brier` and `log_score` with numpy changes the order of floating-point summation, so a published score could differ in the last digit; the scoring rules are fixed by SPEC 10 (AGENTS 3). Proposal: keep the Python sums, vectorise only the bootstrap and the bins (which are already numpy), and measure before changing anything else. The sealed-day parse cache, the single read pass for load and verify and the site-build indexes each need a byte-identical test on the e2e ledger and stay open (T482).

## Proposals 2026-12-04 · T484 and T486 (for the owner; nothing built, nothing changes the live record)
**LLM layer (T484, review B3).** Each item below changes cost accounting, timing or possible outputs, so each needs a new version label, a dry run and, where noted, the owner (I8):
1. *Explicit `cache_control`* on the stable system and tool prefix and in agent tool loops (turn 2 onward re-reads the history). Estimated about half of agent input cost; dollar value unmeasured. Automatic caching was turned off on purpose (T190: one-shot calls paid the write and never read). Needs a measured dry run with `usage` logging first.
2. *Per-question parallel forecasters*: first make `BudgetGuard.record/check` thread-safe (`llm/budget.py`), then a thread pool. The budget accounting is an integrity feature (S8), so this needs its own tests and review.
3. *Per-run memo* of GDELT and Wikipedia tool calls and of peer probabilities: only identical inputs inside one run; it changes agent traces, so it needs a version label.
4. *One explicit, budget-reserved retry* for 429/529 with jitter, counted by the guard. Hidden SDK retries stay off.
5. *Structured outputs* for the one-shot JSON contract (T190: 83 percent valid first try): new version label, backtest.
6. *Message Batches API* (50 percent price) for the latency-tolerant lab workflows (`llm-eval`, `lab-judge`, `lab-distill-labels`, `lab-sentiment-labels`), reusing the shape of `bedrock_batch_run`. Spends money in the lab workflows, so it needs the owner's budget decision.
7. *Local model threads* (`llm/local.py`: `n_threads` to the physical cores): a different thread count can change floating-point order and so greedy output; treat as a model-version change, not a free speed-up.

**Methodology (T486, review B5).**
1. *Multiplicity on the head-to-head matrix* (`site/matrices.py`): about 45 pairwise tests at 95 percent for 10 forecasters; use Holm or a max-t band from the shared bootstrap draws and say so on the page. If SPEC 10 defines the matrix, this needs the owner's tick.
2. *CORP reliability diagrams* (isotonic) next to the binned ECE, which depends on bin choice.
3. *Shrunk ensemble weights* toward equal weights with blocked time-series cross-validation; a new `ensemble` version, backtest first (I4, I8).


## 2026-12-04 · README and site refresh for a hiring-manager reader (handoff readme-site-refresh)

- **Context:** cloud (AWS), inference engineering and multi-step estimates were missing from the
  README and site; the lab table printed `[None](None)` for results without a `card` path.
- **Decision:** (1) `load_lab_results` fills a missing `card` with `docs/lab/<experiment>.md` when
  that file exists, the README prints "-" when there is none; (2) new generated README parts
  (`glance`, the engine-sim and horizon highlights) read counts and numbers from files (I5);
  (3) two role cards ("Cloud and platform", "LLM inference") whose only number is the engine
  simulation, labelled as such; (4) `engine-sim-r1.json` stays out of the lab loader because it is
  not a `LabResult`; it is shown on the stack, LLM-engineering and recruiter pages from the same
  file; (5) serving-r2 and the LiteRT-LM arm are listed under "planned" with "runs pending".
- **Alternatives:** rename the file to `lab-*.json` (rejected: schema mismatch); hand-typed counts
  (rejected: I5).

## 2026-12-04 · Claude Haiku 5.5 on Bedrock instead of Amazon Ergo (owner request)

- **Context:** the approved Ergo smoke (run 47415967426) and the Bedrock playground both answered "amazon.ergo-1.0 is not available for this account" (H76). The owner asked for a cheap Haiku-class Bedrock model instead.
- **Decision:** register `lab/prereg/haiku-bedrock-r1.md` (same model through a second route; Haiku 5.5, EU profile `eu.anthropic.claude-haiku-5-5`, called from eu-north-1, routes inside the EU, which also meets H69); allow exactly that profile and model in the keyless Bedrock role (`infra/aws/bootstrap`, the owner applies it, H77); price row marked as an assumption. `ergo-r1` stays registered and unrun; the workflow `ergo-eval.yml` keeps its name and takes the model through its `model_id` input.
- **Alternatives:** the `global.` profile (may route outside the EU, rejected for H69); a different small model (Haiku 5.5 is the one the live forecaster already uses, so the comparison is clean); editing `ergo-r1` (rejected, a registration is never rewritten).

## 2026-12-04 · Ask API: keep Claude Haiku 5.5, tighter limits (owner)

- **Context:** the owner asked that the Ask API cost be minimal and whether a cheaper model than Haiku could be used. Amazon Nova Micro, Nova Lite and Nova 2 Lite have `eu.` profiles callable from eu-north-1 (model cards read 2026-12-04) but no price could be read, the owner could not find one in the console, and Ergo (also an Amazon model) was refused for the account.
- **Decision:** keep `eu.anthropic.claude-haiku-5-5`. Limits: 20 model calls per UTC day (was 30) and a US$1 monthly meter (was US$3); 300 output tokens and the existing throttling stay. Meter prices when enabling: US$0.12 input and US$0.60 output per 1M tokens, which is the Anthropic list price (0.10 and 0.50) plus 20 percent as a safety margin for a possible geo-profile surcharge; a meter that over-counts stops earlier, never later. The real Bedrock price was not read (SOURCES), the AWS bill is the check. The Bedrock Guardrail price is still unread and may exceed the model cost at this volume; read it before enabling.
- **Alternatives:** Nova Micro (price and account access unknown, saving about cents a month); no Ask API at all (H68 yes, the owner accepts the opt-in).

## 2026-12-04 - Bedrock data retention stays at Inherit
- Context: the Bedrock console shows Data retention = Inherit (model default); invocation logging is Disabled. The default may keep data briefly for abuse detection; zero retention (`none`) is API/CLI only and blocks models that require retention.
- Decision (owner): keep Inherit; the privacy notice says AWS may retain data briefly for abuse detection (draft in `docs/project/handoff/privacy-aws-draft.md`).
- Alternatives: set `none` by CLI after a Haiku 5.5 smoke run. Revisit if the owner or a lawyer wants it.

## 2026-12-04 - Ask API stays off
- Context: enabling the cloud Ask API needs a privacy notice, consent wording, DPA confirmation and an Art. 50 review; the in-browser model already answers with no data leaving the browser.
- Decision (owner): do not enable the Ask API. `enable_ask_api = false`, `ARENA_ASK_API_URL` unset. Code and Terraform stay in place, tested and dormant.
- Alternatives: private launch with the URL unset, or full launch with the notice live. Revisit when the owner wants the better answers.

## 2026-12-04 - Site-freshness watchdog Lambda (T490)
- Context: owner asked for more AWS components with value. The daily pipeline is watched only from inside GitHub Actions.
- Decision: an hourly Lambda reads the published `latest.json` from the site bucket and reports its age as a CloudWatch metric with an alarm at 30 hours. Off by default, read-only on one object, arm64, boto3 from the runtime (no new dependency, no new service beyond Lambda, Scheduler and CloudWatch already used).
- Alternatives: SNS email alert (needs a new right in the bootstrap stack and a subscription the owner confirms); a Function-URL status endpoint (public surface, more to protect).

## 2026-12-04 - Retrain on Fargate Spot, evaluation only (T491)
- Context: the owner wants "training our own model on AWS" at minimum cost, with no live effect.
- Decision: a monthly arm64 Fargate Spot task runs `arena lab aws-retrain`; the registry entry goes to its own bucket and nothing is promoted (I8). Reproducibility is checked as equal scores and version for a fixed seed (the plan said byte-identical; a pickled model need not be, so the test compares scores). No new Python dependency (lightgbm, optuna, boto3 are already pinned).
- IAM roles of the stack are named `<prefix>-app-*` and log groups `/aws/<service>/<prefix>-*` because the bootstrap deploy role is scoped to those names; the watchdog roles were renamed to match.
- Alternatives: SageMaker (GPU quota and endpoint cost, see the handover plan); the weekly job on GitHub Actions stays the system of record.

## 2026-12-07 - Profile cards are our own SVGs, in a `<picture>` (T523)

Context: the GitHub profile had no pins and no visuals. Decision: generate a banner and project cards as plain SVG by code (numbers read from result files, I5), one light and one dark file each, referenced through `<picture>` with a `prefers-color-scheme` source because GitHub strips media queries inside SVGs shown as images. Served from the Pages site (`/profile/`). Alternatives: third-party stat widgets (extra requests, numbers we do not control), a PNG (not accessible, not generated). Removed the badge row and the standings chart from the profile README to stay under 7 KB. Pins and bio are settings only the owner can change.

## 2026-12-07 - SQL explorer uses sql.js (SQLite WASM), not DuckDB-WASM (T528)

Context: the data page can let a visitor run SQL over the public record in the browser. The handover named DuckDB-WASM; its build is over 30 MB, far above what the Pages site should ship, and the public tables are small.
Decision: vendor `sql.js` 1.17.0 (MIT, `sql-wasm.js` 64 KB + `sql-wasm.wasm` 688 KB, sha256 pinned in `tests/unit/test_sql_explorer.py` and `third_party/sqljs.md`, licence in `third_party/licenses/sqljs.txt`), self-hosted, loaded only after a click. The site build writes `data/record.sqlite` from the same DuckDB tables (`export_sqlite`, dates as ISO text). A JS guard accepts one SELECT or WITH query only (no write, PRAGMA, ATTACH, extension loading; 2,000 characters; 1,000 rows). The page CSP adds only `'wasm-unsafe-eval'`, `connect-src 'self'`; nothing is stored; a Chromium check (`tools/a11y/sql.js`, part of `make a11y`) proves no outside request.
Alternatives: DuckDB-WASM (too large); a server-side query endpoint (visitor input would leave the browser, rejected by the Part B rule); no explorer.
Dependency note: sql.js is a vendored static file, not a Python or npm runtime dependency of the build.

## 2026-12-07 - The output ceiling: a caller's own larger limit now works (T529)

Context: on 2026-12-07 seven of fifteen `agent_committee` questions were skipped (skeptic reply cut off at 1,024 tokens, no JSON object). T429 had raised the skeptic's limit to 2,048, but `GuardedLLM` took `min(max_tokens, llm_max_output_tokens)` and the morning job sets 1,024, so the raise had no effect.
Decision: `Caps.output_ceiling` (setting `llm_output_ceiling`, default 2,048); the cap per call is `min(max_tokens, max(max_output_tokens, output_ceiling))`. Agents whose own limit is the run default (1,024) are unchanged. Labs and evals build `Caps` without the ceiling and are unchanged.
Not changed: the strict rule that a failed skeptic is a recorded skip (I6); the skeptic prompt; the sampling of `agent_graph` (1 per topic) and `agent_graph_skills` - widening them to 3 per topic is a cost and design decision for the owner (about 1.2 M of the 1.5 M daily tokens are already in use).
Alternatives: set `ARENA_LLM_MAX_OUTPUT_TOKENS` to 2,048 for the whole job (raises every agent's limit and cost estimate); let the committee publish the chair's draft without a critique (changes what the forecaster is; would be a new version).

## 2026-12-07 - Website redesign stage 1: tokens and type (T532)

Context: the owner asked for a site that reads as made by a person, not generated (`docs/project/handoff/website-redesign.md`). Stage 1 changes only the visual tokens in `style.css`; markup, ids and URLs are unchanged.
Decision: warm paper `#fbfaf7`, ink `#1d1d1b`, one accent `#1f5f8b` (links, current page, buttons); ML blue, AI terracotta `#b5562c`, baseline warm grey; dark theme warm charcoal `#161614`; radius 4 px; shadows, hero gradient and glow, pill chips, uppercase table headers removed; headings in Source Serif 4 (OFL, self-hosted, `third_party/fonts.md`), body in the system sans; tabular figures everywhere except generated SVG text (their labels are laid out for proportional digits, which `layout.js` caught).
Kept on purpose: the scroll-hint gradients on wide tables (a functional cue), the uppercase kicker on the home hero (removed in stage 3), the 24-colour chart series (restyled in stage 5).
Not done yet: a colour-blind simulation of the three meaning colours (planned for stage 5 with the chart pass; contrast is checked by `make a11y` in both themes).
Alternatives: IBM Plex Sans for everything (heavier, no serif contrast); a system serif stack only (no vendored file, but inconsistent across devices).

## 2026-12-07 - Back to the blue palette (T533, supersedes the colours of T532)

Context: after stage 1 (warm paper, teal accent, plain header) the owner said the colouring was very bad and the previous blue was good.
Decision: `style.css` returns to the pre-stage-1 file (indigo accent, navy header and hero with the gradient, navy dark theme, 14 px radius, shadows). Only the type and label parts of stage 1 stay: Source Serif 4 headings and site name, tabular figures (not in SVG text), plain-text chips and table headers, no lift on card hover. Stages 2 to 6 of `docs/project/handoff/website-redesign.md` use this blue base; its warm-paper and teal colour direction no longer applies.
Alternatives: keep the paper palette (rejected by the owner); go fully back including system-sans headings (not asked; easy to do by removing the serif rule).


## 2026-12-15 - Scope: experienced-hire ML / AI engineer in India and Germany (T540 to T553)

Context: the owner asked for a plan to get full-time ML / AI engineer interviews at big tech in India and Germany, as soon as possible, with 15 or more hours a week of their own (plan in the PR description). The site and README were pitched at Werkstudent roles.
Decision: the default recruiter page now leads with work experience and an ML / AI engineer role; the Werkstudent page stays as `recruiters-student.html`. No new forecaster, model or service; nothing on the live record changes (I8). The README front is cut to one screen and an authorship page says plainly that AI coding agents wrote the code, with counts from `git log`.
Read-out: `lab/prereg/live-readout-r1.md` adds a Holm correction over the topic family on top of SPEC 10 and calls a difference "supported" only when the interval excludes zero and the Holm p is below 0.05. This is stricter than SPEC 10, not a change to it; the scoring rules are untouched.
Performance: the T482/T485 code items (ledger index, parse cache, vectorised scoring) were not built. The data path is about 2 percent of the morning job (entry of 2026-12-05) and the new timing (`ledger-timing-r1.json`: load and score 0.88 s, site build 13.46 s) agrees. Measuring was the useful part.
Load test: run in the agent's container (4 cores), not a GitHub runner; the card says so and `serve-load.yml` can repeat it. H-S2 (batching gives 3 times the throughput) was not met and is published as found.
No new dependency: the load client uses the standard library; the PDF uses the existing Playwright print script.
Alternatives: a second project (costs the hours Part D needs); more features (makes the breadth problem worse).

## 2026-12-16 - Hugging Face: a handover is written, nothing is built (Part 11, T554 to T568)

Context: the owner has a Hugging Face PRO account and asked for a plan to use it to raise the project's hiring impact for full-time AI / ML roles in India and Germany and to make it usable by live visitors, written so that another agent implements it and merged with the plan of 2026-12-15. The request said not to implement it.
Decision: one brief, `docs/project/handoff/huggingface.md`, plus backlog lines (Part 11) and owner steps H95 to H99. Proposed scope: the public record as a Hub dataset, the QLoRA adapter, its GGUF build, the own transformer and the fine-tuning set as Hub repositories, one Gradio Space on ZeroGPU with an MCP endpoint, an open-weights arm and the GPU serving arms inside the US$2 monthly credit that PRO includes. Publishing uses Hugging Face Trusted Publishers (GitHub OIDC), so no write token is stored. The Hub holds a copy; the git `ledger` branch stays the source of truth (I2).
Left to the owner in H95: the dataset licence, the publish list, and two new approval lines in `CLAUDE.md`. Until then only T554 (the status script reads three-digit owner ids) is ready. `CLAUDE.md` forbids pushes to any other repository, and a Hub repository is one, so no publishing workflow is committed before those lines exist.
Sources: the Hugging Face pages named in section 2 of the brief were read on 2026-12-16. They are not in `docs/SOURCES.md` yet; T555 re-reads them and records them before any code depends on them.
Alternatives: a Docker Space for the REST API or the Streamlit dashboard (ZeroGPU needs the Gradio SDK, and a second app is breadth without a new result); sign-in and player submissions through Hugging Face (personal data, H15 open); a stored write token (a long-lived secret where a keyless path exists); Inference Endpoints (an always-on cost); publishing the distilled student (H62 open). Each is listed in the brief as out of scope.
Made by: agent (plan), owner (request and approval of the plan)

## 2026-12-16 - Hugging Face ground rules (T555)

Context: the owner answered H95 in chat (licence CC BY 4.0, the full publish list, both approval lines). The brief `docs/project/handoff/huggingface.md` is now being built.
Decision: SPEC 17.z states the rules. Publishing installs `requirements/hub.txt` (the existing `huggingface-hub==1.33.0` pin and its dependencies, copied from `requirements/rag.txt`; no new package) with pip, not the piped install script the Hugging Face page shows. Two settings: `ARENA_HF_NAMESPACE` (validated as a plain name; empty reads as unset) and `ARENA_HF_LINKS` (flag, empty reads as off). ZeroGPU cannot be chosen in the Space README (the config reference has no such value), so the owner selects it once in the Space settings (H96). Redistribution of measured values is decided per domain in code from the SOURCES rows: power, weather and markets kept; crypto and attention left empty.
Alternatives: a stored write token (a long-lived secret where a keyless path exists); `huggingface-hub` 2.x (fastembed needs below 2, and 1.33.0 already has the OIDC exchange).
Made by: agent, within the owner's H95 decisions

## 2026-12-16 - Model repositories: licences and what each card says (T558)

- **Context.** Four Hub repositories come from lab files (`hub/manifest.json`): the QLoRA adapter,
  its GGUF build, the own transformer and the fine-tuning set.
- **Decision.** The adapter and GGUF carry `apache-2.0`, the licence of their base model
  Qwen2.5-1.5B-Instruct (read from the Hub API at the pinned revision); the own transformer and the
  fine-tuning set carry CC BY 4.0 like the record (H95). Every file is checked against a SHA-256 pin
  before it is copied; `.jsonl.gz` files are pinned on their decompressed content because that is
  what `lab/data/forecast-sft/manifest.json` records. Each card shows only the Platt map of its own
  runtime (4-bit adapter map on the adapter, GGUF map on the GGUF). The tsfm weights are re-saved as
  safetensors and read back; the weights hash must equal the one in the result file. A deny list
  (`distill`, `dpo`, `lora_0_5b`) refuses any entry or source naming those artefacts.
- **Alternatives.** MIT for everything (the code licence; but the weights derive from an Apache base
  and the data rows from CC BY sources); publishing the `.pt` file (pickle format; safetensors is
  the Hub's safe default).

## 2026-12-16 - The Space has its own pins and carries a copy of the package (T561)

- **Context.** `gradio[mcp]==6.33.1` (the current release) requires `pydantic<=2.12.5` and
  `mcp<2`; the project pins `pydantic==2.13.5` (`pyproject.toml` asks for `>=2.13`) and
  `mcp==2.3.0`. The recorded QLoRA run used `transformers==4.57.6`, which requires
  `huggingface-hub<1.0`; Gradio 6 requires `huggingface-hub>=1.16`.
- **Decision.** Two new pin files, compiled with uv: `requirements/space.txt` (Gradio with its MCP
  extra and the arena runtime, CPU only; installed by the new CI job `space`) and
  `apps/hf_space/requirements.txt` (the same plus `spaces==0.53.0`, `torch==2.15.0` (the
  project's version, CUDA wheel), `transformers==5.22.2` (the project's `requirements/ts.txt`
  pin), `peft==0.22.0`, `bitsandbytes==0.50.2`, `accelerate==1.15.0` (the Colab run's)). The Space
  gets a copy of `src/arena` at one commit from the deploy step (T562) instead of a pip install,
  because pip would enforce the package's own `pydantic>=2.13`. The package code runs under
  pydantic 2.12.5: the CI job runs the Space core and dataset tests with those pins. The newer
  transformers may move the margins slightly against the recorded run; that is exactly what the
  pre-registered parity check of T563 measures, and the Space shows "not yet checked" until then.
- **Also.** UI events are `api_visibility="private"`; only the five read-only tools are API and
  MCP endpoints (`gr.api`). The GPU replay is not a tool. Gradio analytics are off; the app logs
  no input. Each arm's Platt map is read back from the recorded validation scores, never fitted.
- **Alternatives.** Lowering the project's pydantic pin (touches every job for one app); the
  Gradio app without MCP (drops the requirement); transformers 4.57.6 with an older Gradio (older
  Gradio has no `mcp_server`, or the same hub conflict).

## 2026-12-16 - Open-weights arm: rule-picked models, same questions as the Claude comparator (T564)

- **Context.** T564 asks for open models picked by a written rule, a separate Hugging Face limit,
  and a dry run before any paid call.
- **Decision.** The rule of `lab/prereg/hf-open-r1.md` was applied once to the public router list
  and the Hub model API; it picked DeepSeek-V4.1-Flash (relace), Qwen3-235B-A22B-Instruct-2507
  (deepinfra) and GLM-4.7-Flash (cloudflare), pinned in `arena.hub.open_eval.MODELS` with their Hub
  commit and price; a test re-applies the rule to the saved snapshot. The questions are read from
  the two Haiku result files (pinned by SHA-256) because today's sampler no longer reproduces the
  weather sample of 2026-11-29. Spend: one `SpendController` with a US$0.80 cap and price rows for
  the pinned `model:provider` routes only; `hf-*.json` results have their own monthly limit (the
  US$2 PRO credit, `check_hf_budget`) and never enter the US$6.50 lab sum (`lab-*.json`). New
  setting `ARENA_HF_INFERENCE_TOKEN`; `OpenAICompatibleLLM` gained `extra_body` for documented
  provider fields (only DeepSeek's `reasoning_effort: none` is used).
- **Alternatives.** The router's `:cheapest` policy (provider could change mid-run); one model only
  (less to learn for the same cap); a fresh sample (no paired comparison with the existing Haiku
  answers, which would have to be bought again).
## 2026-12-15 - README, website and code polish (T569 to T591)

Context: the owner asked for the website, README and code to read well for full-time ML / AI, data science and software roles at large firms in India and Germany; plan `docs/project/handoff/readme-site-code-polish.md`.
Decision: no feature, model or service is added. Refactors are proved byte-identical with `scripts/golden_hash.py` (SHA-256 of the ledger and the site of the offline run with a constant site URL). The blue look stays (T533).
Alternatives: a new portfolio project (costs the owner's hours); a CSS framework (new dependency, rejected).
Golden hash detail (T571): run manifests record `code_sha` and the day chain hashes the manifests, so `scripts/golden_hash.py` pins `code_sha` to "golden" for its own run; otherwise every commit would change the ledger hash. The offline site build (`scripts/build_e2e_site.py`) now passes the committed lab results, so `make a11y` checks the long lab page as it is published.

## 2026-12-15 - T575 dependency rule: placements that differ from the plan

- Context: the plan put `qchart.chart_data` in `analytics`. `arena.vision` (a live forecaster
  input, layer 3) uses it, and `analytics` is layer 4.
- Decision: the chart data moved to `arena/domains/chart_data.py` (layer 2). `naming` imports the
  forecaster catalog, so it sits in layer 3. `cloud`, `nlp` and `decision` import nothing from
  `arena` and sit in layer 0. `lab.results` (a pure pydantic schema that backtests write) and
  `a2a.oracle` (an entry point) are named overrides in `arena/layers.py`.
- Proof: ledger golden hash unchanged (`405f357a…`). The site hash changed only in two files,
  `stack.html` and `chat/pack.json`, where the docs name the new file paths of `ft_runtime.py`
  and `power_profile.py`; nothing else differs (`scripts/golden_hash.py --out` and `diff -r`).
- Alternatives: keeping `chart_data` in the site with an exception for `vision` (rejected: the
  point of the rule is that no live code imports the site).

## 2026-12-16 - T577 menu, "All pages" and search basics

- Five menu items (Today, Results, How it works, Try it, About me); a page inside a group
  marks its menu item with `aria-current="true"`. The "More" disclosure is gone; every page is
  one click away through "All pages" (`pages.html`, linked from the menu on phones and from the
  footer). The table `SITE_PAGES` in `site/content.py` is the single source for the group, the
  name and the description of each page.
- Structured data (schema.org) is a JSON data block, which no browser executes, so the
  content-security policy stays `script-src 'self'`; the test of inline scripts now accepts
  `application/ld+json` next to `application/json`. Only the name already published on the
  site, the role and the repository go into it; never the e-mail address.
- Tests changed on purpose: four tests that found a page "in the navigation" now find it on
  "All pages"; the recruiter test checks "About me" only inside the main content, since it is
  now a menu item.

## 2026-12-16 - T578 engineering notes

- The six notes are Markdown files in `src/arena/site/notes/` with `{placeholders}`; the code in
  `arena/site/pages/notes.py` fills them from the ledger and committed result files when the
  site is built, and leaves a note out when a fact is missing (never half-filled). A test
  fails on any number typed into a note, except the method constants it names (lock time,
  SHA-256, the coin-flip Brier, the detectable gaps, power and level).
- The Markdown converter of `scripts/tech_report.py` moved to `arena.site.markdown` (same
  output; `tech_report.py --check` unchanged) and is shared by the report and the notes.
- Each note has one diagram, a vertical flow of boxes drawn as SVG by code (readable at phone
  width without a chart library). The note on serving is titled "in milliseconds" rather than
  a fixed number, because a title cannot carry a placeholder test.

## 2026-12-16 - T579 and T580 About me and role pages

- The About-me page leads with the CV sentence, contact and code buttons, three numbers computed
  at build time (forecasts locked before the answer, the JSON validity change, the API's p95
  latency) and a five-step system diagram; the seven role cards and the published-work table
  moved to the four role pages (the table to the ML engineer page).
- `recruiters-ml.html` keeps its address as a "moved" page with `noindex`, pointing at the ML
  engineer role page; tests that read the old ML variant now read the role pages.
- Role-table rows are kept only when their number, page and code path exist at build time. The
  row wording paraphrases postings read on 2026-12-15 (`docs/SOURCES.md`).
- Correction made while writing: the notes and role pages first said the read-out was written
  before the data; the pre-registration says it was registered at 21 official days with public
  running scores. Both now say that.

## 2026-12-16 - T581 and T582 lab index, page budgets and folds

- The lab page is an index by area: each row shows the first paired comparison with an
  interval in words ("better", "worse", "no clear difference", or "descriptive" when the
  experiment has none). The full card moved to `lab/<id>.html`; the index row keeps the old
  `id="exp-<id>"`, so old links land on the row that links to the page. Results outside
  `LAB_GROUPS` go under "Other", so no result file disappears from the site.
- Page budgets live in `tools/a11y/budgets.json` and are checked by `tools/a11y/budget.js`
  inside `make a11y` (heights of top-level pages at 1280 and 390 px; bytes loaded before a
  click on top-level pages and one sample page per folder, because the real site has more
  than a thousand question pages built from the same templates). The budgets were measured
  on a build of the real ledger as well as on the offline e2e build that CI checks.
- Long tables (more than 15 body rows) on eight reference pages start inside a closed
  `<details>` whose summary names the table and its row count; older eval runs, backtest
  model-card bodies and the detail of each weekly run fold the same way. Nothing is removed,
  and `<details>` opens without JavaScript.
- `play.html` carries the newest 300 answered questions instead of all of them (1.3 MB);
  every question stays in `data/game.json` and on the questions page, and the page says so.
  Alternative rejected: fetching the whole deck on load, which still costs the bytes.
- The Ask page loads its 0.9 MB fact pack on first use (focus on the box, an example or a
  question), not with the page. The greeting is written just before the first answer.
- Home: the tag cloud, the topic icon cards and the trust pillars were removed or folded into
  one line each (the topics are on `topics/index.html`, the method on the guide); the agent
  and play cards became one line each; yesterday's answers fold behind one summary. The
  question cards show one line of probabilities from three headline forecasters (base rate,
  ML model, AI agent) instead of a bar per forecaster; every forecaster stays on the question
  page. The "biggest disagreement" spotlight is one closed summary line. The wide race chart
  is shorter (viewBox height 300 to 230). Measured on the real ledger before the morning
  forecasts: 2,853 px; the cards add about 40 px and the spotlight about 75 px once they arrive.
- Role pages link a deep-dive note only when that note was built (a note needs its result
  files; the Docker image has no `docs/`, which broke the e2e link check in the `docker` job).

## 2026-12-16 - T583 chart style, colour-vision check, print, opening sentences

- One chart style: every chart already takes its series colours from the same CSS variables
  (`--s1` to `--s24`, `--sref`); the reference lines (coin flip at 0.25, perfect calibration,
  thresholds) now share one rule: muted, 1.5 px, dash 4 3, on every chart. The README and
  GitHub-profile SVGs keep inline colours because they are shown outside the site.
- Colour-vision check (`scripts/colour_check.py`, tested in `tests/unit/test_colour_check.py`):
  Machado et al. (2009) full-severity simulation, CIE76 Delta E between every pair of the four
  headline series. It found that in dark mode the ML model (`#3987e5`) and the AI agent
  (`#9085e9`) were almost the same colour for protanopia (Delta E 2.5). The dark agent colour
  is now `#d0a8ff` (still violet, 8.9:1 against the dark card surface). Closest pairs after
  the change, light / dark: normal 35.8 / 34.4, protanopia 17.4 / 19.9, deuteranopia
  12.1 / 24.4, tritanopia 17.7 / 15.7. The check fails below 10. Lines also differ by width,
  dash and end label, so colour is never the only cue.
- Print stylesheet: menus, buttons, contents lists and the footer are hidden; folded content
  prints open; outside links print their address. The EVALUATION and BACKTEST banners now stay
  on paper (the older print rules hid them, which would drop the label that I4 asks for).
- "Too early to tell" on the leaderboard now comes with a sentence: the thresholds, the days
  so far and the day of the 30th official batch, taken from the ledger (or the latest batch
  plus the missing days, at the earliest). The label itself is unchanged (SPEC 10).
- Opening sentences: every top-level page already opened with one except the imprint, which
  now has one.
- Screenshots (first screen, 1280 and 390 px, light and dark) are in
  `docs/site-screenshots/polish/`, with `before-*` shots of the live site for the pages that
  existed before this PR.

## 2026-12-16 - T584 lab commands split by area

- `cli/lab_cmds.py` (1,706 lines, 44 command functions) is now the package
  `arena/cli/labcmds/` with one module per lab area (`agents`, `classical`, `evaluation`,
  `models`, `serving`; the areas of `LAB_GROUPS`). The plan named it `cli/lab/`, but
  `arena.cli.lab` is already the click group every command module imports; a subpackage of
  the same name would replace that attribute when imported. The other `lab_*` command modules
  (paid runs, studies, fine-tuning, prompts) were already split by purpose and stay.
- Proof that nothing moved: `tests/unit/test_cli_tree.py` pins the whole `arena` command tree
  (129 commands and groups, every parameter with its type, default and help) in
  `tests/fixtures/cli_tree_snapshot.json`; the snapshot was recorded before the split and is
  equal after it.

## 2026-12-16 - T585 long functions and size limits

- Steps extracted, behaviour unchanged: `ops/jobs.morning` (120 lines) into a deadline
  check, `_prepare_forecasters`, `_forecast_batch` and `_write_traces_and_snapshots`;
  `ops/weekly.weekly` (189) into `_decide` per domain, `_fit_candidates`,
  `_record_candidates`, `_refit_and_promote`, `_power_diagnostics` and `_write_summary`;
  `ops/health.run_checks` (157) into one `_check_*` function per check, in the same order;
  `evals.run.run` into `_variant` and `_row`; `api/app.create_app` (140) into two routers
  (`_record_router`, `_predict_router`). Proof: `scripts/golden_hash.py` prints the same
  ledger and site hashes before and after, and the OpenAPI document of the API is
  byte-equal. The clock is read in the same order as before (tests use ticking clocks).
- Ruff now enforces C901 (complexity 12), PLR0913 (8 arguments) and PLR0915 (60
  statements). The 56 existing offenders (mostly parameter-heavy CLI and lab functions)
  carry an inline `# noqa` on the `def` line and are named in
  `[tool.arena].complexity_exceptions` in `pyproject.toml`;
  `tests/unit/test_complexity_list.py` keeps the two equal and caps the list at 56, and
  RUF100 flags a noqa that is no longer needed. Rejected: per-file ignores (they would
  hide every function in a file) and a higher limit (it would hide the worst ones).
- `evals.run.run` keeps its 12 keyword options (it is the eval harness's entry point,
  called from `arena llm eval`, the paid lab runs and the improve loop); it is on the list.

## 2026-12-16 - T586 strict core types, typed page data, quality report

- The core packages (`models`, `clock`, `config`, `ledger`, `scoring`, `sources`,
  `domains`, `analytics`) are checked with every `--strict` flag through one
  `[[tool.mypy.overrides]]` block; only one finding needed a fix (`scoring/stats._clip`
  returned numpy's `Any`). mypy has no per-module `strict = true`, so the flags are listed.
- The home, leaderboard and About pages build `TypedDict` values (`site/pages/data.py`);
  `Pages` now holds `Mapping[str, Any]` so a typed dict and a plain one both fit. The
  site hash is unchanged by this step.
- `scripts/quality_report.py` measures the code statically (no test run) and writes
  `docs/data/quality.json`; the README block "Engineering in numbers" and a new row on the
  software engineer page read it. Its `--check` is exact for the lists and allows 5% drift
  on counts: an exact check would fail on every commit that adds a line. A count that
  moved more than 5%, or would overstate by more, fails `tests/unit/test_quality_report.py`.
  "Test functions" (1,544) is reported next to the passing-test badge (1800+) because
  parametrised tests make the two differ; neither is presented as the other.

## 2026-12-16 - T587 wider lint

- Ruff now also runs SIM, C4, PIE, RET, PTH, PERF, T20, BLE, S (bandit) and PT on every
  linted folder. About 30 findings were fixed (safe fixes plus a reviewed set of unsafe
  ones: comprehensions, returns, collapsible ifs); the golden hashes did not change.
- Not adopted, each with its reason in `pyproject.toml`: PT018 (pytest already shows both
  sides of a composite assert), S311 (`random` is only used for seeded sampling), PT011
  (tests pin the exception type, not the message), PERF401 (style, not correctness).
- Per-folder: tests may assert and run commands (S101, S603, S607, and fake passwords in
  fixtures); scripts, examples and the Airflow DAG print (T201).
- The rest are inline `# noqa: <code>` on the line (159 codes on 154 lines): `assert`s
  that narrow types in library code (39), `except Exception` that records a skip or a warning instead of
  crashing a job (I6; 31), fixed-URL fetches (17), `Markup` over text the site escaped
  itself (15), SQL built from constant table names (11), and a few smaller ones. Each is
  visible where it applies; there is no blanket ignore.

## 2026-12-16 - T588 invariants as properties

- `tests/unit/test_properties.py` now tests the seven invariants on generated data
  (Hypothesis, already a test dependency): a repeated append is refused and leaves the
  file byte-equal; a swap of two records in a sealed file fails verification (an edit of
  any byte already did); the paired Brier difference is antisymmetric, interval included;
  the day-block interval is ordered and contains its estimate; Holm adjusted p-values keep
  the raw order, never fall below the raw value and never pass 1; the as-of gateway never
  returns a row published after the as-of time, and adding later data changes nothing seen
  at that time; the toy domain's questions are the same whatever order its data arrived in.
- Example counts are kept small (25 to 60) so the file runs in seconds inside `make check`.

## 2026-12-16 - T590 shared setup action and SHA pins

- `.github/actions/setup-arena` (composite) replaces 32 copies of the Python setup block.
  Its `cache` input is `pip` by default and `""` for the jobs that must run on a bare
  Python (the forecast-audit newcomer contract and four others).
- The six workflows that check out `stable` (morning, evening, resolve, weekly, players,
  workflow-evidence) keep their own setup step, pinned. A local action is read from the
  checked-out tree; right after a merge, `main` would name an action that `stable` does
  not have until `promote.yml` moves it, and the scheduled run would fail. A test keeps
  local actions out of those six and checks that every other job checks out before it
  uses the local action.
- Every third-party action is pinned to a full commit SHA with its tag in a comment (104
  uses after the shared action; the SHAs and how they were read are in `docs/SOURCES.md`). A test fails on a tag
  or branch reference. Dependabot or Renovate could bump the pins; proposed, not added.

## 2026-12-16 - T589 unit tests stay flat; a generated map instead

- The plan moved `tests/unit/` into folders by package, with a fallback: leave them flat
  and write the map. The fallback is taken, for an integrity reason found before the
  move: test paths are cited in a pre-registration (`lab/prereg/live-readout-r1.md`
  names `tests/unit/test_readout.py`) and in a committed result file
  (`evals/results/lab-tool-evals.json`). A pre-registered document and a result record
  are never edited after the fact, and a move would leave them pointing at files that no
  longer exist. About 150 other references (site pages, decision records, ADRs) would
  also change.
- `tests/README.md` explains the three test folders and lists every unit test file under
  the `arena` package it imports most (`scripts/test_map.py`; shared modules such as
  `clock` and `config` decide only when nothing else is imported). A test fails when a
  test file is missing from the map. The collected test count is unchanged.

## 2026-12-16 - About page fits its budget on the CI runner too

- CI measured `recruiters.html` at 2,924 px against the 2,800 px budget while the same build
  was 2,742 px locally: body text uses the system sans font, which differs between
  machines (about 7% here). The budget stays as the plan set it; the page was tightened
  instead: "How this was built" sits under "What it found" (the short column of the pair),
  and the CV note moved into the work-experience heading. Locally 2,578 px now.

## 2026-12-16 - The polish part is renumbered T569 to T591 (H100 to H103)
Context: the Hugging Face part (PR 116) and the polish part (PR 115) were planned on the same day and both took the next free ids, T554 onward and H95 onward. PR 116 merged into `main` first.
Decision: the polish part moves to Part 12, T569 to T591 and owner items H100 to H103 (old id + 15 for tasks, + 5 for owner items), in every tracker file, code comment and document of the branch. Commit messages keep the old numbers, since history is not rewritten; the mapping is in the Part 12 header of `TASKS.md`.
Alternatives: renumbering the merged Hugging Face part (rejected: it is on `main`, and its owner items are already answered); keeping duplicate ids (rejected: `scripts/status.py` would mix the two parts).
Made by: agent

## 2026-12-16 - The Hugging Face code under the polish rules after the merge
Context: merging `main` (the Hugging Face part) into the polish branch brought code written before the layer rule, the wider lint and the SHA pins existed.
Decision: `arena.hub` sits in layer 6 with the entry points (it reuses the site's tables and the MCP server's SQL check) and now imports the moved modules from their new homes (`ledger.meta`, `naming`, `forecasters.own.ft_runtime`); its deliberate patterns (DuckDB SQL built from fixed table names, `git` subprocesses, a catch-all around model calls that records the error) get inline `noqa`; `hf-publish.yml` keeps its own pinned setup step like the other workflows that can check out `stable`; the `space` CI job and `hf-open-eval.yml` use the shared setup action. `scripts/status.py:main` left the complexity list because the Hugging Face part split it.
Alternatives: leaving `hub` outside the layer table (rejected: the architecture test requires every package to have a layer).
Made by: agent

## 2026-12-16 - Trusted Publishers: a Custom OIDC row next to the GitHub Actions row

Context: the first real publish was refused (`invalid_grant`) although the GitHub Actions publisher row named this repository, `main` and `hf-publish.yml`. This repository's GitHub OIDC tokens carry the owner and repository ids inside `sub` (`repo:JASHD12@77898132/forecast-arena@1455059307:ref:refs/heads/main`); the Hub's preset did not match them, in either letter case of the owner.
Decision: the owner adds, in each Hub repository, a Custom OIDC row with issuer `https://token.actions.githubusercontent.com` and claim `sub` equal to that string. It pins the repository by its numeric ids and the branch to `main`, so it is no wider than the preset row. The GitHub Actions row stays in place.
Alternatives: switching the repository's OIDC subject back to GitHub's default (a repository setting, the owner's, and the AWS roles may depend on the current form); a stored write token (rejected in SPEC 17.z).

## 2026-12-16 - The Space runs torch 2.13.0, not the project's 2.15.0

Context: the first deployed Space stopped in `CONFIG_ERROR`: ZeroGPU accepts only torch 2.8.0 to 2.13.0 (SOURCES). The T561 entry had pinned the project's 2.15.0.
Decision: `apps/hf_space/requirements.txt` is recompiled with uv for Python 3.12 on x86_64 Linux with `torch==2.13.0`; torch's CUDA packages and triton follow it down, every other pin is unchanged (`gradio-client` stays out, the Space installs Gradio itself). A test keeps the torch pin inside the ZeroGPU list. Another torch version is one more difference from the recorded Colab run, which the pre-registered parity check of T563 measures; the Space keeps showing "not yet checked" until then.
Alternatives: CPU hardware (no GPU replay); paid GPU hardware (spending, not approved).
Addendum (same day): the next build failed on a second clash: the ZeroGPU build installs its own `spaces==0.52.1` with our file, and our lock pinned 0.53.0. The lock now carries no `spaces` pin, as it carries no Gradio pin; `uv pip compile` of the build's exact install line resolves with every one of our pins unchanged.
Addendum 2 (same day): the build then passed and the app stopped at start-up: PEFT loaded the adapter straight onto "cuda", which ZeroGPU only provides inside a `@spaces.GPU` call. The adapter is now read on the CPU (`torch_device="cpu"`); the loaded model and the numbers it gives are the same.
Addendum 3 (same day): the Space then ran, and a signed-in GPU call failed because the input embedding (tied to the output layer) was still on the CPU inside the call. At start-up the Space now moves every module the load left off "cuda" (`move_stragglers`, ties restored) and logs their names, so the next log shows what was moved. If 4-bit still fails inside a GPU call after this, the Space follows brief trap 5 (fp16 and a third Platt map fitted on validation rows only, on the Space's runtime); it does not reuse the 4-bit map.
Addendum 4 (same day): at start-up ZeroGPU reports every tensor on "cuda" (nothing to move), and inside the call the tied embedding was still on the CPU. The move now also happens inside the GPU call, where a real GPU exists: it changes no weight and no number, so the 4-bit model and its recorded Platt map stay. If this fails too, trap 5 (fp16, a third map on validation rows) is next.
Addendum 5 (same day, brief trap 5): inside the GPU call the move worked (every layer reached "cuda" and the forward passed the embedding), and the 4-bit forward then failed in bitsandbytes' dequantization (`RuntimeError: invalid argument to getCurrentStream` in `_dequantize_blockwise_impl`): ZeroGPU does not carry bitsandbytes' quantization state into its GPU process. That was the third failure on the 4-bit path, so the Space follows trap 5 as written. It loads the base model in fp16 (`runtime: fp16` in `space_config.json`), and its Platt maps come from one calibration run on that runtime: both arms on the 552 validation rows, fitted with the lab's own `fit_platt` (moved, unchanged, into the torch-free `arena.lab.finetune.platt`, which `train.py` re-exports), the full record (every margin, library versions, GPU name, the validation file's digest, checked against the manifest pin) written as `evals/results/hf-space-calib-r1.json` and the two maps into `hub/manifest.json` (`space_calibration`). Until then the replay refuses before any test row reaches the model, and the recorded 4-bit maps are never applied to fp16 margins (`runtime_maps`, tests). The owner starts the run once, signed in (H105), because a signed-out call has no GPU allowance. The 4-bit path stays selectable (`runtime: nf4`) for the record's own runtime. Consequence for T563: the fp16 margins will not match the recorded 4-bit margins row by row; the pre-registration must say so before measuring. Alternatives: a fourth attempt at 4-bit (moving bitsandbytes' quantization state by hand inside the call: undocumented internals, and the brief's rule after a failed 4-bit load is fp16); fitting the map on test rows (forbidden); reusing the 4-bit map (forbidden: a map belongs to its runtime).
Addendum 6 (same day, root cause): the owner ran the fp16 calibration (H105, 23:09 to 23:11 UTC, code commit `2d4e546`, 552 rows, RTX PRO 6000 Blackwell MIG 2g.48gb). Every one of the 1,104 margins was exactly 0.0, so both "maps" came out as `a = 0`, which would turn every question into p = 0.502: a disguised 0.5 (I6). The record is not committed and no map was taken from it. The cause is in our code, confirmed in the source of `spaces` 0.52.1: the GPU functions received the model as an argument (`_gpu_margins(self, ...)`). ZeroGPU sends a call's arguments to its forked worker through a multiprocessing queue (pickled), while it puts the real weights on the GPU only for the tensor objects the worker inherits: at start-up `.to("cuda")` turns each tensor into a fake backed by an empty memory map and remembers the original (`cuda_aliases`); in the worker `_move()` swaps the real data, on the GPU, into those fakes (and moves bitsandbytes' quantization state with its own `move()`). A pickled model is a copy of the fakes: CPU tensors full of zeros, outside that table. That one bug explains all four failures of the day: the embedding "on the CPU" (addenda 3 and 4), the in-call move that had to move every layer, bitsandbytes' lost quantization state (addendum 5) and the zero margins. Decision: the model lives in module state (`_PAIR`) and the GPU functions take strings only, as ZeroGPU's documented pattern does (a test checks the signatures); all-zero logits raise an error instead of giving a margin; `calibration_record` refuses an arm whose margins never vary. Since 4-bit itself was never shown to fail, the Space goes back to the recorded run's runtime (`nf4`), where the recorded Platt maps apply and the T563 parity check is meaningful. The fp16 path and its calibration run stay as the fallback (trap 5) if nf4 still fails with the model read from module state. Alternatives: keep fp16 and repeat H105 (more owner work, and no parity with the record); `move_stragglers` as the fix (it moved zeros).

## 2026-12-16 - The site in a light, blue look (T592)

Context: the owner asked for new colours and a more professional look, with their DataPilot site as the reference, keeping the top navigation, a light home hero in a few different soft tints, and DataPilot's fonts (questions answered in chat on 2026-12-16; plan `docs/project/handoff/website-datapilot-look.md`). The 2026-12-07 warm-paper and teal try was rejected, so the palette stays blue.
Decision: one cobalt accent (`#2f55d4`, 6.2:1 on white; dark theme `#93abff`) on a pale blue-grey page with navy ink (`#111e3a`); four tints (blue, violet, mint, amber) with their own ink colours for heroes and tags; the hero keeps its markup and re-points the `--ink-fg` and `--ink-muted` names to the page ink inside `.hero`, so no hero rule needs its own colour; the decorative glow over the home hero is gone because it covered the headline on a phone. Fonts: Plus Jakarta Sans for headings and DM Sans for text, Latin variable files from the npm registry (64 KB together, 51 KB before), SIL OFL, sha256 in `third_party/fonts.md`. Contrast checked by formula for text on every hero tint and every tag pair in both themes (lowest 5.0:1) and by axe in `make a11y`. Series colours `--s1` to `--s24` unchanged, so `scripts/colour_check.py` results stand. The social card `og.png` is now rendered by `tools/og/render.js` from `tools/og/card.html`.
Alternatives: DataPilot's left sidebar (rejected by the owner: larger markup change, phone menu and layout tests); a dark hero in the new navy (the owner chose light); body text on the system font only (the owner chose DM Sans).

## 2026-12-16 - No purple, and two phrases off the About-me page (T593)

Context: after T592 the owner asked, in chat, to remove "M.Sc. Data Science student" and "Open to relocating anywhere in Germany" from the About-me page, and said purple does not look good. Asked where: everywhere on the site (edit the sources), and purple everywhere including charts.
Decision: the summary in `site_content/profile_cv.md` now starts "Software engineer (three years)", the location line keeps only the city, `city` is gone from `recruiter_facts.json`, and the banner role is "Software engineer". The generated files follow, including the CV drafts in `docs/owner/` (generated from `profile_cv.md`; only their summary line changed; Education is unchanged). Colours: violet tint replaced by sky (`#eaf4fb`/`#0b5c86`; dark `#10283a`/`#9fd3f2`) in the hero gradient, AI tags on slate (`#eef1f6`/`#334155`; dark `#1c2538`/`#c7d0e0`), AI bars teal (`#0f766e`; dark `#5fd4c4`), the Methods pipeline highlight in the accent blue, the attention topic rose (`#be123c`; dark `#fda4af`). Series `--s4` (AI agent) navy `#1f2f5c` / dark `#e6ecf7` and `--s16` (agent with skills) olive `#5b4a14` / dark `#e8d48f`, picked by searching non-purple colours (hue outside 225 to 335) for the largest worst-case CIE76 difference under the three simulated deficiencies against every series sharing a chart (s1, s2, s3, s5, s6, s8, s9, base rate) with at least 3:1 against the page: s4 34.8 light, 26.5 dark; s16 19.5 light, 22.8 dark. `scripts/colour_check.py` worst headline pair rose from 12.1 to 15.7. Indigo `--s21` (retired, blue family) and the pink slots are not purple and stay. Text contrast of every new pair at least 4.6:1. Check: `grep -nE "violet|#7455d9|#6250d6|#7c3aed|#6a1b9a|#5a3fc0|#b9a6ff|#d0a8ff|#c4b5fd|#b388d6|#cdbfff" src/arena/site` is empty.
Alternatives: hide the phrases on the About-me page only (owner chose the sources); keep the purple chart line (owner chose charts too); the bright yellow the search ranked first for the dark agent line (too loud; pale ice scores 26.5).

## 2026-12-16 - Hugging Face on the site and in the README, before the GPU tab works (T567)
Context: the owner asked, in chat, to update the README and the website for the project's new work. T567 depends on T562, whose last check (the GPU replay) does not pass yet; the dataset, the models and the Space's record, SQL and MCP tools are live.
Decision: build T567 now. The stack page gets a Hugging Face section in every build, saying plainly that the GPU tab is still being brought up and its parity check has not run. The links (stack, data and privacy pages) appear only when `ARENA_HF_LINKS=1` and a namespace is set, both passed to the four site workflows, the flag defaulting to `0`; the owner switches them on after the GPU tab works and after reading the draft privacy section (H104). The README gets one "try it live" line to the dataset and the Space, whose claims (read-only SQL, five MCP tools) were checked on the live Space. Link names come from `hub/manifest.json` (`arena.hub.links`), so the site and the published list cannot drift.
Alternatives: wait for T562 (the owner asked now); embed the Space (would load huggingface.co from our pages, against the no-third-party rule); show the links unconditionally (the owner's privacy notice does not name Hugging Face yet).


## 2026-12-17 - The Space's check hf-space-r1 is started from the browser, not by a token script (T563)
Context: T563 asks for a script that runs signed out from a runner and, if the GPU call is refused for allowance, once by the owner signed in. Signed out, ZeroGPU refuses the GPU call (T562). Whether a script that sends a user token through `gradio_client` gets that user's allowance is not documented: the ZeroGPU page names the tiers but not how a caller is identified, and Gradio's own source says ZeroGPU ranks callers by the `X-IP-Token` header that the Hub adds only to browser requests (SOURCES 2026-12-17). No approved workflow may send a Hugging Face token to the Space.
Decision: the GPU half runs inside the Space: a panel in the GPU tab ("Pre-registered check hf-space-r1 (owner)"), shown on the recorded runtime until the result is published, runs the 24 frozen rows through the GPU tab's own path, one GPU call each, times each call in the Space process and offers the raw file. The owner starts it once, signed in, as the first GPU use after the deployment, and sends the file. The SQL half is timed from outside, signed out, by `scripts/space_bench.py sql`; `scripts/space_bench.py finalize` computes the result offline with `arena.lab.ft_parity.compare` and the recorded scores checked against their manifest pin (`arena.hub.bench`). The pre-registration (`lab/prereg/hf-space-r1.md`) was committed and pushed before this code. Timing is server-side (it includes the wait for a GPU and ZeroGPU's hand-off), which is what a visitor waits for minus the network.
Alternatives: an undocumented API endpoint plus the owner running a script with a token (asks the owner to install a client and handle a token, and may still run as anonymous); client-side timing in the browser (not recordable without more code in the page).

## 2026-12-17 - Owner approval: Part 14, "Focus" (T594 to T605)

Context: a planning session on 2026-12-17 read the repository, changed nothing, and wrote a handover (`docs/project/handoff/focus-2026-12-17.md`). The owner approved it the same day. Its aim: publish the pre-registered read-outs as found (the 30th and the 60th resolved official day), then make the project smaller and deeper: fewer live forecasters, one front page with three actions, one statistical addition (a confidence sequence valid under daily looks), one scoring implementation, one page that turns a forecast into a decision, and one report from results that already exist.
Decision: the plan is recorded as Part 14 in `docs/project/TASKS.md` (T594 to T605) with owner items H107 to H110. Ids that differ from the handover: the handover proposed H106 to H109, but H106 was taken by T563 the same morning, so they are H107 to H110. T545 is split into T545a (r1, still `WAIT(until=2026-12-24)`) and T545b (r2), so that the tasks that wait for "r1 published" can depend on T545a alone. T568 now also depends on T600, because the plan moves its owner-only outputs (`docs/interview/`, `docs/owner/`) out of the public tree. Until T545a is published, `src/arena/ops/jobs.py` and the forecaster set are not touched.
Not to build (from the plan): new forecasters, lab experiments, cloud services or role pages; a PyPI package named `forecast-arena` (the name belongs to another project, re-read 2026-12-17, SOURCES); accounts for outside forecasters; a consumer price-forecast product. Later, only if the read-outs draw interest: `forecast-audit` as its own package, outside entries through an issue form, a live multi-model arm, a zero-shot time-series reference line.
Alternatives: keep adding breadth (the earlier handover briefs in `docs/project/handoff/` already advised depth); wait with all of Part 14 until the second read-out (the first read-out and the Hub polish need nothing from it).
Made by: owner (approval, 2026-12-17), agent (recording, id changes)

## 2026-12-17 - T482 and T485 closed; their remaining items are not built

Context: the Part 14 plan (approved 2026-12-17) says to finish T482 and T485 before new work. Both were profiled on 2026-12-05 and partly built; what was left open was kept open on purpose. The measurements since then say the same: the whole morning job took 2,208 s (run 47463276315), of which verify 5 s, site build 32 s and the health check 6 s; `evals/results/ledger-timing-r1.json` (2026-12-15, 32 batch days, 64 MB) measured load and score 0.88 s, verify 1.24 s and site build 13.46 s. Forecasting (model and LLM calls) is the rest.
Decision: close both as done with what was built (T482: the id index on append and the one-listing `verify`, outputs byte-identical; T485: HTTP-date `Retry-After` and optional jitter, default off). The rest is not built: T482's parse cache, single read pass, site-build indexes, mirrored pairs and indexed `History.instances`, and T485's keep-alive client, partial clone, incremental site build and hashed assets, because none can move the job by a measurable amount; T485's batched calibration, because the map is already applied to a vector; T482's vectorised Brier and bins, because a different summation order could change a published score in its last digit (SPEC 10). The 2026-12-04 and 2026-12-05 proposals stay in this file; a slow timing in Actions reopens them as new tasks.
Alternatives: build the items anyway (work and risk to the byte-identical outputs with no gain the job could show); leave both open (they would block Part 14's order with no work to do).
Made by: agent, under the owner's approval of the Part 14 plan

## 2026-12-17 - Part 14, second issue of the plan: T595 measures first; `jobs.py` waits for the second read-out

Context: the planning session re-read the repository at 02:40 UTC and issued a second version of the Part 14 plan (saved over `docs/project/handoff/focus-2026-12-17.md`; the first issue is in its git history), with corrections for this branch. The owner asked to apply it.
Decision, as recorded in `docs/project/TASKS.md` on 2026-12-17:
- T595 is now "Measure before reordering the morning job": a script and a per-day timing table from the run records first; the order of `_forecast_batch` changes only if the table shows a guard stop or a forecasting run that ended less than 30 minutes before the lock, and then not before the second read-out. The figures in the task were re-computed here from ledger commit `b68c28f` and agree: 24 official forecast files with 15,507 records and no `run_time_budget` record; 183 morning runs in the official window, the longest 45.7 minutes (batch 2026-12-14); of the 182 that started before the lock the latest ended at 08:37 UTC (2026-12-16); the run for 2026-11-24 started at 12:27 UTC, after the lock. The record points to a late start (owner item H20), not to the forecasters.
- `src/arena/ops/jobs.py` is not changed before the second read-out (T545b) is published; the forecaster set not before the first (T545a).
- T596 names its three statements (each forecaster's own reason and first batch date; not a change made because of the read-out; the four common-group forecasters, which are the ensemble's only members, do not change) and the list read on 2026-12-17 (six of the 16 forecasters that wrote forecasts that day; checked against the 2026-12-17 forecast file and `ensemble.MEMBERS`). The measure "at most seven live forecasters" is replaced by "the list the owner approves in H107 (ten or fewer)".
- T597's pre-registration states the estimand (the average expected daily difference up to that day, which may change over time) and labels the sequence exploratory before its own registration date and prospective from then on, because `lab/prereg/live-readout-r1.md` calls further analysis of its window exploratory.
- Owner items first, in this order: H102; H106 and H104; H20; H88, H98; then H107 to H110.
- T602 is unchanged (done); the second issue's wording of it ("deps: T563", "read the cards once and fix only what is missing") describes the same work.
Also on this branch: its own run of the T563 SQL timing (02:00 UTC) was reverted, because the session that owns T563 (branch `claude/gracious-faraday-ldie1o`) had already run it at 01:47 UTC; the first run counts. T563 stays with that session.
Alternatives: keep the first issue's T595 (a reordering inside the protected job, in the middle of the pre-registered window, without a recorded failure that calls for it).
Made by: planning session (corrections), owner (request to apply them), agent (recording and checks)

## 2026-12-17 - T563 moves to the Part 14 session

Context: T563 (measure the Space, `lab/prereg/hf-space-r1.md`) was carried by the session on branch `claude/gracious-faraday-ldie1o`. Its SQL half ran there once, signed out, at 01:01 UTC (committed at 01:47 UTC as `5549f94`, not merged). The Part 14 session ran it again at 02:00 UTC and reverted that run. The owner then asked the Part 14 session to take T563 over.
Decision: PR 132 carries the first run's file unchanged (commit `5549f94` cherry-picked, its record says where it ran), so the Hugging Face branch need not be merged for it. The remaining steps stay as pre-registered: the owner's signed-in GPU run (H106) as the first GPU use after the deployment, then `scripts/space_bench.py finalize`, the card and the serving row, verdicts published as found. One session carries T563 from now on.
Alternatives: keep the second run (it is not the first look at the measurement); merge the other branch separately (the same file through two pull requests).
Made by: owner (handover), agent (recording)

## 2026-12-17 - Part 14, revision 4 of the plan (third issue): T604 and T605 corrected, T607 new

Context: the planning session sent revision 4 of the plan and an addendum (approved by the owner on 2026-12-17, about 13:40 UTC) to this session as a message at 14:02 UTC; the owner asked in this session's chat to record it. Saved as `docs/project/handoff/focus-2026-12-17-r4.md`; the owner's own file `CHANGES_REVISION_4.md` counts where the two differ.
Decision, as recorded in `docs/project/TASKS.md` and `docs/project/HUMAN_TODO.md`:
- T605 is corrected: the recorded text had the electricity case the wrong way round. Checked here against `examples/forecast-audit/german-electricity/expected/report.json`: Brier 0.2499 (fine-tuned) against 0.2337 (base rate); at costs 1:4 both lose 17 and both alert on all 46 cases, as "always alert" does; at 1:1 the fine-tuned model loses 25 against 17 with 32 alerts against 46, so 14 decisions differ; at 1:9 both lose 17. T605 also gets the frame consistency, quality, value (Murphy 1993), one outside result to cite (Nitka and Weron 2023, to be read first) and a dependency on T604.
- T604 is rewritten: the electricity example leads with one control (the cost ratio) and a regret chart whose doubled area is the Brier score (Ehm and others 2016); the rain scenario gains the relative value curve (Richardson 2000); one stated rule for late, missing, skipped, pending and void forecasts; a "use your own file" step read in the browser only; and, from the addendum, a JSON `decision` block compared with the committed report at 1:4, 1:1 and 1:9, the `selfcheck.py` values on the four-case fixture, and a page that works at 390 pixels.
- New T607 (proposed as T606; that id was taken the same morning by pull request 133, a README refresh): GitHub artifact attestations of each official forecast file from a separate workflow, after the first read-out, touching neither `morning.yml` nor `jobs.py`.
- T597 gains: a day enters only when all its questions are resolved; the role is monitoring; the page says an interval valid at every look is wider than a test made once (Henzi and Ziegel 2022); a cross-check against the authors' package `comparecast` in the development environment only, never a runtime dependency.
- T599 gains a section "How this differs from other forecasting benchmarks" (ForecastBench, Prophet Arena, FutureX, Metaculus FutureEval), each statement with its page and date in SOURCES; the plan's "(snippet)" about ForecastBench is written as "to be confirmed on its page". T601 may claim nothing as new beyond that list.
- Order: T545a and T601 on the day the ledger allows; then T607, the table of T595, T603, T604; then T597, T598, T599; T594 and T596 with H107; T600 with H109; T605 after T545b with H110.
- Owner items: H20 stays optional (note added on a second outside starter); new optional H111 (a DOI for the dataset). First: H102; H106 and H104; H88; H98 after the first read-out.
- Three rules for every session: a session report in `PROGRESS.md`; text that leaves the repository under the owner's name is drafted as a fact sheet with a line on how the tool was built, never as a specification pull request and never with a request for stars or votes; no proposal to delete, duplicate, transfer or re-create a Hugging Face Space or dataset.
- Checked and already present, so no task: the Space card's `mcp-server` tag; the morning workflow's cron `7,27,47 19-23,0-8 * * *` (42 slots a night) and its manual start; the restyle of 2026-12-16 (T592, T593); actions pinned to commit ids (T590).
The outside sources the revised tasks cite are not read yet; each task reads them on its official page before using them and records the date in SOURCES (AGENTS 2.2 b).
Alternatives: keep T605's old wording (it states the opposite of the committed result, against I5); take T606 as proposed (the id is used by pull request 133).
Made by: planning session (revision 4), owner (approval and request to record), agent (recording, checks, id change)

## 2026-12-17 - T563: hf-space-r1 recorded as found; no cold start measured (deviation)

Context: the owner ran the pre-registered check from the Space's GPU tab, signed in, at 23:49:43 to 23:49:58 UTC (H106) and attached the raw file. All 24 rows returned both arms. The file records `gpu_calls_before` = 25: the Space process had served 25 GPU calls before the run, so it was not "the first GPU use after the deployment" that `lab/prereg/hf-space-r1.md` ("Who and where") asks for, and its own definition says only 0 means a cold start. The Space counts calls, not what they were; 25 is also exactly what one full run of this check makes (24 rows and one device read), so an earlier run in the same process cannot be ruled out from the file.
Decision: the run is published as found and not repeated (the pre-registration: "the run is not repeated to get a decision"). H1 and H2 do not depend on the order of calls and are decided: adapter met (Brier loss 0.0007, limit 0.005), base met (0.0). The cold start is reported as not measured: `arena.hub.bench.finalize` now writes `cold_start` only when `gpu_calls_before` is 0 and always writes the first call's time under its own name, `first_call` (here 3.78 s), with a test; the card says why. This changes a label, not a verdict, and was written after seeing the file, which this entry records. If the owner reports an earlier run of the check in that process, its file is the one that counts (the pre-registration's "the first run is the one that counts"): it is then committed next to this one and the result is computed from it, and both stay in the repository.
Alternatives: label the 3.78 s a cold start (contradicts the pre-registration's definition); rerun after a restart to get a cold start (a second look at a measured check); drop the latency half (hides a found deviation).
Made by: owner (the run), agent (finalize, labels, recording)

## 2026-12-17 - Part 14 scope freeze approved (H107, first half); the retirement list becomes H112

Context: the owner approved the scope freeze in this session's chat on 2026-12-17 ("5 freeze approved"). H107 asked for two approvals at different times: the freeze now, the retirement list (T596) only after the first read-out.
Decision: H107 is ticked for the freeze; the retirement-list approval moves unchanged to a new owner item, H112, and T596 now needs H112. T594 is done: until the second read-out (window r2 of `lab/prereg/live-readout-r1.md`) there are no new forecasters, lab experiments, cloud services or site pages beyond Part 14 (T594 to T607). Work already pre-registered and under way before the freeze finishes as registered (T563's card and serving row are its own Done when). T487 (LiteRT-LM arm), T511 (daily shadow plan) and T566 (GPU arms on Hugging Face Jobs) are closed as `[x] ... DROPPED by the owner 2026-12-17`; their optional owner items H75, H85 and H97 carry a note that they are no longer needed.
Alternatives: keep one item for both approvals (T596 would read as approved before the list exists).
Made by: owner (approval), agent (recording)

## 2026-12-21 - Forecasts and evidence lead the site (T608)

Context. The owner asked visitors to be able to try a real example as soon as the homepage opens and reach the engineering evidence in one step.

Decision. Feature the latest eligible forecast with the widest spread, and offer a dated replay when that forecast is pending. Reuse the published probabilities and scoring rules. Make the question archive usable without JavaScript and enhance it with search, filters and pagination when scripts are available. Keep the 600 KB load budget and measure the archive separately from individual questions.

Verification. The question page links to recorded inputs, submissions, timing and outcome. Each public release uses the existing Pages and Hugging Face workflows.

## 2026-12-21 - Part 15 "Live use": four features on existing pages, no new pages, US$0 (T615)

Context: the owner asked for a plan to improve the frontend, features and code so that hiring managers can use the project live, answered four questions in chat on 2026-12-21, approved the plan, and then asked this session to implement it. Plan: `docs/project/handoff/live-use.md`.
Decision (the owner's answers): no new pages, so the scope freeze (T594) stays and features go on existing pages; all four features (fair game, cheat the record, watch an agent work, what-if tools); a visitor's own forecasts live only in a personal link, with nothing stored in the browser or sent to a server; live AI shows recorded runs only, US$0. Two notes the owner approved with the plan: the threshold slider appears only where the pre-registered estimate rule allows it (`docs/lab/estimates-r1.md`), which is electricity today; the archive list is split into one part per week, counted as parts of the existing archive, not as new pages. SPEC 11 has the matching amendment on self-hosted scripts.
Alternatives: browser storage for the visitor's forecasts (the privacy page says there is none); a query string for the personal link (browsers send it to the host, so it goes after `#`); live model calls (cost and abuse).
Made by: owner (decisions), agent (recording)

## 2026-12-21 - Ask the Arena: written short answers first, and close questions when unsure (T617)

Context: on the real record of 2026-12-21 the page put the right source first for 5 of 30 typical visitor questions (`evals/golden/ask-visitor-v1.jsonl`, committed before any code change). The document search answered almost everything with three sentences from unrelated files.
Decision: one list of short answers (`src/arena/site/faq.py`) serves Ask and the guide; numbers are named values computed at build time, and an entry whose value or page is missing in a build is left out. Matching ranks all wordings with the existing BM25 class and accepts one only if at least 60% of the words match in both directions, after a small table of synonyms. Documents give one passage, and need two matching words. When no answer is certain, up to three close questions are offered as buttons. The lab README is no longer searched, because it is a list of links and tables.
Measured: 30 of 30 on that set, but its questions and the answers have the same author. A second batch of 30, written after the matching rules (`evals/golden/ask-visitor-unseen-v1.jsonl`), is the fairer number: 2 of 30 before, 17 of 30 after, and 27 of 30 with one click on an offered question. The rules were changed once after seeing it: stop words such as "than" were added (16 to 17) and the close questions were introduced because of it. On `chat-v1.jsonl` no category is worse; methods went from 11 to 12 of 12 and exact lookups from 88.8% to 100%, because the full text of a published question now always finds it.
Alternatives: an embedding model in the browser (tens of MB for a small gain); a live model call (cost, abuse, text leaves the browser); more hand-written wordings for the missed questions (would only fit the test).
Made by: agent (under the approved plan `docs/project/handoff/live-use.md`)

## 2026-12-21 - Phase A choices a reviewer may ask about (T618 to T620)

- The theme button is gone. It forgot the choice on the next page, and remembering it would need browser storage, which the privacy page rules out. The site follows the system setting.
- `value.html` fetches its 393 KB data file only when its section comes near. The old weight check read the bytes before every file had arrived, so it had not seen that this page loads 609 KB.
- The archive's first page lists 14 batch days and links one part per ISO week. Search reads `data/questions-index.json` (204 KB, about 21 KB compressed) on first use. What a visitor types is kept after `#`, which browsers do not send to the server; older links with `?` still work and are rewritten.
- The smoke test after each deploy weighs the key pages, because CI only sees a small demo build. It fails above 600 KB and notes above 500 KB; `play.html` (578 KB) only gets a note until T623.
- Text no longer moves when the two web fonts arrive. CI found this: with its fonts, five pages were over the new limit (up to 0.169), and with Arial as the only font 19 measurements were (up to 0.291). `style.css` now names a stand-in per font: Arial, Liberation Sans or Roboto, scaled to the width and line height of the real font (measured on the paragraphs and headings of every page). After it, the largest shift is 0.079. `font-display: optional` would also stop the jump but would leave a slow first visit without the site's fonts. A device with none of the three fonts still sees the old jump.

## 2026-12-22 - Fair game: how a round is chosen and what the page asks for (T623)

Context: the old game embedded 300 questions, showed no data and linked to the answer.
Decision: one fixed round of five charted questions per batch day, chosen only by the SHA-256 of `play-v1:` plus the question id (`src/arena/site/rounds.py`). A round is a small file (`data/play/<day>.json`), loaded when it is played. The visitor's numbers stay after `#` in the address. The four headline forecasters are compared with the visitor on the questions both answered. The accessibility and layout checks now open pages over HTTP, because the game loads its round with `fetch`.
Alternatives: random rounds (no fair comparison between two people); rounds picked for interest (would need a look at forecasts or answers).
Made by: agent (under the approved plan `docs/project/handoff/live-use.md`)

## 2026-12-22 - Try to cheat the record: what the browser checks (T624)

Decision: the guide serves one sealed day (questions, forecasts, batch seal) and its own and the next two day seals as exact ledger bytes, about 510 KB, loaded only on a click. The visitor edits text, never re-serialised records. The batch seal is included because `ledger verify` also compares it; without it a "full rewrite" in the browser would still fail the real check. A test applies every forgery to a real ledger folder and requires the same verdict from `arena ledger verify`.
Honest limit: after a full rewrite every check passes, and the page says so. A time after the lock cannot be repaired by new seals.
Made by: agent (under the approved plan `docs/project/handoff/live-use.md`)

## 2026-12-22 - What-if tools: where they show and what they assume (T626)

- The threshold tool shows only where the ML model published a quantile distribution, the pre-registered check of estimates has not failed for the topic, and the formula gives the published probability at the real threshold within 0.001. That is electricity today. Weather, crypto and exchange rates get one line that says why there is none.
- The load table adds one limit the plan did not list: the 90-minute limit of the morning job, which breaks before the 09:30 UTC lock. The job limits are read from the workflow files; a row whose source is missing in a build is left out.
- The case study is rendered twice, because the size of the site is known only at the end of the build.
Made by: agent (under the approved plan `docs/project/handoff/live-use.md`)

## 2026-12-22 - "Try it in 90 seconds" links only to what the build has (T627)

Decision: the three links per role live in `src/arena/site/pages/roles.py`, with the design decision that stood in `role.html`. A link is left out when its page or section is missing in a build (a young record has no sealed day, for example). While the Hugging Face links are off (H104), "Connect an AI client" becomes "Read the data as JSON". A question in an address stands after `#`, so it reaches no server.
Made by: agent (under the approved plan `docs/project/handoff/live-use.md`)

## 2026-12-22 - Unit tests run in parallel; two slow tests do less repeated work (T631)

- `pytest-xdist` 3.9.0 (MIT, with `execnet` 2.1.2) joins the development dependencies. `make test` uses one worker per core and keeps each file on one worker, so module fixtures are built once. Coverage is the same as in a serial run (25,328 statements, 2,900 missed), and the 87% gate stays.
- `scripts/build_golden_history.py` remembers the questions and prices of past mornings: over a minute before, 6.5 s after, and the output is byte for byte the committed set.
- The weekly tests fit their small model once and copy it. The cloud retrain tests train the champion with 20 boosting rounds instead of 150; they check the job and its determinism, not the score.
- No test was removed. On a 4-core container the unit tests went from 6 min 9 s (parallel only) to 3 min 16 s (all changes).
Made by: agent (under the approved plan `docs/project/handoff/live-use.md`)

## 2026-12-22 - The site build reads the record once per page family, not once per question (T629)

Context: T482 (2026-12-17) left the build alone because it was a small share of the job. The build has grown with the record since. Profile on the ledger of 2026-12-21 (1,585 questions, 11,227 forecasts, 58 s under the profiler): the question pages, the API and the chat pack scanned every forecast and skip once per question, about 16 s together and growing with the square of the record; wrapping dates in the finished pages took 7 s; writing the OTLP traces 5.5 s; loading and verifying the ledger 6 s and 3.6 s.
Decision: `arena.site.by_question` groups the record once, and `nowrap_dates` looks at the dates of a page instead of each tag. The build went from 25.4 s and 24.1 s to 15.2 s and 14.1 s (two alternating pairs on the same container). `scripts/golden_hash.py` and all files of a build from the real ledger are unchanged, byte for byte. The rest grows in a straight line and stays as it is.
Made by: agent (under the approved plan `docs/project/handoff/live-use.md`)

## 2026-12-22 - Strict types for the whole package (T630)

Context: T586 made eight core packages strict; 73 strict errors remained in 40 other files, and 50 ignores gave no reason.
Decision: the strict flags apply to all of `arena` and no module has an override. Names are imported from the module that owns them, values from untyped libraries get a declared type where they enter, and 23 ignores became real types. The 27 that stay name their error code and reason; `tests/unit/test_strict_types.py` fails on a new one without. Only types changed: `scripts/golden_hash.py` gives the same ledger and site hash.
Made by: agent (under the approved plan `docs/project/handoff/live-use.md`)

## 2026-12-22 - One stylesheet (T628)

Context: `base.html` loaded `style.css`, `portfolio.css` and `forecast.css`. The plan counted 134 unused selectors on 43 pages.
Decision: one `style.css`, with the rules of the other two after its own in the old order, because later rules win. 92 selectors went: those that name a class no template, Python file or script writes. The other selectors that matched nothing on 295 built pages stay, because they belong to a state (no JavaScript, an open menu, a failed check, a colour slot not in use) or cost nothing. The file is 79 KB instead of 87 KB, in one request instead of three. `tests/unit/test_stylesheet.py` fails on a new unused class.
Checked: the browser reads the same 822 rules in the same order as before, apart from the removed ones. Screenshots of 129 pages (1366 px and 390 px, light and dark, and print; 645 pairs) are identical. 16 pairs differed in the first run; repeated, the old build differed from itself in the same way.
Made by: agent (under the approved plan `docs/project/handoff/live-use.md`)

## 2026-12-22 - One workflow audit a day (T632)

Context: `workflow-evidence.yml` ran after every scheduled run and twice a day besides. It wrote 32 to 34 near-identical files a day, 62.7 MB of the ledger on 2026-12-21. Only the official-start check (`src/arena/ops/official.py`) reads them, and that date is fixed.
Decision: one run a day at 04:10 UTC for the two last completed days. Every day is then audited twice, so a dropped schedule or a late re-run is still seen. All old files stay (I2). `workflow_dispatch` still takes 1 to 30 days for a gap.
Cost: a failed workflow is on the audit record the next morning, not within minutes. The `incident` issues and the smoke test still report it at once.
Made by: agent (under the approved plan `docs/project/handoff/live-use.md`)

## 2026-12-22 - CI uses every core and keeps the mypy cache (T631, second part)

Context: with parallel tests the `check` job took 533 s on pull request 141 (installing 112 s, mypy 73 s, unit tests 281 s, end-to-end tests 48 s). The target is 420 s. `pytest -n auto` counts physical cores when `psutil` is installed, as it is in CI; a runner with 4 vCPUs can have two.
Decision: `-n logical` starts one worker per vCPU, and `actions/cache` keeps `.mypy_cache` between runs, keyed on the requirements and `pyproject.toml`. mypy compares file hashes itself, so a changed file, or one that imports it, is still checked.
Measured on pull request 142, first run, cache still empty: 332 s (installing 84 s, mypy 47 s, unit tests 156 s, end-to-end tests 31 s), with the same 2,189 passed tests and the same coverage. Part of the gain may be a faster runner, because the unchanged parts were quicker too.
Limit: the first run after a change of requirements has no cache.
Made by: agent (under the approved plan `docs/project/handoff/live-use.md`)

## 2026-12-27 - The AI provider outage of 24 to 27 December (T634, T635)

Context: the prepaid Anthropic credit ran out during the morning run of 2026-12-24. From then on the provider refused every call with HTTP 400. The forecasters recorded 70 `error` skips that day and 92 on each of the next three (I6), and the ensemble skipped too. Every health check passed: a skip counts as coverage, and only `ml` was checked for errors. The site said "for example missing input data". The owner noticed on 2026-12-27 and added credit.
Decision: a check `llm_available` reads the latest batch with records of the forecasters that call the provider. It fails when 20% or more of at least 5 sampled forecasts are `error` skips, or when a single one names the bill or the key. It uses the latest batch and not today's, so that a resolve run in the night does not close the incident. It turns only the morning run red, because `hf-publish` and `aws-mirror` run only after a successful run and must not stop for a provider bill.
Decision: the pages read the cause from the recorded detail. A new reason code would have changed the ledger schema and left the four days unexplained.
Checked: replayed over all 44 batches, the check fires on 2026-11-13 and on 2026-12-24 to 27, and on no other day. The eleven other days with `error` skips had at most 10% of them.
Effect on the record: the missing forecasts stay missing (I1, I2). The first read-out is not affected: its 30 days are 2026-11-23 to 2026-12-23. The second loses questions: 6 common questions on 2026-12-24 and none on 25 to 27 December. The registered text says that a missed day is not in the window; `window_days` counts these days, because the other forecasters have resolved forecasts. Neither is changed now, after the fact; the second read-out has to name these days.
Rejected: a second provider as a fallback (I6: another model under the same name), a larger daily sample (cost, and it changes the questions in the middle of the second window), and changes to `jobs.py` (freeze T594).
Made by: agent (plan approved by the owner in chat, 2026-12-27)

## 2026-12-28 - Six experimental forecasters retire after their 30-day test (H112, T596); how the test is read (T638)

Written before any live score of the compared forecasters is computed for this test. The public leaderboard has shown running scores since 2026-11-23, so this fixes the reading, not the data.

Context: the owner asked on 2026-12-28 to retire forecasters that show no improvement and approved the list that the rule of T596 names. Each reason is the one already recorded in `catalog.py` or its card, not a live result (I8) and not the first read-out, which is not computed yet:

| Forecaster | Recorded reason |
|---|---|
| `llm_local_ft` | no measurable edge in its evaluation (`docs/lab/qlora-r1.md`) |
| `agent_skills` | its rule was not met (`docs/lab/agent-skills-r2.md`) |
| `agent_committee` | its rules were not met (`docs/lab/agent-committee-r3.md`) |
| `agent_hybrid`, `agent_graph_skills`, `agent_hybrid_skills` | no evaluation of their own |

For the record: `agent_skills` was better than `agent` in the memory replay (`docs/lab/agent-memory-r1.md`). That was not its own rule, and it is a reason to finish the live test first.

Decision, live set afterwards: `base_rate`, `persistence`, `ml`, `llm_context`, `agent`, `agent_graph`, `agent_analyst`, `llm_local`, `bandit_hedge`, `ensemble`. The ensemble and `bandit_hedge` read only the common group, so neither changes. Old records, cards and code stay (I2).

Decision, timing: each forecaster first finishes `lab/prereg/live-agents-comparison.md`. How that text is read:

- An official batch day of a forecaster is a day from 2026-11-23 on for which it has a forecast that was scored, as in the first read-out. The outage days 2026-12-25 to 27 therefore do not count for the forecasters that call the provider. A day still waiting for answers keeps the window open.
- A new version restarts the window. `agent_committee` changed on 2026-12-04 (`skeptic-r4`, T429), so its window starts there.
- Pairs are the questions that the forecaster and the reference (`agent`, `ml`, `base_rate`) both answered. Intervals are the day-block intervals of SPEC 10. The registration has no correction for comparing eight forecasters; the result says so.
- Cost per question (H-L4) is the recorded tokens at the list prices of `arena.llm.pricing`, for the forecaster and for `agent` on the same questions.
- The compared set is every experimental forecaster that is live on 2026-12-28: the six, `agent_analyst` and `bandit_hedge`. The last two stay on whatever the result.

Expected last days, if no batch is missed: `llm_local_ft` has passed it; `agent_skills` 2026-12-31; `agent_hybrid`, `agent_graph_skills` and `agent_hybrid_skills` 2027-01-01; `agent_committee` 2027-01-05. The day count decides, not the calendar.

Decision, exception: a forecaster of the six stays only if it meets H-L1 (better than `agent`) and H-L4 (cost at most 1.5 times `agent`). From the tokens of 14 to 23 December, `agent_hybrid` (about 1.0 times) and `llm_local_ft` (no API cost) can meet H-L4; the other four cost about 1.8 to 3.7 times as much.

Memory: no live forecaster has a memory of its own record. `agent_memory` stays off (`agent-memory-r1`: recalled in 3 of 330 questions, no gain). A retest with the record written into the prompt is T640, after the second read-out because of the freeze (T594).
The second read-out must name the switch-off date under its limits (T596).
Rejected: switching off at once (leaves a registered test unfinished), and keeping the six for the second read-out (they are not in its common group).
Made by: owner in chat, 2026-12-28 (list, timing, memory); agent (the reading of the registration)

## 2026-12-29 - Website: evolve the look, hiring managers first, the home part of T598 now (T641 to T650)

Context: the owner asked for a more appealing and easier website and answered three questions in chat. Plan: `docs/project/handoff/website-evolve.md`.

Decision: (1) keep the light-blue palette and both fonts; add hierarchy, topic icons and better charts, and use white cards only for what a reader opens or operates. (2) The first reader is a hiring manager: result, something to try and author within 30 seconds. (3) The home part of T598 is built now, with links to existing pages; menu labels, the merge of the About pages and new pages stay in T598.
Decision, stylesheet: seven text sizes, three corners and five page widths, enforced by `tests/unit/test_stylesheet.py`. Text inside an SVG keeps the drawing's own units.
Rejected: a redesign from scratch (the palette and fonts work), and raising a page budget to make room.
Made by: owner in chat, 2026-12-29 (1 to 3); agent (stylesheet)

### 2026-12-29 - Website: small departures from the handover (T642 to T644)

- Topic icons are masks in `style.css`, not a `_icons.html` macro. `archive.ts` builds the same rows in the browser, and one CSS rule serves the templates and the script.
- Headings show dates as "Thu 12 Nov". Three assertions in `test_site_evening.py` and `test_site_audit.py` expected the ISO form and now expect the new one; what they check is the same. The stub in `test_disagreement_card.py` follows the removal of `bar_class`.
- The quiet buttons on the home page use a new class `btn-quiet`. `btn-ghost` stays reserved for the hero, as `test_site_layout_markup.py` demands.
- The race chart draws a dot per day only up to 16 days. With 33 days the dots cut the lines into dashes; the values stay in the tooltips and the data table.

### 2026-12-29 - Website: departures from the handover, second part (T645 to T650)

- The lab filter reads the verdict from the visible label of a row, because `test_lab_results.py` pins the start of each row.
- The leaderboard notice about an incomplete common set names the forecasters instead of printing ids; its assertion in `test_scoring_outputs.py` changed with it.
- The status page keeps its contents list on top: beside a side column its two widest tables were cut off.
- The small label above a title is hidden by CSS on every page that has a breadcrumb, so no page text had to change.
- Data tables of a question page (chart data and crypto news mood) share one fold, which keeps every question page at four folds or fewer.
- `plain_ids` now replaces all ids in one pass. Before, a name that contains an id was replaced a second time ("AI AI agent with tools...").
- The social card asks the site's question and has no violet tint any more (T593).

Page heights in pixels on the same ledger, before (`f0d765c`) and after. The value page and Methods are longer on purpose: the value tool now has a legend and never collapses, and Methods gives a third of its width to the contents list.

| Page | 1280 before | 1280 after | 390 before | 390 after |
|---|---|---|---|---|
| `index.html` | 2987 | 2972 | 5537 | 6529 |
| `leaderboard.html` | 2853 | 1915 | 3686 | 2957 |
| `questions/index.html` | 7902 | 4964 | 16714 | 7907 |
| `calibration.html` | 4872 | 4206 | 14451 | 12381 |
| `lab.html` | 5819 | 5606 | 11681 | 11569 |
| `value.html` | 3673 | 4420 | 6036 | 7497 |
| `status.html` | 7468 | 7029 | 11270 | 11237 |
| `methods.html` | 5380 | 5612 | 3354 | 3611 |
| `guide.html` | 5877 | 5769 | 8159 | 8171 |
| `recruiters.html` | 2790 | 2709 | 5530 | 5712 |

### 2026-12-30 - Website, second round: the owner's choices and T651

- The owner chose in chat: charts first on every results, experiment and engineering page (no motion, no colour per section); "About this project" merges into the Case study now; a row under the header shows the pages of the current section.
- The anomaly experiment printed program code where its two thresholds should be. The thresholds were never stored. The broken clause was removed from `evals/results/lab-anomaly.json` and its card instead of typing numbers in; every metric is unchanged. A future run writes the thresholds correctly.
- The Pareto charts number their dots and name them in a key beside the plot. Names next to the dots overlapped, and moving them apart left it unclear which name belonged to which dot. The points are the committed ones.
- T643 was ticked although date labels still touched on real data. `tools/a11y/layout.js` now checks every chart label on every forecaster and topic page and one question page per topic.

### 2026-12-30 - Simple pages: the owner's choices (plan `docs/project/handoff/website-simple.md`)

- The owner found the pages cluttered and chose in chat: a home page of four blocks; four or five main pages in the row under the header, the rest under "More"; one closed "Details" part per page for technical detail. Nothing is deleted from the record.
- An experiment without a paired comparison says so ("no paired comparison with an interval") instead of "no comparison was registered", because several of them were pre-registered (T653).
- The verdict sentence of an experiment is words only; its difference and interval stand on the line below.
- T659: the home page has no separate "Try today's question" button although the plan drew one, because the question card with its own button stands directly below; two solid buttons would break the plan's own rule. The replay is a quiet link in the card. On phones "More" does not repeat the page name, so the row stays on one line.
- T654: the sentence of a hypothesis counts only comparisons with at least 30 questions, and the page says when a status rests on fewer ("read with care"). The status itself is still what `findings()` returns.
- T655: "best" on a topic means the lowest score on the shared questions, always next to the base rate and with a sentence on whether the difference is supported. The forecaster list says that it is not a ranking.
- T656: no page needs a contents list any more, so `site/toc.py`, its styles and scripts are gone; `site/tables.py` keeps the table helpers. The phone-only script that folded Methods and Stack is replaced by plain `<details>`, which also work without JavaScript. The `play.js` check for it now checks that a link into a closed fold opens it.
- T656: the questions of the FAQ are grouped into five folds; the test looks for each question as a heading instead of a summary. The limits on Methods stay open.
- T657: About forwards to the case study. Its eight "What this project demonstrates" cards are gone because the role pages and the skills table say the same. `docs/case-study.pdf` was printed again in T660.
- Last look at 390 px: words were broken inside table cells on 12 pages, which no check saw. One style rule caused it; `layout.js` now reports a broken word. "The last 7 days" on Status showed only ticks for 24 to 27 December although AI forecasts were missing; it now counts them.
- Beyond the plan, the Open data and Euro value pages were folded in the same way.
- Heights at 1280 px on the real ledger, before and after: home 2,952 to 1,791; findings 4,320 to 2,405; lab 5,603 to 2,167; status 7,058 to 2,328; methods 5,612 to 2,596; evals 5,617 to 2,029; guide 5,803 to 2,312; stack 8,491 to 3,138; backtests 2,888 to 2,258; LLM results 8,027 to 3,315; open data 4,304 to 1,860. All targets of the plan are met, and the limits in `tools/a11y/budgets.json` are lowered to match.

### 2026-12-30 - Shorter README (T660)

- The owner asked in chat for a simpler, better-looking README for hiring managers, and chose a banner with three numbers and one short page. It went from 185 to about 110 lines. The folder table and the counts are in `docs/CODE_TOUR.md`, the full diagram in `docs/DESIGN.md` (it replaces a text drawing there), the audit command in `docs/USAGE.md`.
- The banner and the role table are generated by `scripts/readme_sections.py` from committed files (I5). A role number that only the ledger holds is not shown there.
- The data science row shows the decision in euros, not "experiment design written before the data": the read-out was registered part-way through its first window. For the same reason the README now says that the rules were fixed "before the read-out", not "in advance".
- `docs/case-study.pdf` was printed from the new case study page. The closed Details parts are left out so that it stays one page.
- Rejected: a screenshot on top (its text is too small on GitHub), more badges, emoji, an animated picture.
- After the README commit, CI's `a11y` job found that the retraining page moved while it loaded (0.106, limit 0.1). Bold and code words in the middle of a paragraph jumped to another line when the web font arrived. The paragraph is shorter and its label comes first; with a stand-in font 4% narrower to 4% wider, or none, it moves at most 0.006. A few pages still pass 0.1 only when the stand-in font is 2 to 4% off or missing (among them audit, data and the German page), because one paragraph gains a line; they pass the check as it runs.

## 2026-12-31 - Two exceptions to the scope freeze: ForecastBench and a model comparison (T661 to T666); lab limit US$100

Context: the freeze of 2026-12-17 (T594) allows no new lab experiment before the second read-out. The owner has US$100 of Claude API credit that ends in mid-January and asked to use it for evaluations of this project.

Decision (owner, in chat, 2026-12-31): two experiments are exceptions to the freeze, `forecastbench-r1` (at most US$55) and `model-tier-r1` (at most US$32, then repeats from what is left). The lab limit rises from US$6.50 to US$100.00. The repository secret `ARENA_LLM_API_KEY` may be used for them inside these caps, `forecastbench.yml` and `llm-eval.yml` may be started, and the agent may merge its pull requests of this part into `main` when all checks are green. US$3 of the credit stay reserved for the daily forecasts. Everything else in the freeze stands.

Choices of the agent:

- **The live record is not touched.** Both experiments are evaluations (L1). The comparison uses only the 420 questions of the published first read-out; nothing after 2026-12-23 is read, because the second read-out is open.
- **Opus 5.6 answers the market questions only if its pilot projects at most US$44**, not US$50 as first planned. The cap of US$50 holds back up to US$3.40 for questions in flight, so a projection close to it would end with unanswered questions.
- **Names are built from the models that answered,** and a mix of models in one kind of question is refused, because names on that leaderboard cannot change.
- **`arena eval run --max-usd`** also turns on one retry after HTTP 429 or 529 (`RetryOnceLLM`, T484). Runs without it behave as before. A model chosen in `llm-eval.yml` needs this cap.
- `docs/project/LAB_BUDGET.md` named a script that does not exist (`scripts/lab_budget.py`); it now names the real check.
- **T665 no longer waits for T662** (owner, in chat, 2026-12-31): the caps of all runs together are US$96.80, so the comparison cannot take money from the ForecastBench round. Its pre-registration names no dates.

Alternatives: letting the credit lapse, or waiting for the ForecastBench round of 31 January (rejected by the owner); more forecasters or a larger daily sample (they would change the live test in the middle of its second window).

Made by: human (scope, money, merging) and agent (the choices listed).

## 2026-12-31 - TwIL models considered and not used

Context: the owner asked whether webAI's TwIL formal-logic models could improve this project.

Decision: no. The scope freeze (T594) allows no new forecaster or lab experiment before the second read-out. The models would not fit after it either: their cards describe formal logic (translation, entailment, Lean) and say nothing about probabilities or forecasting, and the licence allows only non-commercial research and education.

Alternatives: a TwIL row in the open-model evaluation (`hf-open-eval.yml`), rejected for both reasons.

Sources (read 2026-12-31): https://huggingface.co/webAI-Official/TwIL-LM3 and its `LICENSE.md`.

Made by: human (approved the plan in chat) and agent (the check).
