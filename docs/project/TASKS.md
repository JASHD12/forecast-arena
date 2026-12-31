# docs/project/TASKS.md - backlog

Work top to bottom. `python scripts/status.py` prints the next ready task.

Legend: `[ ]` open, `[x]` done, `[!]` blocked or waiting (reason appended, see AGENTS.md 2.4).
`deps:` tasks that must be done first. `needs:` items in docs/project/HUMAN_TODO.md the human must tick.
`(live)` marks tasks that change the public pipeline: be extra careful and verify after.
Section numbers refer to docs/SPEC.md. Every task also requires `make check` to pass.

Keep the first line of each task in exactly this shape; the status script parses it.

## Phase 0 - Bootstrap

- [x] T001 · Repository skeleton and tooling (deps: -)
  - Do: `pyproject.toml` (package `arena`, Python >= 3.12, `src/` layout), lock file, lint
    and test config, `Makefile` with `setup`, `lint`, `test`, `e2e` (no-op for now),
    `check`, `status`, `smoke-sources`; MIT `LICENSE`; `README.md` stub; extend `.gitignore`.
  - Done when: `make setup && make check` exit 0; `python -c "import arena"` works.
- [x] T002 · CI workflow (deps: T001)
  - Do: `.github/workflows/ci.yml` running `make check` on push and pull request to `main`.
    Look up current action versions and record them in `docs/SOURCES.md`.
  - Done when: `gh run list --branch main --limit 1` shows a successful run of this commit.
- [x] T003 · Config and clock (deps: T001)
  - Do: `arena.config` (typed settings from `ARENA_*` environment variables with defaults;
    no secrets in code); `arena.clock` (`Clock` protocol, `SystemClock`, `FixedClock`).
  - Done when: unit tests cover defaults, overrides and a fixed clock.
- [x] T004 · Core schemas (deps: T003)
  - Do: pydantic v2 models for section 5; canonical JSON serialisation (sorted keys,
    UTF-8, newline-terminated); JSON Schemas exported to `docs/schemas/`.
  - Done when: round-trip and validation tests pass; a schema-drift test fails if models
    change without re-exporting.
- [x] T005 · Documentation scaffolding (deps: T001)
  - Do: `docs/SOURCES.md` (table: fact, source URL, date checked), `docs/RUNBOOK.md` stub,
    `docs/METHODS.md` stub, `docs/explainers/README.md`.
  - Done when: files exist and are linked from `README.md`.

## Phase 1 - Ledger

- [x] T010 · Append-only ledger storage (deps: T004)
  - Do: `arena.ledger` reader and writer over a directory with the layout of section 6:
    atomic writes, schema validation on write and read, duplicate-id rejection.
  - Done when: tests prove appends never change earlier bytes, a simulated crash leaves no
    partial file, and duplicates are refused.
- [x] T011 · Seals and hash chain (deps: T010)
  - Do: batch seal, day seal, chain, and `arena ledger verify` as in section 6.
  - Done when: tamper tests (edit, delete, reorder, forecast after lock) each make `verify`
    fail with a clear message; an untouched ledger passes.
- [x] T012 · Git sync for the ledger branch (deps: T010)
  - Do: helpers that check out `ledger` into `./_ledger` (creating the orphan branch if
    absent), commit as `ledger: <job> <date>`, pull with rebase and retry on conflict, and
    never force.
  - Done when: tests against a temporary bare repository cover first run, normal run and
    a simulated concurrent push.
- [x] T013 · Commit-time verification (deps: T011, T012)
  - Do: `arena ledger verify --git` checks from branch history that each batch commit
    landed before its lock time. Write the honest limits of this evidence into
    `docs/METHODS.md`.
  - Done when: tests with a fabricated late commit fail verification.
- [x] T014 · Run manifests (deps: T010)
  - Do: a context manager that records job, date, code SHA, package versions, timings,
    counts, warnings and LLM usage to `runs/`.
  - Done when: tests show a manifest is written on success and on failure.
- [x] T015 · Command-line interface (deps: T014)
  - Do: `arena` CLI with groups `questions`, `forecast`, `resolve`, `score`, `site`,
    `ledger`, `daily`, `report`; common options `--date`, `--dry-run`, `--ledger-dir`.
  - Done when: `arena --help` lists the groups and CLI tests pass.

## Phase 2 - Power domain, baselines, first live day

- [x] T020 · HTTP layer (deps: T003)
  - Do: shared HTTP client: timeouts, retries with backoff, identifying User-Agent (from
    `ARENA_CONTACT`, else the repository URL), optional response snapshot to disk.
  - Done when: tests with a mocked transport cover retry, timeout and User-Agent.
- [x] T021 · SMARD client (deps: T020)
  - Do: verify section 7.1 against the live service and current community docs; implement
    chunk index and series fetch returning a tidy UTC-indexed frame; handle nulls and
    weekly chunks; record small real fixtures with provenance.
  - Done when: unit tests pass on fixtures including a clock-change week;
    `make smoke-sources` fetches the latest day-ahead prices.
- [x] T022 · Domain contract and registry (deps: T004)
  - Do: the `Domain` protocol of section 7.0, a registry, the as-of gateway helper, the
    degeneracy rule, and a toy domain for tests.
  - Done when: tests show the gateway never returns a value newer than `asof`.
- [x] T023 · Power history and availability rules (deps: T021, T022)
  - Do: fetch trailing windows for daily jobs; a full-history backfill into a git-ignored
    cache for training; conservative availability rules documented in `docs/SOURCES.md`.
  - Done when: backfill completes and prints a summary; cache is not tracked by git.
- [x] T024 · Power question templates (deps: T023)
  - Do: the six templates of section 7.1 with thresholds, ids, texts and params.
  - Done when: golden tests on fixed fixture dates (ordinary day, both clock-change days,
    a holiday) match; generation is deterministic.
- [x] T025 · Power resolver (deps: T024)
  - Do: resolution, evidence snapshot, grace period, void rules, revision detection.
  - Done when: tests cover a normal day, missing hours, a 23-hour and a 25-hour day.
- [x] T026 · Forecaster contract and baselines (deps: T022)
  - Do: `Forecaster` protocol; `base_rate` (8.1) and `persistence` (8.2), using history
    replayed through the real question and resolver code.
  - Done when: tests cover smoothing, the under-10-instances rule and the fallback.
- [x] T027 · Daily jobs and offline end-to-end test (deps: T015, T025, T026)
  - Do: `arena daily morning` and `arena daily resolve`: idempotent, lock-time enforced
    (late runs record a miss and write no forecasts), a failed forecaster never aborts the
    batch. `make e2e` simulates five days offline; add it to `make check`.
  - Done when: `make e2e` passes; running a job twice for one date changes nothing.
- [x] T028 · Scoring v1 (deps: T027)
  - Do: Brier, log score, skill against `base_rate`, counts, clipping (section 10).
  - Done when: property tests pass (perfect = 0, constant 0.5 = 0.25).
- [x] T029 · Static site v1 (deps: T028)
  - Do: `arena site build`: Home, Methods stub, Status, About placeholder; disclaimer and
    attributions on every page; responsive; light and dark theme.
  - Done when: the site builds from the e2e ledger; an internal link check passes.
- [x] T030 · Scheduled workflows (live) (deps: T027, T029; needs: H03)
  - Do: `morning.yml`, `resolve.yml` per sections 4 and 12 with a `dry_run` input, shared
    concurrency group, minimal permissions, ledger push and Pages deploy.
  - Done when: `gh workflow run morning.yml -f dry_run=true` and the same for `resolve.yml`
    finish successfully.
- [x] T031 · Promotion to stable (live) (deps: T030)
  - Do: `promote.yml` fast-forwards `stable` after CI succeeds on `main`; scheduled jobs
    check out `stable`.
  - Done when: after a green CI run, `stable` and `main` point to the same commit.
- [x] T032 · Rehearsal go-live (live) (deps: T031)
  - Do: trigger a real morning run; confirm the ledger branch holds today's questions,
    forecasts and batch seal committed before lock; confirm the site is reachable at the
    Pages URL; write "Daily operations" and "If something breaks" in `docs/RUNBOOK.md`;
    record the rehearsal start date in `docs/project/PROGRESS.md` and `README.md`.
  - Done when: `arena ledger verify --git` passes on the real ledger and the Pages URL
    returns the Home page.
- [x] T033 · Health checks and incident issues (live) (deps: T032)
  - Do: the health checks and alert behaviour of section 12.
  - Done when: a deliberately failing dry run opens one `incident` issue and a following
    healthy run closes it.
- [x] T034 · Next-day verification (deps: T032)
  - Do: at least one day after T032, confirm questions resolved, scores appeared, the day
    seal exists and verify passes. Fix anything found. If it is too early, mark this task
    `WAIT(until=<date>)`.
  - Done when: the Status page shows one fully resolved batch.
- [x] T035 · Official-start rule (deps: T033)
  - Do: implement principle 2.9: clean-day streak tracking, one-time write of
    `meta/official_start.json`, rehearsal banner on the site, exclusion from headline scores.
  - Done when: tests cover a streak broken by an incident and the one-time write.
- [x] T036 · Explainers 01 and 02 (deps: T032)
  - Do: `docs/explainers/01-ledger-and-forecast-before-truth.md` and
    `02-power-market-questions.md` in the format of AGENTS.md section 8.
  - Done when: both files exist, each with ten interview questions and answers.

## Phase 3 - More domains

- [x] T040 · Weather sources (deps: T022, T020)
  - Do: verify and choose the forecast source and the observation source (section 7.2);
    clients, station mapping in config, fixtures, decision recorded.
  - Done when: unit tests pass; `make smoke-sources` fetches a forecast and yesterday's
    observations for each city.
- [x] T041 · Weather questions, resolver, as-of snapshot (deps: T040)
  - Do: templates and resolver of section 7.2; the morning job stores the forecast values
    it saw under `snapshots/weather/`.
  - Done when: golden tests pass, including a day with missing observations (void).
- [x] T042 · Wikimedia pageviews client (deps: T020)
  - Do: verify section 7.3; top-list and per-article fetch, title encoding, lag handling,
    Wikidata person check; fixtures.
  - Done when: unit tests pass; `make smoke-sources` fetches the latest published top list.
- [x] T043 · Attention questions and resolver (deps: T042, T022)
  - Do: selection rules, exclusions, blocklist config, template and resolver (7.3).
  - Done when: golden tests show person articles and blocklisted titles are never
    selected, and selection is deterministic for a batch date.
- [x] T044 · ECB reference-rate client (deps: T020)
  - Do: verify the official endpoint and terms (7.4); client; publication-day calendar.
  - Done when: unit tests pass on fixtures; `make smoke-sources` fetches the latest fixing.
- [x] T045 · Markets questions and resolver (deps: T044, T022)
  - Do: templates and resolver of section 7.4.
  - Done when: tests cover a Friday batch, a weekend (no questions) and a holiday.
- [x] T045a · Plain-language question titles (deps: T041, T043, T045) (owner request 2026-11-12)
  - Do: short display titles for every template, shown on Home, Questions and question
    pages, with the exact text and rule kept on every question page; never stored in the
    ledger or shown to forecasters.
  - Done when: tests cover every template and the fallback to the exact text.
- [x] T045b · Weather city duels `warmer_than`, `wetter_than` (deps: T041) (owner request 2026-11-12)
  - Do: fixed pairs Berlin vs Munich, Hamburg vs Frankfurt; generation, resolver (ties NO),
    void on missing data, context with both cities, `ml` rule.
  - Done when: golden and unit tests pass and the v1 weather questions are byte-identical
    to the frozen goldens.
- [x] T045c · Weather events `frost_day`, `gust_gt` (deps: T041) (owner request 2026-11-12)
  - Do: verify the gust field in the source docs; gust-only fixture recorded from the real
    API; generation, resolver, context, `ml` rules (`weather-rules-r2`).
  - Done when: golden and unit tests pass; stations without gust data get no gust question.
- [x] T045d · Crypto domain: CoinGecko client, `up` and `bigmove` for five coins (deps: T022) (owner request 2026-11-12)
  - Do: verify the API docs; client with the key in a header; domain, resolver with
    revisions, `ml` rule, titles, site attribution; fixtures recorded from the real API.
  - Done when: unit tests cover parsing, generation, no leakage, ties, voids, revisions,
    the model, the missing-key skip and the attribution.
- [x] T045e · Enable crypto (live) (deps: T045d, T046; needs: H12)
  - Code and workflows done 2026-11-22 (owner set the secret `ARENA_COINGECKO_API_KEY` and asked for crypto to go live): morning, evening and resolve pass the key and default to `power,weather,attention,markets,crypto`; a unit test limits the secret to those three jobs. Waits for the first live evening or morning run after the merge to write crypto questions and for `verify` to pass.
  - Do: pass `ARENA_COINGECKO_API_KEY` to the morning and resolve workflows; add `crypto`
    to the live domains.
  - Done when: a real morning run writes crypto questions and verify passes, or
    `WAIT(until=<date>)`.
  - Verified 2026-11-22 21:50 UTC: the first scheduled evening run after the merge (run 45073044132) wrote the crypto questions of the 2026-11-23 batch (5 `up` and 5 `bigmove` for the coins, CoinGecko in the text); the ledger verifies (355 files, 10 batch seals). The first crypto forecasts come with tomorrow's morning run.
- [x] T045f · Site improvements (owner request 2026-11-12) (deps: T045a)
  - Do: guide/FAQ, question-page verdict and "who was closest", archive by day with topic
    filters, leaderboard bars and friendly names, how-it-works strip, Atom feed, favicon
    and share metadata, 404 page, print styles.
  - Done when: tests cover the new pages, the feed and the ranking; link check and a11y
    lint pass.
- [x] T045g · EU compliance groundwork (owner request 2026-11-12) (deps: T045f)
  - Do: Imprint and Privacy pages on every page, factual privacy section, AI disclosure,
    CC BY change notes, no-third-party-requests test, `docs/COMPLIANCE.md`.
  - Done when: tests pass; the owner's legal text is tracked in H05.
- [x] T045h · Tech stack page and LLM effort setting (owner request 2026-11-12) (deps: T045f, T063)
  - Do: `stack.html` from the build environment and the ledger; `ARENA_LLM_EFFORT`,
    output-token and daily-token caps as workflow variables; H13 for a frontier model.
  - Done when: tests cover the effort request field and the stack page.
- [x] T045i · Open data and SQL analytics with DuckDB (owner request 2026-11-12) (deps: T045f)
  - Done when: tests cover empty and populated ledgers and a Parquet round-trip.
- [x] T045j · Diebold-Mariano test in backtest reports (owner request 2026-11-12) (deps: T071)
  - Done when: tests check a hand-computed statistic and the edge cases.
- [x] T045k · Permutation feature importance in the weekly job (owner request 2026-11-12) (deps: T056)
  - Done when: a test shows it in the weekly summary and deterministic.
- [x] T045l · mypy in make check (owner request 2026-11-12) (deps: T001)
  - Done when: `mypy src/arena` reports no issues and runs in `make check`.
- [x] T045m · Quantile diagnostics and site round 4 (owner request 2026-11-12) (deps: T045k)
  - Done when: tests cover pinball loss, coverage, the forest plot and the About page.
- [x] T046 · Enable the new domains (live) (deps: T041, T043, T045, T034)
  - Verified 2026-11-15: 29 questions across power/weather/attention; markets closed Sunday; ledger verification passes.
  - Do: extend the e2e test to all four domains, then enable them in the live config.
  - Done when: the next real morning run writes questions for all applicable domains and
    verify passes. If that run has not happened yet, mark `WAIT(until=<date>)`.
- [x] T047 · Explainer 03 (deps: T046)
  - Do: `docs/explainers/03-question-design-and-base-rates.md`.
  - Done when: the file exists in the required format.

## Phase 4 - Classical ML forecasters

- [x] T050 · Backtest harness (deps: T027)
  - Do: walk-forward replay through the real question, context and resolver code into a
    separate `backtests/` store, labelled as backtest everywhere (integrity rule I4).
  - Done when: a test proves backtest records cannot be written to the live ledger.
- [x] T051 · Power model (deps: T050, T023)
  - Do: section 8.3 power model, validation, calibration, model card. Measure for seven
    days whether official day-ahead forecasts are published before lock before using them.
  - Done when: the backtest report compares `ml` with `base_rate` and `persistence` with
    intervals. Ship it even if it does not win, and say so on the model card.
- [x] T052 · Weather model (deps: T050, T041)
  - Do: section 8.3 weather model; rule-based version until 60 days of snapshots exist.
  - Done when: the forecaster returns probabilities for both templates in tests.
- [x] T053 · Attention model (deps: T050, T043)
  - Do: section 8.3 attention model with backtest and model card.
  - Done when: the backtest report exists with intervals.
- [x] T054 · Markets model (deps: T050, T045)
  - Do: section 8.3 volatility model; direction fixed at 0.5 unless skill is shown.
  - Done when: the backtest report exists; the direction decision is recorded.
- [x] T055 · Model registry (deps: T051)
  - Do: versioned artefacts with metadata under `models/` on the ledger; loading by
    version; `model_missing` skip when absent.
  - Done when: tests cover load, missing model and version reporting.
- [x] T056 · Weekly retraining workflow (live) (deps: T055, T052, T053, T054)
  - Do: `weekly.yml` per section 12: retrain, compare, promote by rule, model card, MLflow
    file-backed run with a published summary.
  - Done when: a `dry_run=true` dispatch succeeds and prints the promotion decision.
- [x] T057 · Enable the ML forecaster (live) (deps: T056, T046)
  - Verified 2026-11-19 on the ledger: `ml` 33 of 33 forecasts in each batch 2026-11-16 to 2026-11-19, with artifact SHA and version.
  - T193a implements activation; the already sealed 15 November batch is immutable. Verify the next actual pre-lock batch.
  - Do: turn on `ml` in the live config after the e2e test includes it (models: power,
    attention from the registry; weather `WeatherRules`, markets `MarketsModel`, crypto
    `CryptoModel`).
  - Done when: a real morning run records `ml` forecasts for every question, or
    `WAIT(until=<date>)` until that run exists.
- [x] T058 · Explainer 04 (deps: T057)
  - Do: `docs/explainers/04-ml-models-leakage-calibration.md`.
  - Done when: the file exists in the required format.

## Phase 5 - LLM forecasters

- [x] T060 · LLM client (deps: T003)
  - Do: section 9.1: protocol, `FakeLLM`, two adapters written against current official
    API documentation, usage accounting.
  - Done when: adapter tests pass with mocked HTTP; no test needs a key.
- [x] T061 · Budget guard (deps: T060, T014)
  - Do: section 9.4 caps counted across all runs of a UTC day.
  - Done when: tests show the cap stops calls and produces `budget_exhausted` skips.
- [x] T062 · Prompts and strict parsing (deps: T060)
  - Do: section 9.2: versioned prompt files, strict parser, one repair retry.
  - Done when: tests with malformed outputs produce `parse_failure` skips, never a number.
- [x] T063 · Plain and context LLM forecasters (deps: T061, T062, T027)
  - Do: `llm_plain`, `llm_context`, and the seeded stratified daily sample (8.4).
  - Done when: e2e with `FakeLLM` shows all LLM forecasters answering the same sample.
- [x] T064 · Live LLM smoke workflow (deps: T063; needs: H04)
  - Do: `llm-smoke.yml` (manual, two calls, prints usage, writes nothing).
  - Done when: a dispatch succeeds and reports token usage.
- [x] T065 · Enable plain and context LLM forecasters (live) (deps: T064, T046)
  - Verified 2026-11-19 on the ledger: `llm_plain` and `llm_context` forecast on a seeded daily sample in every batch since 2026-11-13, with `not_sampled` skips elsewhere and 0 of 49 answers unparseable on 2026-11-19 (health report).
  - Do: enable both in the live config.
  - Done when: a real morning run records their forecasts within the caps, or
    `WAIT(until=<date>)`.
- [x] T066 · Agent tools (deps: T063)
  - Do: section 9.3 tools; verify terms and choose news backends; compact trace logging.
  - Done when: tests cover each tool, the call limit and the time limit.
- [x] T067 · Agent forecaster (deps: T066, T055)
  - Do: tool-use loop with `FakeLLM`-scripted tests; injection hygiene in the prompt;
    headline-only storage.
  - Done when: a test with a tool result containing instructions shows they are ignored
    by the harness (no extra tool calls, no changed output contract).
- [x] T068 · Enable the agent forecaster (live) (deps: T067, T065; needs: H04)
  - Verified 2026-11-19 on the ledger: `agent` forecasts (11 to 12 per day, the rest `not_sampled`) with traces in every batch since 2026-11-14; `agent_graph` 3 to 4 per day.
  - Do: enable `agent` in the live config.
  - Done when: a real morning run records agent forecasts and traces within the caps, or
    `WAIT(until=<date>)`.
- [x] T069 · Explainer 05 (deps: T068)
  - Do: `docs/explainers/05-llm-forecasters-and-agent.md`, including costs and failure modes.
  - Done when: the file exists in the required format.

## Phase 6 - Statistics and the full site

- [x] T070 · Statistics (deps: T028)
  - Do: calibration bins, calibration error, Murphy decomposition, day-block bootstrap,
    paired differences (section 10).
  - Done when: tests on synthetic data with known answers pass; results are seed-stable.
- [x] T071 · Leaderboards (deps: T070)
  - Do: common-set and all-question boards, per domain, with the wording rules.
  - Done when: tests cover the "too early to tell" label and common-set selection.
- [x] T072 · Site v2 (deps: T071)
  - Do: all pages of section 11 except Findings; question archive and per-question pages;
    version changelog; About from `site_content/` with a placeholder if absent.
  - Done when: the site builds from the e2e ledger; link check passes; pages render at
    phone width.
- [x] T073 · Findings page (deps: T072)
  - Do: templated factual statements about H1-H4 from the scores, plus the human block
    from `site_content/findings.md` (placeholder if absent).
  - Done when: tests show no statement claims support unless the interval excludes zero.
- [x] T074 · Accessibility and performance pass (deps: T072)
  - Do: semantic HTML, contrast, keyboard use, charts readable without colour alone,
    small page weight; link check in CI.
  - Done when: an automated accessibility lint run in CI reports no serious issues.
- [x] T075 · Explainer 06 (deps: T071)
  - Do: `docs/explainers/06-scoring-and-statistics.md`.
  - Done when: the file exists in the required format.

## Phase 7 - Operations and monitoring

- [x] T080 · Status page (deps: T072, T033)
  - Do: last runs, missed days, voids, parse failures, LLM usage, source freshness.
  - Done when: the page builds from the e2e ledger with all panels populated.
- [x] T081 · Drift monitoring (deps: T056)
  - Do: weekly Evidently report (feature drift, prediction drift, performance over time)
    published under the Status page.
  - Done when: the weekly dry run produces the report from fixture data.
- [x] T082 · Experiment summary (deps: T056)
  - Do: export MLflow run summaries to a page linked from Status; record in `docs/project/DECISIONS.md`
    whether a remote tracking server is worth a human item (default: no).
  - Done when: the page lists at least the fixture runs.
- [x] T083 · Dockerfile (deps: T027)
  - Do: image that runs `make e2e`; CI builds it (no registry push).
  - Done when: `docker build` and the containerised e2e succeed in CI.
- [x] T084a · Dependency hygiene: audit and outdated report (deps: T002)
  - Do: vulnerability audit in CI as a non-blocking report; a monthly workflow that lists
    outdated pins in its job summary (no automatic merges).
  - Done when: both workflows run successfully once.
- [!] T084b · Dependency hygiene: open an issue with the outdated pins (deps: T084a; needs: H11) BLOCKED(needs H11)
  - Do: let the monthly workflow open or update one issue listing outdated pins.
  - Done when: a dispatch opens the issue once and a second dispatch updates it.
- [x] T085 · Explainer 07 (deps: T080)
  - Do: `docs/explainers/07-operations-and-monitoring.md`.
  - Done when: the file exists in the required format.

## Phase 8 - Ensemble and human panel

- [x] T090 · Ensemble forecaster (deps: T071, T057)
  - Done 2026-11-19: `src/arena/forecasters/ensemble.py` (logistic regression on the logits of the common-set members plus domain indicators; weekly fit on official-record rows only; threshold 300 resolved common-set forecasts), the morning job passes peer forecasts, `live_ensemble` registers it only when active. Tests: inactive without an official start or below the threshold, trains only on official rows resolved before the week's fit, a skip when a member is missing.
  - Do: section 8.6 with walk-forward training and the activation threshold.
  - Done when: tests show it stays inactive below the threshold and trains only on
    resolved official-record forecasts.
- [x] T091 · Human panel intake (deps: T027)
  - Do: section 8.7 CSV adapter, validation, pseudonyms, median rule; fixtures;
    `docs/PANEL_SETUP.md` with step-by-step instructions for the human.
  - Done when: tests cover late rows, duplicate rows, bad tokens and fewer than 3 answers.
- [x] T092a · Done 2026-12-04: `human_panel` wiring behind the flag `panel` (`ARENA_PANEL`, off) and `ARENA_PANEL_CSV_URL` in `morning.yml`; a missing or unreadable sheet is a recorded `model_missing` skip, no allowlist configured (SPEC 8.7 makes it optional). Done when: `tests/unit/test_panel_wiring.py` green, catalog snapshot updated
- [ ] T092 · Enable the human panel (live; the wiring is T092a, what is left is recruiting and the two repository variables) (deps: T091, T046; needs: H06) (2026-12-04: owner approved building the flag-off wiring now, design in `docs/project/handoff/HANDOVER-2026-12-04.md`; 2026-11-28 note: the intake code exists in `forecasters/panel.py`, but nothing reads `panel_csv_url` outside `config.py`; `wiring.py`, `morning.yml` and the catalog have no flag for it, so besides recruiting the panel (H06) the wiring and a workflow variable are still to be written)
  - Do: enable intake in the morning job.
  - Done when: a real morning run ingests panel rows, or `WAIT(until=<date>)`.
- [x] T093 · Done 2026-12-07: the ensemble registered with the batch of 2026-12-07 (47 `ensemble` forecasts, version `ensemble-lr-r1-2026-12-05-n156`, same count as every other forecaster, read from `origin/ledger` `forecasts/2026/12/07.jsonl`). It has no scored leaderboard row yet: its first questions resolve on 2026-12-08. (Enable the ensemble (live), deps: T090, T068.)
  - 2026-11-19 (owner: yes, start 2026-11-23): nothing is left to code. The ensemble registers itself once
    `meta/official_start.json` exists and 300 resolved common-set forecasts (75 questions answered by all
    four members of the common group, about 12 to 15 a day; this said 60 questions and five members before
    `llm_plain` was retired on 2026-11-27) exist from the official record, using the weekly cutoff (Monday minus 2
    days). Owner action H24 sets `ARENA_OFFICIAL_START_NOT_BEFORE=2026-11-23`. Expected: official start
    2026-11-23 if 19 to 22 Nov are clean days; first ensemble forecasts in the batch of Monday 2026-11-30.
    `tests/unit/test_ensemble.py::test_live_ensemble_is_registered_last_only_with_an_official_start` covers
    the switch on a real ledger folder. Done when: the ensemble appears on the Leaderboard; record the
    date in PROGRESS, or move the WAIT date.
- [x] T100 · README (deps: T072)
  - Do: what it is, live link, architecture diagram, how it works, how to reproduce, data
    attribution, limitations, how it was built.
  - Done when: a newcomer can run `make setup && make check` from the README alone.
- [x] T101 · CV numbers report (deps: T071)
  - Do: `arena report cv` prints days live, resolved forecasts and headline scores with
    intervals from the ledger only.
  - Done when: a test shows it refuses to print a comparison labelled "too early to tell"
    as a win.
- [x] T102 · Methods and limitations (deps: T072)
  - Do: complete `docs/METHODS.md` and the Methods page, including every known limitation.
  - Done when: each principle of section 2 is explained with where it is enforced in code.
- [x] T103 · Demo outline (deps: T100)
  - Do: `docs/DEMO.md`: a 90-second screen-recording script for the human to record.
  - Done when: the file exists.
- [x] T104 · Final audit (deps: T100, T101, T102, T103, T085, T075, T069, T058, T047, T036)
  - Do: run verify on the real ledger, the full check suite and the link check; confirm
    every explainer exists; summarise state, open risks and suggested next steps in
    `docs/project/PROGRESS.md`.
  - Done when: all of the above pass and the summary is written.

## Phase 10 - Portfolio roadmap (owner approved 2026-11-13, docs/ROADMAP.md)

Owner decisions: self-hosted JavaScript allowed; measured ML/LLM challengers; recruiter,
German and dashboard pages; players' leaderboard. Zero extra cost; nothing is listed on the
site that CI does not run (I5). Heavy extras use optional requirement files and their own
CI jobs; core `make check` stays offline and fast.

- [x] T110 · Official-start gate (deps: T035)
  - 2026-11-19: the roadmap models and timing changes are live (ML since 2026-11-16, evening questions, LLMs, four domains), so the not-before date can be set; see H24.
  - Do: `ARENA_OFFICIAL_START_NOT_BEFORE` (date); the official start is the later of the
    5-clean-days rule and this date. Owner: not before Phases 1-2 and T160 are live.
  - Done when: tests show the gate delays the start and never advances it.
- [x] T111 · Multi-candidate weekly promotion (deps: T056)
  - Do: several candidate trainers per domain in `ops/weekly.py`; all scored on the same
    window; best promoted only if not worse than the champion; summary lists every
    candidate; Experiments shows the champion/challenger table.
  - Done when: tests cover two candidates, a worse challenger and the summary table.
- [x] T112 · LightGBM + Optuna + SHAP challengers (deps: T111)
  - Do: LightGBM quantile (power) and classifier (attention) on the existing features;
    Optuna study (seeded, time-series CV with gap); SHAP TreeExplainer summary next to
    permutation importance; backtest report and model card.
  - Done when: unit tests on tiny data pass in the ml CI job; a backtest card is committed.
- [x] T113 · PyTorch quantile network challenger (deps: T111)
  - Do: small MLP with pinball loss for power (CPU wheel, seeded); weekly candidate;
    backtest card published whatever the result.
  - Done when: deterministic unit test passes in the ml CI job; card committed.
- [x] T114 · Statistical and foundation-model benchmarks (deps: T111)
  - Do: statsmodels ETS/SARIMAX and a tiny pretrained time-series model (zero-shot, CPU,
    weights cached) as power benchmarks in the backtest table.
  - Done when: both appear in a committed backtest report with intervals.
- [x] T115 · Conformal prediction intervals (deps: T045m)
  - Do: conformalized quantile regression (rolling split-conformal) for power quantiles;
    coverage before/after in the weekly summary and on Experiments.
  - Done when: a test shows empirical coverage reaches the target on synthetic data.
- [x] T117 · Power analysis for the hypotheses (deps: T045f)
  - Do: from daily paired Brier differences, days needed to detect a given gap at 80%
    power; shown on Findings.
  - Done when: tests check the formula against a hand calculation.
- [x] T118 · Test quality: property tests, coverage, schemas (deps: T001)
  - Do: Hypothesis tests for canonical JSON, hash chain and scoring bounds; pytest-cov
    figure in the CI job summary; schema checks on source responses.
  - Done when: the new tests pass and CI prints coverage.
- [x] T120 · RAG tool: similar past questions (deps: T067)
  - Do: local ONNX embeddings (fastembed), vector search over questions resolved before
    asof (I3); agent tool `similar_past_questions`; prompt version v2.
  - Done when: a leakage test proves unresolved or later questions are never returned.
- [x] T121 · LangGraph agent forecaster (deps: T120)
  - Do: `agent_graph` (plan, retrieve, tools, critique, answer) via langchain-anthropic,
    behind the existing budget guard; 1 question per domain per day.
  - Done when: FakeLLM-scripted graph tests pass; caps hold in a test.
- [x] T122a · Open-source local LLM forecaster: code (deps: T063)
  - Do: `llm_local`: small quantized model via llama-cpp-python on the runner CPU, same
    contract as `llm_context`, time limit, skips on timeout. No API cost.
  - Done when: tests with a fake backend pass; a real local run gives a valid forecast.
- [x] T122b · llm_local live check (deps: T122a)
  - Do: check the first morning run with llm_local (split from T122: today's lock had
    passed when T122a was ready, so no dispatch could record forecasts).
  - Done when: the morning run of 2026-11-14 (or a dry-run dispatch before its lock)
    records llm_local forecasts or skips with a stated reason.
- [x] T123 · LLM tracing and observability page (deps: T067)
  - Do: spans per LLM call (prompt version, model, tokens, latency, tools, repair) in
    `agent_traces/`; trace panel on question pages; LLM page with usage and est. cost.
  - Done when: tests cover span writing and the page with FakeLLM data.
- [x] T124 · LLM evaluation harness (deps: T123)
  - Do: `arena eval run` on a frozen golden set; prompt A/B; Brier, calibration, JSON
    validity, repair rate, cost; FakeLLM gate in CI; real runs by manual dispatch only.
  - Done when: CI gate passes; results page labelled evaluation (I4).
- [x] T125 · MCP server over the benchmark (deps: T045i)
  - Do: `arena mcp` (stdio, official SDK): list_questions, get_question, leaderboard,
    read-only SQL.
  - Done when: an SDK client test calls every tool; README documents it.
- [x] T130 · "Can you beat the AI?" game (deps: T045f)
  - Do: `play.html` + Home teaser; `data/game.json`; self-hosted `static/app.js`; CSP;
    session score in memory only.
  - Done when: Playwright test plays one round; works as a page without JS.
- [x] T131 · Question page: data chart, trace, neighbours (deps: T130)
  - Do: series chart from the morning snapshot with threshold and outcome; previous/next.
  - Done when: tests cover the chart for each domain with fixtures.
- [x] T132 · Forecaster profile pages (deps: T130)
  - Done when: one page per forecaster with history, calibration, best/worst calls.
- [x] T133 · Topic pages (deps: T130)
  - Done when: one page per domain with source, licence, board and race.
- [x] T134 · Leaderboard heatmap, head-to-head, sortable tables (deps: T130)
  - Done when: tests cover the matrices; a11y stays clean.
- [x] T135 · Backtests page (deps: T130)
  - Do: render committed model cards under a permanent BACKTEST banner (I4).
  - Done when: page exists and every number comes from the cards.
- [x] T136 · Experiments upgrade (deps: T111, T115)
  - Done when: champion/challenger, conformal and importance views render from summaries.
- [x] T137 · Home and global polish (deps: T130)
  - Do: lock countdown, archive search, theme toggle (no storage), og:image, sticky nav.
  - Done when: Playwright check passes with and without JS.
- [x] T138 · Methods, Guide, Data depth and notebook (deps: T130)
  - Do: worked scoring example, verification walkthrough, data dictionary,
    `notebooks/explore.ipynb` executed in CI on the e2e export.
  - Done when: the notebook runs in CI.
- [x] T139 · Static JSON API (deps: T130)
  - Done when: `api/v1/*.json` and a schema page are built and tested.
- [x] T140 · For recruiters page (deps: T112, T113, T121, T125, T150, T152)
  - Do: 60-second summary, measured results, requirement-to-proof table, print layout;
    personal lines from `site_content/recruiters.md` (FILL IN guard).
  - Done when: every technology named links to code CI runs.
- [x] T141 · German summary page and README section (deps: T140)
  - Done when: `de.html` (lang="de") and the README section exist; H17 asks for proofreading.
- [x] T142 · README overhaul (deps: T140)
  - Done when: badges, screenshots, generated results, skills list, Docker quickstart.
- [x] T143 · Streamlit dashboard (deps: T045i)
  - Done when: `apps/dashboard` passes an AppTest smoke test in CI; linked only if
    `ARENA_DASHBOARD_URL` is set (H19).
- [x] T150 · FastAPI service and Docker compose (deps: T045i)
  - Done when: TestClient tests pass; the Docker image serves the API in CI.
- [x] T151 · Kubernetes manifests validated on kind in CI (deps: T150)
  - Done when: a CI job applies `deploy/k8s/` to kind and smoke-tests the API.
- [x] T152 · dbt models over the open data (deps: T045i)
  - Done when: `dbt build` (dbt-duckdb) with tests passes in CI; Data page reads marts.
- [x] T153 · Airflow DAG mirror of the schedule (deps: T030)
  - Done when: a CI job imports the DAG with DagBag without errors.
- [x] T160 · Questions published the evening before (deps: T032)
  - Do: generation at about 18:00 UTC on B-1; machine forecasts still in the morning;
    changed templates get template_version 2; before the official start.
  - Done when: e2e test covers the new timing; lock unchanged.
- [x] T161 · Player intake (deps: T160, T091)
  - Do: per-player forecasts under random ids from the form CSV; pre-lock run; rules.
  - Done when: tests cover late, duplicate and invalid rows.
- [ ] T162 · Players' leaderboard and Play page (live) (deps: T161; needs: H15)
  - Done when: a real pre-lock run ingests player rows, or WAIT.
- [x] T170 · Interview kit (deps: T140)
  - Do: `docs/interview/`: pitch (EN/DE), system design walkthrough, 40 Q&A, STAR
    stories, CV bullets from `arena report cv`.
  - Done when: the files exist and every number is from the ledger or a card.
- [x] T171 · Honesty audit of the portfolio (deps: T140, T141, T142, T170)
  - Do: every technology named on stack, recruiters, de and README is imported by code
    CI runs; fix or remove anything that is not.
  - Done when: the audit list is in `docs/project/PROGRESS.md` with no open item.

## Phase 11 - First impression and reliability (owner approved 2026-11-13)

Source: the review plan of 2026-11-13 (scheduled jobs start hours late; repo and site
first screens; honest authorship line). Order: A, then B1/B2/C1-C5, then the rest.

- [x] T180 · Schedule hardening: due-gate and frequent crons (deps: T160)
  - Do: `arena schedule due --job <job>` (pure function of clock and ledger: due / too
    early / already done); every scheduled workflow runs it first and skips the rest when
    not due; morning hourly 00:15-08:15 UTC, evening hourly 16:00-23:00, resolve every
    3 h, players only 08:30 to the lock; SPEC 4, Status note, Airflow mirror, DECISIONS.
  - Done when: unit tests cover each job at each hour and ledger state; a dry-run dispatch
    of each workflow passes; a later day's batch is sealed before 09:30 with no manual run.
- [x] T181 · Live proof of the 2026-11-13 fixes (deps: T180, T122b)
  - Do: from the ledger: `agent` answers (no `error` skips), `agent_graph` and
    `llm_local` forecasts or reasoned skips, evening questions are v2, morning added none.
  - Done when: the findings are in docs/project/PROGRESS.md (fix and record any failure first).
- [x] T182 · Live-site smoke check (deps: T180)
  - Do: `make smoke-site` (Playwright: key pages load, no console errors, site built
    under 26 h ago); run it as a step after deploy in `resolve.yml`.
  - Done when: the step is green on a real resolve run.
- [x] T183 · Clean repository root (deps: T171)
  - Do: requirements files to `requirements/`; TASKS, PROGRESS, HUMAN_TODO, DECISIONS,
    KICKOFF_PROMPTS, START_HERE to `docs/project/` (update AGENTS.md, CLAUDE.md text
    references, `scripts/status.py`, Makefile, workflows, Dockerfile, tests).
  - Done when: root shows code and README first; `make check`, CI and a dry-run of each
    scheduled workflow pass.
- [x] T184 · README first screen (deps: T183)
  - Do: pitch, live-site and 60-second-tour links, one image, five generated "what this
    shows" bullets, Mermaid architecture, generated tech row; detail tables in
    `<details>`; status paragraph replaced by a link.
  - Done when: `scripts/readme_sections.py --check` passes; the first screen on GitHub
    shows pitch, picture and stack.
- [x] T185 · Site header and rehearsal notice (deps: T137)
  - Do: six primary links plus a "More" disclosure with every other page (including
    Backtests, Experiments, LLM evals, LLM observability, Data and API); rehearsal band
    becomes a pill; one header row on desktop, logo plus menu on phones.
  - Done when: `make a11y` passes with and without JavaScript; phone screenshot shows the
    headline on the first screen.
- [x] T186 · Home hero and recruiter page (deps: T185)
  - Do: remove "joining soon"; BACKTEST card with the one-year electricity result from the
    model card; tech row; optional owner byline from `site_content/recruiters.md`;
    recruiter page with an honest authorship line and "five things worth 30 seconds".
  - Done when: tests check the backtest card values against `docs/models/power.md` and
    that "built end to end by one person" is gone; screenshots reviewed.
- [x] T187 · Code tour and entry-file refactor (deps: T183)
  - Do: `docs/CODE_TOUR.md`; split `site/build.py` into page modules and `cli.py` into a
    `cli/` package; remove `# fmt: skip` and let ruff format the code (separate commit).
  - Done when: tests pass and the offline site build is byte-identical before and after.
- [x] T188 · Coverage floor and badges (deps: T187)
  - Done when: CI fails under the current coverage; README shows coverage and test count.
- [x] T192 · Schedule delay on the Status page (deps: T180)
  - Do: record the scheduled time and the start time of each real run (manifest) and show
    the median delay per job on the Status page.
  - Done when: a unit test covers the delay computation; the Status page shows it.
- [x] T189 · Empty states and home details (deps: T186)
  - Do: Experiments and LLM pages show labelled backtest or evaluation results until live
    data exists; stronger home stat; "agent trace of the day" card; share preview check.
  - Done when: no page shows a bare "nothing yet"; a11y passes.
- [x] T190 · Structured outputs and prompt caching (deps: T124)
  - Do: `output_config.format` for the Claude forecasters as a new contract version,
    compared with parse-and-repair in the eval harness; cache the shared system prompt and
    show cache hits on the LLM observability page.
  - Done when: an eval result file compares both contracts; cache hits appear in traces.
- [x] T191 · Polars notebook section and OpenTelemetry export (deps: T138, T123)
  - Done when: the notebook runs in CI with a Polars section; spans export as OTLP JSON
    validated by a test; the stack page names both only after that.


## Audit repair (owner request 2026-11-15)

- [x] T193a · Live ML wiring and safe weekly evaluation (handoff F1/F2; completes code for T057)
  - Done when: production factory always includes ML, artifact/runtime failures are explicit
    per-domain skips, every promotable family survives fresh-process inference, and invalid
    candidates cannot score or remove healthy comparisons. T057 still requires a real batch.
- [x] T193b · Durable workflow evidence, coverage health, midnight safety and provenance (F3/F8/F9)
  - Done when: setup/deployment failures and missing evidence cannot count as a clean day;
    evening health persists; roster checks catch absent ML; midnight and executed-SHA tests pass.
- [x] T193c · Registered comparison coverage and public scoring consistency (F4/F5/F6)
  - Done when: missing members cannot shrink the headline group; hypotheses require sufficient
    evidence; canonical/SQL/API/Parquet eligibility agrees for ordinary, void and revised outcomes.
- [x] T193d · Durable conservative LLM accounting (F7)
  - Done when: refusals, unknown usage and retry attempts consume allowance; cache/reservation
    fields survive manifest restoration; mocked provider and restart regression tests pass.
- [x] T193e · Integrate and verify audit repairs live (deps: T193a, T193b, T193c, T193d)
  - Verified 2026-11-19: batches 2026-11-16 to 2026-11-19 have complete ML coverage, health passes, ledger verify passes.
  - CI/stable, live observer and Pages deploy/smoke verified on 2026-11-15; see AUDIT_REPAIR_VALIDATION.md. Only next-batch ML evidence remains.
  - Done when: make check/site-e2e and CI pass; stable uses the verified code; live registry
    publication and the next actual pre-lock ML batch are verified with immutable run references.


## Phase 12 - Audit 2026-11-19 (plan: docs/project/AUDIT_2026-11-19.md)

- [x] T200 · Official-start wording names the not-before rule; Status lists clean days (F2)
  - Done when: one shared macro is used by findings, leaderboard, guide and the header tooltip;
    Status lists each day as clean or not with its first reason; unit test covers no/past/future not-before. `official.py` logic is unchanged.
- [x] T201 · Home standings show the question and day counts (F3) (deps: T200)
  - Done when: the home standings card renders "N questions · D days" from the board; a test asserts it.
- [x] T202 · No unfinished placeholder text on public pages (F5) (deps: T201)
  - Done when: a test finds no "owner confirmation" or "[FILL IN" in any built page; recruiter page uses a neutral authorship line.
- [x] T203 · Leaderboard overflow fixed; page-width check in the a11y run (F4) (deps: T202)
  - Done when: every built page has scrollWidth <= innerWidth at 390 and 1366 px, checked by the a11y script.
- [x] T204 · Dispatch-only scheduling documented; H20 steps exact (F1) (deps: T203)
  - Done when: RUNBOOK and H20 give the exact external-scheduler steps; a test shows a manual morning dispatch after the seal is a no-op.
- [x] T205 · Players feature states when it runs manually only (F1) (deps: T204)
  - Done when: Play and Status say intake is manual until H15 and H20, computed from config and the last players run.
- [x] T206 · API leaderboard has a `common` block equal to the home board (F7) (deps: T205)
  - Done when: `api/v1/leaderboard.json` has common {questions, days, label, rows}; a test asserts equality with the home board.
- [x] T210 · Recruiter first screen (P1) (deps: T202)
  - Done when: kicker, H1, generated result line, primary and secondary buttons visible at 1366x768 and 390x844; missing H16 fields are omitted, tested.
- [x] T211 · Recruiter role-chooser cards with deep links (P2) (deps: T210)
  - Done when: three cards, two links each; a test checks every link resolves.
- [x] T212 · README opening (P3) (deps: T211)
  - Done when: `scripts/readme_sections.py --check` passes; first 15 lines hold result, caveat and live status; stack inside a details block.
- [x] T213 · README screenshot from a real-ledger build (P4) (deps: T212)
  - Done when: `scripts/screenshots.py LEDGER_DIR` regenerates docs/img/home.png with a dated caption.
- [x] T214 · Social preview image and og/twitter meta (P5) (deps: T213)
  - Done when: the build ships a 1200x630 og.png (already present from T139) and a test checks the og/twitter meta and the image size; upload to GitHub (Social preview) is owner item H18.
- [x] T220 · Backtest slice table (C1) (deps: T214)
  - Done when: Brier by template, month, holiday and negative-price days with day-block intervals, unit-tested; generated statement of where persistence wins.
- [x] T221 · Methods note on a base rate scoring above 0.25 early (C4) (deps: T220)
  - Done when: Methods has one sentence, and a test pins it.
- [x] T222a · Check whether SMARD forecasts exist before the lock (C2 premise) (deps: T221)
  - Done when: SMARD terms and the forecast series ids are in SOURCES with today's date, and the
    evidence on when day-ahead generation forecasts appear is in DECISIONS. Result 2026-11-19:
    the forecasts for D+1 were not yet published at 16:06 UTC on D, so they cannot be a feature
    at the 09:30 UTC lock; building the archive as first specified would store nothing useful.
- [x] T222b · Done 2026-12-03 (132 probe observations 2026-11-21 to 2026-12-03: D+1 forecasts are created at about 17:06 UTC, after the lock every day; the renewables idea is closed, see DECISIONS) · Measure when SMARD forecasts for D+1 appear (C2, corrected) (deps: T222a)
  - 2026-11-19: `arena data smard-forecasts` (T222b probe, measurement only) runs after the morning and evening jobs and writes one line per series (when SMARD rewrote its newest chunk, last hour with a value, whether tomorrow is covered) to the run summary. Second manual observation: on 2026-11-19 the PV forecast for 2026-11-20 had been published at 17:16 UTC, after the 09:30 UTC lock, as on 2026-11-18 (17:06 UTC). Read the summaries after 7 days and decide in DECISIONS.
  - Do: a small read-only job step (morning, evening and resolve runs) records, per forecast series
    (ids 123, 3791, 125), the chunk's `created` time and the last non-null hour, as a run-manifest
    count or warning; no model change and no new ledger family.
  - Done when: after 7 days the manifests show the publication time of D+1 forecasts relative to
    the 09:30 UTC lock. If it is after the lock every day, close the renewables idea in DECISIONS;
    if before, design the vintage archive (new ledger family needs owner review) then.
- [x] T223a · LLM ablation: plain vs context on the frozen golden set (C3, part 1) (deps: T222a)
  - Done when: the Evals page shows both variants side by side (Brier, tokens, cost, first-try JSON
    validity) labelled as evaluation, not live. Existing since T124/T190 (12 questions). A 24-question
    run on 2026-11-19 (run 44586958389) hit its own 60,000-token cap: `llm_plain` answered all of its
    items, `llm_context` was cut off by `budget_exhausted` skips at 58,104 tokens, so that run is not
    committed as a comparison (an unequal item set would be misleading).
- [x] T223b · LLM ablation: agent variants (C3, part 2) (deps: T223a)
  - Done 2026-11-19 (owner decision H23): run 44611596780 on `main`, 12 golden questions, plain, context and
    agent (series and base-rate tools only; no news, Wikipedia or ML peer in a replay), 200,000-token cap,
    no skips. Brier: plain 0.2255, context 0.1923, agent 0.2056 (same-items base rate 0.2380). No
    difference is supported (all paired intervals include zero); agent minus context is -0.0133 [-0.0443,
    +0.0180] in the other direction (context slightly better). Cost about 1.8 US cents in total.
    Evaluation, not live. Result: `evals/results/eval-20261119T204603.json`.
- [x] T224 · 90-second EN/DE walkthrough draft (P6) (deps: T223a)
  - Done when: docs/interview/pitch.md has a 90-second EN and DE walkthrough with no figures (the interview-kit test passes); the owner rehearses it (human).

## Phase 13 - Website usability (owner request 2026-11-19: "make the website user-friendly")

- [x] T230 · Usability pass on the site (deps: T214)
  - Done 2026-11-19: race chart redesigned (phone layout, three coloured lines, sorted legend, shown from 7 days);
    home page diet (six answered cards, resolved questions first; 10,745 to 5,104 px on a laptop, 24,035 to
    10,347 px on a phone); leaderboard (standings and one table first, the rest in disclosures; 8,054 to 2,770 px);
    Status without internal jargon or run-id walls and with the real schedule; questions archive with folded days
    and a state filter (26,012 to about 12,000 px on a phone); phone header with one Menu button; chart text at
    least 11 px as rendered, checked in the browser tests; table of contents on the long reference pages.
- [x] T231 · Usability pass, second part (deps: T230)
  - Done 2026-11-20: a one-line glossary (Brier score, base rate, "too early to tell") linked from the hero; folding the
    long reference pages (methods, backtests, experiments, tech stack) into sections on phones; "answer due" instead
    of the "open" pill on question cards ("answer due Sat 21 Nov"). Folding is script-driven (open without JavaScript).
  - Done when: the three items are in and page heights on a phone for those four pages are under 10,000 px.

- [x] T232 · Visual polish of the plain-looking pages (deps: T231)
  - Done 2026-11-20 (owner: "pages look very basic"): contents list as chips (no default blue underlines, equal
    columns, shorter labels, headings unchanged); Backtests: duplicate link list removed, banner as a callout, model
    cards with at-a-glance chips copied from the card, readable paragraph spacing; evals table no longer breaks the
    version string per character; spacing between stacked cards on Status and text pages.
  - Done when: `make check` and `make a11y` pass; before/after screenshots of the pages reviewed at 1366 and 390 px.
- [x] T233 · Site-wide layout and spacing system (deps: T232)
  - Done 2026-11-20 (owner: "formatting and layout is not there"): one vertical rhythm for every page (zero-specificity flow
    layer with a spacing scale), one callout and accent-card look, thinner links with no underline in link lists, paired cards
    in a `.duo` row (home agent card and play teaser, recruiters), calibration panel, sticky variant column on eval tables,
    long contents labels cut in the list only; `tools/a11y/layout.js` (in `make a11y`) fails on glued boxes, boxed elements
    outside the column and an off-centre column, on every page at 1366 and 390 px.
  - Done when: layout audit and `make check a11y` pass; every page type reviewed by eye at both widths.
- [x] T234 · Full sweep of every page (deps: T233)
  - Done 2026-11-21 (owner: "check all web pages again"): all 24 page types screenshotted at 1366, 1024 and 390 px from a fresh
    ledger clone and reviewed by eye. Fixed: Status job-start table now a full-width card; mixed-height card grids top-aligned;
    dates, counts and file names no longer break mid-token in tables (`typography.nowrap_dates`, `table code`); a scroll-edge
    shadow on every wide table; forest-plot names wrap on two lines on phones instead of being cut; Topics and Forecasters
    index as cards; "1 kind" plural; sort buttons, summaries and sliders at least 24 px tall; forecaster names in question
    bars wrap instead of being clipped; equal-height paired cards with the button at the bottom.
  - `tools/a11y/layout.js` now also fails on clipped text, tiny text, small tap targets, empty space in cards, heading order,
    duplicate ids, missing lang/title/description, empty links, broken images and console errors, at 1366, 1024 and 390 px.
  - Not changed (by design): the 404 page loads its CSS from the live site (`<base href>`), so it looks unstyled when opened from a
    file; the German page keeps English navigation until H17 (proofreading).
  - Done when: `make check` and `make a11y` pass and the audit is clean on the fixture and the real-ledger build.
- [x] T235 · Recheck of the live build (deps: T234)
  - Done 2026-11-21: the live site cannot be opened from the sandbox (proxy 403), so the live commit was rebuilt from a fresh ledger
    clone and audited at three widths (layout audit PASS, axe 0 serious) and by eye. Real defects found and fixed: the question-page
    line chart had a 5 px text size on phones (now a phone layout), and the Brier numbers dropped under the bars on phones. The
    audit tools now open percent-encoded file names (real ledgers have them) and skip the file-opened 404; the chart-text check also
    covers a question page.

## Phase 14 - Experiments lab (owner request 2026-11-21; design in docs/project/LAB_PLAN.md)

- [x] T240 · Lab charter: SPEC section 17, DECISIONS, LAB_BUDGET, owner items H26 to H30 (deps: T235)
  - Done 2026-11-21: docs in the experiments-lab PR; `status.py` lists Phase 14.
- [x] T241 · Lab dataset builder `arena lab dataset build` and data card (deps: T240)
  - Done 2026-11-21: power splits train 6,000 (seeded subsample of the replay), val 552, test_oct 186, test_nov 90, gzipped in
    `lab/data/forecast-sft/` (0.8 MB, so the Colab notebook needs no upload); hashes in `manifest.json`; unit tests incl. leakage.
- [x] T242 · Lab result schema and `lab.html` skeleton with the EVALUATION banner (deps: T240)
  - Done 2026-11-21: `LabResult`, `lab.html` (EVALUATION banner, planned list, empty state), nav entry, budget rule in `make check`.
- [x] T243 · Pre-registration `lab/prereg/qlora-forecast.md` and frozen test sets (deps: T241)
  - Done 2026-11-21: prereg committed with split hashes; test sets frozen in `lab/data/` and as golden files `evals/golden/power-2026-10.jsonl`, `power-2026-11a.jsonl`.
- [x] T244 · QLoRA training code and the Colab notebook (deps: T243)
  - Done 2026-11-21: `arena.lab.finetune` (format, train, score, run) unit-tested on CPU with a tiny random Qwen2 model; notebook
    `notebooks/lab/qlora_qwen_forecast.ipynb` runs QLoRA 1.5B and the LoRA 0.5B ablation and scores val and both test sets on the GPU.
- [x] T245 · Owner runs the Colab notebook and uploads the release assets (deps: T244; needs: H26, H28)
  - Done 2026-11-22: release `lab-qlora-r1`; pin file `lab/artefacts/llm_local_ft.json` (GGUF SHA-256 verified against the release digest).
- [x] T246 · Evaluate the fine-tuned model (deps: T245, T242)
  - Done 2026-11-22 without a new workflow: the Colab score files already hold per-question probabilities of all four variants, so `arena lab ft-eval` pairs them with the base rate and the `ml` backtest on identical items (`evals/results/lab-qlora-r1.json`, card `docs/lab/qlora-r1.md`). GGUF parity on 31 rows missed the pre-registered limit (Brier +0.0123 against < 0.005); a full GGUF run and a GGUF-specific calibration are open (H32 options).
- [x] T246b · Calibrate the GGUF on its own validation margins: dispatch `lab-eval.yml` from main after the merge of its PR, merge the four shard logs with `arena lab ft-calibrate`, pin the new Platt map in a small PR (deps: T246; owner chose option (b) of H32 on 2026-11-22)
  - Done 2026-11-22: `lab-eval` run 45011720244 (4 shards, ~1.0-2.0 h each); Platt refitted on the GGUF's 552 validation margins only: (0.5903, 0.1730), pinned in `lab/artefacts/llm_local_ft.json` (new version string). On 276 test questions the GGUF scores Brier 0.2474 (Colab 4-bit adapter 0.2378, untuned base 0.2486, base rate 0.2182, `ml` 0.1663): H-FT3 not met (loss +0.0076 vs 0.005), no measurable gain over the untuned model.
- [x] T247 · Distillation from Claude (deps: T246; needs: H27)
  - Code and pre-registration done 2026-11-22 (owner approval H27): `lab/prereg/distill.md`, `arena lab distill-labels`, `lab-distill-labels.yml`, `src/arena/lab/distill.py`, tests with a fake teacher. Open: the paid run after the merge (labels committed as `lab/data/distill-labels-v1.json`), then the student's soft-label training on the owner's Colab (a later H item) and the evaluation.
  - Student training code added 2026-11-22: `Spec.soft_labels` in `lab/finetune/run.py` (trains only the labelled rows, binary cross-entropy against the teacher probability), notebook `notebooks/lab/distill_qwen_forecast.ipynb`, tests on a tiny model. Owner step: H39 (after the labels are committed).
  - Label run 1 done 2026-11-22 (run 45071238970, US$0.4117): 773 of 1,200 labelled before the run's own 2.2M token cap stopped it (average 2.8k tokens per question, my estimate was too low); 1 answer failed the format. The labelled rows are the first 774 of the id-sorted sample, i.e. four templates (`lab/data/distill-run1-probs.json`, hash of the sample checked). Fix: `--start` and `distill-merge`, cap 3.6M. Open: run 2 with `start=774` (about US$0.23, after this PR is merged), then `arena lab distill-merge` to write `lab/data/distill-labels-v1.json` with all templates, then H39.
  - Label run 2 done 2026-11-22 (run 45079870076, US$0.2289, rows 774 to 1,199): 425 labelled, 1 parse error; merged with run 1 by `arena lab distill-merge` into `lab/data/distill-labels-v1.json` (1,198 of 1,200 rows, total US$0.6406). Open: the owner's Colab run (H39), then evaluation of the student.
  - Done 2026-11-23 (release `lab-distill-r1`, hashes verified): student Brier 0.2365 on the 276 test questions; teacher (Claude `llm_context`) 0.1802; hard-label QLoRA 0.2378; untuned 0.2486; base rate 0.2182; `ml` 0.1663. `evals/results/lab-distill-r1.json`, `docs/lab/distill-r1.md`.
- [x] T248 · Adapter registry and lineage (deps: T246)
  - Done 2026-11-22: `src/arena/lab/lineage.py` + `arena lab lineage` write `docs/lab/runs/qlora-r1.json` (base revision, dataset and pre-registration hashes, Colab code commit and packages, adapter, GGUF and llama.cpp commit, both Platt maps in order); a unit test fails if the pin file, the lineage record and the evaluation result disagree.
- [x] T249 · Shadow run of the fine-tuned model (deps: T246)
  - SUPERSEDED 2026-11-21 by Phase 15: the fine-tuned model runs live as `llm_local_ft` (T271); no shadow tree is built.
- [x] T250 · Cost routing and cascades (deps: T246; needs: H31)
  - Code and pre-registration done 2026-11-22 (owner approval H31): `lab/prereg/routing.md` (primary rule fixed before the answers), `arena lab routing-score|routing`, `lab-routing.yml`, GGUF margins committed. Open: the paid run after the merge, then `arena lab routing`, card and result file.
  - Needs a paid-tier probability on every test item: Claude `llm_context` on the two frozen test sets (276 questions, about US$0.15 at the
    recorded cost per call) through the existing `llm-eval.yml`; the stored eval rows cover only 24 of the 186 October items, too few.
  - Done when: Pareto curve (paid calls saved vs Brier), delta chosen on validation, card generated.
  - Run done 2026-11-22 (owner approval H31; run 45070266130, US$0.1457, 276/276 answered): primary rule (`pair`, delta 0.15, gamma 0.10) escalated 276 of 276 (the open fine-tuned model is never decisive), so it saves nothing and H-RT1 is not met; H-RT2 holds. Brier: Claude `llm_context` 0.1802, `ml` 0.1663, base rate 0.2182, open model 0.2474; Claude is clearly better than the base rate (-0.0379 [-0.059, -0.0158]) and not clearly worse than `ml` (+0.0139 [-0.0166, +0.0433]). Descriptive only (chosen after the fact): `ml_only` at delta 0.15 escalates 66 of 276 (avoids 76%) with Brier 0.1565, better than either arm alone; a proposal for a new pre-registered test on fresh days. Result `evals/results/lab-routing.json`, card `docs/lab/routing.md`.
- [x] T251 · Hybrid retrieval: BM25, RRF, optional cross-encoder rerank, retrieval eval (deps: T242)
  - Done 2026-11-21: `PastQuestions.search_hybrid` (live agent unchanged), frozen set `evals/golden/retrieval-v1.jsonl` (2,004 documents, 186
    graded queries), result `evals/results/lab-retrieval-hybrid.json`: nDCG@5 dense 0.373, BM25 0.339, hybrid 0.346, hybrid+rerank 0.556;
    BM25 has the best MRR (0.80). Card `docs/lab/retrieval-hybrid.md`.
- [x] T252a · Numeric grounding metric over stored rationales (deps: T242)
  - Done 2026-11-21: `lab/grounding.py`, result `lab-grounding.json` (share of quoted numbers not literally in the prompt per forecaster; the
    "derived arithmetic" class was dropped because it produced false matches by chance, noted in the module).
- [ ] T252b · LLM-as-judge with calibration (deps: T252a; needs: H27, H29)
  - Code done 2026-11-22 (owner approval H27): `lab/prereg/judge.md`, `src/arena/lab/judge.py` (rubric, parser, weighted kappa), `arena lab judge-sheet|judge-run|judge-eval`, `lab-judge.yml`, frozen `lab/judge/items.json` (100) and `lab/judge/label-sheet.csv` (30). Paid run done 2026-11-22 (run 45079867618, US$0.0364, 100 of 100 scored): `evals/results/lab-judge.json`, `docs/lab/judge.md`; the judge ranks `llm_local` clearly lowest on data use (1.4 of 5) and the Claude variants highest (3.1 to 3.4). Open: the owner's 30 labels (H29) for the agreement estimate; scores stay uncalibrated until then.
- [x] T253 · Guardrails and red-team suite (deps: T252a)
  - Done 2026-11-21: `llm/guards.py` (injection patterns EN/DE, markup, links, PII, length), 61 cases in `lab/redteam/cases.json`; 35 of 41
    attacks flagged, 6 expected evasions missed, 0 of 20 benign texts flagged; report-only (live agent unchanged).
- [x] T254 · Docs RAG assistant with citations (deps: T251)
  - Done 2026-11-21: extractive cited answers (`lab/docs_assistant.py`, `arena lab ask`), 26 hand-written questions, result and card; MCP tool not added.
- [x] T255a · GenAI-convention trace export (deps: T242)
  - Done: `llm/otlp.py` already writes `gen_ai.*` attributes (operation, provider, model, token usage, finish reasons, prompt version); nothing to add without a Phoenix check.
- [x] T255b · Phoenix smoke target and screenshot (deps: T255a) DROPPED by the owner 2026-11-24: tracing is already verified against Jaeger in CI (T295)
- [x] T256 · Calibration methods compared in the power backtest (deps: T242)
  - Done 2026-11-21: `lab/calibration_study.py`; walk-forward re-calibration of the `ml` backtest probabilities (1,470 scored questions): ECE 0.070
    (identity) to 0.055 (Platt, beta), Brier differences vs identity -0.0015 [-0.0034, +0.0005] (Platt), all intervals include zero: no live change.
- [x] T257 · Conformal prediction coverage study (deps: T242)
  - Done 2026-11-21: `lab/conformal_study.py`; 7 months (Apr-Oct 2026), 214 days: the 80% band covers 71.0% raw and 79.4% after the CQR margin for the daily mean (target 80%); the 90% band 80.4% raw and 92.5% after. Not a live change.
- [x] T258 · Global LightGBM power model against the per-statistic champion (deps: T242)
  - Done 2026-11-21: `docs/models/power-global.md`; over 365 days the global model scores Brier 0.2079 against 0.1930 for the champion (difference +0.0149 [+0.0097, +0.0198]): worse, so it stays a weekly challenger and is not expected to be promoted. Honest negative result.
- [x] T259 · Time-series foundation models, zero-shot, in the power benchmark (deps: T242)
  - Done 2026-11-21: Chronos-2 added (`ts_chronos2`, revision pinned); 365-day backtest Brier 0.2073 vs Chronos-Bolt 0.2142, persistence 0.2205, champion 0.1930 (Chronos-2 - ml +0.0143 [+0.0045, +0.0235]). TimesFM not tried (licence and CPU feasibility unchecked).
- [x] T260 · Per-forecast explanations in the backtest (deps: T242)
  - Done 2026-11-21: `lab/explanations.py` (occlusion of feature groups, top three effects), `arena lab explain`, card `docs/lab/explanations.md` with three replayed questions; effects are small (about 1 point) because the typical-value background is close to the actual input.
- [x] T261 · ONNX export and serving parity (deps: T242)
  - Done as T277 (2026-11-21): LightGBM families export to ONNX with parity 1e-4 and `POST /predict/power`; the HistGradientBoosting champion does not convert.
- [x] T262 · Data contracts and validation (deps: T241)
  - Done as T276a (2026-11-21): `ops/contracts.py`, informational health check and Status section.
- [x] T263 · Shadow period for weekly challengers (deps: T249)
  - SUPERSEDED 2026-11-21 by Phase 15: challengers enter the weekly rule as candidate families (T275); no shadow tree is built.
- [x] T264a · Explainer 06 and the recruiter role mapping (deps: T242)
  - Done 2026-11-21: `docs/explainers/06-experiments-lab.md` (ten interview questions); each role card links a lab page or code path.
- [x] T264b · Lab numbers in `docs/interview/numbers.md` and a generated README table (deps: T264a)
- [x] T265 · Final sweep and redeploy (deps: T264b)
  - Done 2026-11-23: `make check` with CI flags, badges check, README, interview numbers and profile README regenerate clean, `make a11y` passes, site rebuilt from a fresh clone of the ledger (link check PASS), redeploy by `resolve.yml` run 45143586866 (deploy and smoke test green).

## Phase 15 - The lab goes live (owner decision 2026-11-21; design in docs/project/LAB_PLAN.md, Part 2)

- [x] T270 · Governance for going live: SPEC 17 amended, information-set rows, DECISIONS, H32 (deps: T264a)
  - Done 2026-11-21: owner decisions recorded (fine-tuned model live whatever its backtest result; token cap 300,000; all lab techniques live).
- [x] T271 · `llm_local_ft`: the fine-tuned model as a live forecaster (deps: T270; needs: H26, H28, H32)
  - Code done 2026-11-21 (forecaster, pin file loader with hash-verified download, llama.cpp scorer, flag `ARENA_LLM_LOCAL_FT` default off,
    workflow cache step). Live from the first morning run after the merge: the workflow default is `1` (owner decision 2026-11-22, H32). A
    GGUF-calibrated map (T246b) will replace the Colab map as a new version.
- [x] T272 · Site and boards for the experimental forecasters (deps: T271)
  - Done 2026-11-21: names "(experimental)", colour slots 9 to 11, Methods information-set rows, health roster, Lab page section that lists
    the ones that have published; they are in no common group and not in the ensemble (tests).
- [x] T273 · `llm_router`: cascade forecaster over the other forecasts (deps: T271; needs: H31)
  - Closed 2026-11-22 without building the forecaster: its pre-registered build condition (H-RT1, at least 30% paid calls saved) was not met (see T250). A new pre-registration for the `ml_only` rule on fresh days is a proposal in DECISIONS, not a task.
  - Code done 2026-11-21 (`forecasters/router.py`, registered only when `lab/artefacts/llm_router.json` exists, tests); the thresholds delta and gamma are
    chosen on the validation days from the QLoRA scores and the paid test-set run (H31), then frozen.
- [x] T274 · `agent_hybrid`: the agent with hybrid retrieval and guards (deps: T270)
  - Done 2026-11-21 (code, flag `ARENA_AGENT_HYBRID` default off): `agent/hybrid.py`, guard hook in the toolbox (flags in the trace), hybrid
    similar-questions tool with the leakage rule, a missing reranker is a visible `model_missing` skip; launch in T279 after a dry-run measurement.
- [x] T275a · Weekly challenger: global LightGBM (family `power-glgbq`) (deps: T270)
  - Done 2026-11-21: `ml_power_global.py` (one LightGBM per level over all five statistics, statistic one-hot, standardised targets), `multi_fitter` hook in
    `ml_power.train`, weekly family `glgbm`, backtest challenger `ml_glgbm`; promotion only by the existing weekly rule.
- [x] T275b · Chronos-2 as a challenger (needs a lazily loaded pretrained artefact in the registry; the model weights are about 0.5 GB) (deps: T275a)
  - Closed 2026-11-21 without building: the backtest (T259) shows Chronos-2 worse than the champion with an interval that excludes zero; a 120M-parameter model in the lock-critical run is not justified. Reopen if a later backtest changes that.
- [x] T276a · Live monitoring: grounding table and data contracts on Status (deps: T270)
  - Done 2026-11-21: `lab/grounding.rationale_checks` feeds a 7-day table on Status; `ops/contracts.py` checks stored contexts (freshness, completeness,
    ranges), shown on Status and as an informational morning health check (never fails a run or a clean day). First real finding: a brand-new
    Wikipedia article had 5 days of views.
- [x] T276b · Experimental 80% conformal interval for electricity mean-price questions (deps: T270)
- [x] T277 · ONNX export and `/predict/power` parity in the deployed container (deps: T270)
  - Done 2026-11-21: LightGBM families only (the live HGB champion does not convert, see DECISIONS); parity 1e-4; Docker CI checks the route and runtime import.
- [x] T279 · Done 2026-12-03 (dry runs #77 and #78 for installs, models and the index build; the 2026-11-30 and later ledgers with every flag on: all experimental forecasters answered, tokens within the 1.5M cap, no `budget_exhausted` on a core forecaster, no `run_time_budget` skips, T418) · Launch checks: dry run of installs, model downloads and the index build (a dry run has no LLM client, so it cannot measure tokens; T398), then one live day per flag with the daily token and request headroom read from the ledger (deps: T271, T274)
  - First live measurement 2026-11-23 (morning run 2026-11-23-morning-1, code 8df51ee): `llm_local_ft` live, `agent_hybrid` still off. Open: the `agent_hybrid` launch check (one more flag, one day at a time). A dry run needs an unsealed batch day before the 09:30 UTC lock. The attempt on 2026-11-24 (run 45373645437, dispatched at 10:19 UTC after a late wake-up) could not measure anything: the batch was past its lock, the morning step refused in 23 seconds and the run failed on the missing-batch health check. The flag stays off; the next attempt must start before 09:30 UTC on a day whose morning batch is not yet sealed.
- [ ] T281a · Mac smoke run: MLX LoRA on 200 rows, measure memory, minutes and Brier; go/no-go against `lab/prereg/qlora-retrain.md` (deps: T246; needs: H33)
- [ ] T281b · `src/arena/lab/retrain.py` and `scripts/retrain_mac.sh`: monthly retrain, held-out comparison, promote-or-keep, asset upload, PR (deps: T281a) 2026-12-05: the rule is built and tested (`arena.lab.retrain`: due check, windows, promote-or-keep with a paired day-block interval; `test_retrain_rule.py`). Left for after the smoke run: the MLX training step, `scripts/retrain_mac.sh`, asset upload and the PR step (they cannot be tested here and the recipe depends on what T281a measures).
- [ ] T281c · Status shows the live model's training cut and months since retrain; HUMAN_TODO launchd steps (deps: T281b) Not built: the artefact `lab/artefacts/llm_local_ft.json` carries no training-cut field and adding one changes a pinned artefact (owner decision with the smoke run).
- [x] T282 · Rehearsal banner computed from the ledger: clean days so far and the owner's not-before date (deps: T270)
- [x] T283 · README for hiring managers: by-role guide, generated Experiments lab table, non-stale live status (deps: T270)
- [x] T284 · CI `check` job timeout 15 -> 25 minutes after a post-merge timeout (deps: T270)
## Phase 16 - Production skills (owner request 2026-11-22: vector DB, cloud as code, RL-style learning, unsupervised learning, observability, TypeScript, advanced LLM)
- [x] T290 · Governance for Phase 16: decisions, tasks, HUMAN_TODO items (deps: T284)
- [x] T291 · Vector database: Qdrant behind the past-question search, leakage filter in the store, parity and latency evaluation, CI server job (deps: T290)
  - Done 2026-11-22: `agent/vectorstore.py` (`QdrantIndex`, time filter inside the store), `arena lab vectordb` (143 queries: identical nDCG@5/MRR/precision to brute force, same top-5 set on 100% of queries), CI job `vectordb` with a Qdrant v1.20.2 service container. Not wired into the live agent (see DECISIONS).
- [x] T292 · AWS as code (Terraform, validated in CI, not deployed) and S3 export tested against an S3 emulator in CI (deps: T290)
  - Done 2026-11-22: `infra/aws/*.tf` (private S3 + CloudFront with origin access control, ECR, ECS Fargate behind an ALB, CloudWatch, least-privilege roles, monthly budget alarm), `arena site publish-s3` (`cloud/s3.py`: content types, cache headers, skip unchanged by MD5, prune, dry run) tested with boto3 against moto in CI job `cloud`, CI job `terraform` (`fmt -check`, `init -backend=false`, `validate`). Never applied: no AWS account (S2); the formatting of the HCL was not checked locally (H37).
- [x] T293 · `bandit_hedge`: online learning of which forecaster to trust (Hedge, Thompson variant in the replay study) (deps: T290)
  - Done 2026-11-22: `forecasters/bandit.py`, replay `lab/bandit_study.py`, `arena lab bandit`, card `docs/lab/bandit.md`; flag `ARENA_BANDIT` default off. Replay on the live record (131 questions, 5 days): the blend beats the equal-weight mean (-0.0257 [-0.0363, -0.0098]) but not `ml` alone (+0.0221 [-0.0011, +0.0407]).
- [x] T294 · Unsupervised learning: Isolation Forest data anomalies on Status, price-regime clustering as a backtest feature (deps: T290)
  - Done 2026-11-22: `ops/anomaly.py` (Status section, informational) and `lab/anomaly_study.py`: on injected faults the plain robust z-score beats the Isolation Forest on 28-day windows (spike 100% vs 57%, unit error 70% vs 29%) at 7.4% vs 4.1% false alarms; `lab/regimes.py`: k-means picks k=2 and the regime feature does not help (pinball -0.022 [-0.161, +0.107]). Both negative results are published.
- [x] T295 · Observability: Prometheus `/metrics` on the API, OTLP traces into Jaeger in CI (deps: T290)
  - Done 2026-11-22: `api/metrics.py` (per-app registry, route-template labels, ledger gauges, predict counter), `/metrics`; CI job `observability` runs `scripts/smoke_observability.sh` (Prometheus v3.16.0 scrapes the API, Jaeger 1.76.0 receives the OTLP spans of `scripts/otlp_sample.py`), docker and kubernetes jobs also check `/metrics`; `make smoke-observability`.
- [x] T296 · TypeScript: site scripts compiled with `tsc --strict`, compiled output checked in CI (deps: T290)
  - Done 2026-11-22: `site_ts/app.ts` (typed port of the 290-line `app.js`, `strict`, `noUnusedLocals`, no `any`), `tools/site-ts` (TypeScript 7.0.2, Apache-2.0), `make site-ts`; CI `a11y` job type-checks, recompiles and fails if the committed `app.js` differs; the existing browser tests (`make a11y`: game, sorting, theme, search, countdown, fold) pass on the compiled output.
- [x] T297 · Prompt optimisation offline on validation with the free local model (deps: T290)
  - Framework done 2026-11-22 (run pending): `lab/prereg/prompt-opt.md` (8 candidates, cross-fitted validation Brier, one test evaluation, hypotheses H-PO1/H-PO2), `src/arena/lab/prompt_opt.py`, `arena lab prompt-score|prompt-search|prompt-final`, manual workflow `lab-prompt-opt.yml` (phase search, then final with the winner; 4 CPU shards; US$0). First dispatch 2026-11-22 failed at once (`huggingface_hub` missing in the shard venv); fixed in the workflow (pinned `huggingface-hub==1.33.0`, same pin as rag.txt) and the run must wait for that fix to be on main, because workflows are dispatched from main only. After that merge: dispatch `search`, read the four `PO_SEARCH_SHARD_n=` log lines, run `arena lab prompt-search`, dispatch `final` with the winner, then `arena lab prompt-final` and `arena lab card`.
  - Run done 2026-11-22 (free CPU, `lab-prompt-opt.yml` runs 45054100456 and 45060503453): search winner `i3s0` (compare the threshold with the last seven daily values, no examples; cross-fitted validation Brier 0.2573 vs 0.2753 for the live prompt). Frozen test sets (276 questions): winner 0.2556 vs live prompt 0.2632 (difference -0.0076 [-0.0135, -0.0017], excludes zero, H-PO1 holds); both worse than the base rate 0.2182 (+0.0375, H-PO2 holds) and than `ml` 0.1663. Result `evals/results/lab-prompt-opt.json`, card `docs/lab/prompt-opt.md`. No live prompt changed (I8); adopting the winning prompt for `llm_local` would need an owner decision and a new version string.
- [x] T298 · Self-consistency (k=5) variant and the LLM-as-judge (paid, one owner OK each; needs H36, H29) (deps: T290; needs: H36)
  - Owner approved the paid runs (H36, 2026-11-22). After the merge: dispatch `llm-eval.yml` with `self_consistency=true`, `limit=24`, `max_tokens` about 500000.
  - Code done 2026-11-22: `forecasters/selfconsistency.py` (`llm_context_sc5`: five calls of the same prompt, mean probability, spread recorded, at least 3 usable answers or a skip), evaluation variant in `arena eval run` and a `self_consistency` input of `llm-eval.yml`; tests with FakeLLM. The paid run (about 5x the tokens of `llm_context`, so a few cents on 24 questions) waits for H36; the judge waits for H29.
  - Run done 2026-11-22 (owner approval H36; `llm-eval.yml` run 45071241581, 24 questions, US$0.0871): `llm_context` Brier 0.1937, self-consistency k=5 (`llm_context_sc5`) 0.1961, plain 0.3309. Self-consistency vs single call: -0.0024 [-0.0161, +0.0110] (no difference) at 5.2 times the cost (US$0.067 vs US$0.013); 2 of 120 samples were cut off at the token limit. Result `evals/results/eval-20261122T212735.json`. The judge half of T298 is T252b.
- [x] T299 · DPO preference tuning notebook for the owner's Colab run (deps: T290; needs: H35 to run)
  - Done 2026-11-22: `lab/prereg/dpo-forecast.md` (hypotheses written first), `dpo_loss` and reference margins in the training loop (CPU-tested on a tiny model), `Spec.dpo_beta`, `notebooks/lab/dpo_qwen_forecast.ipynb` (same data and budget as QLoRA, checked GGUF export). The run itself is the owner's step H35.
  - Run done 2026-11-22 (owner, Colab T4, 85 min): `evals/results/lab-dpo-r1.json`, card `docs/lab/dpo-r1.md` from `arena lab ft-eval --experiment dpo-r1`. Test Brier 0.2363 (276 questions) against 0.2378 QLoRA (difference -0.0015, interval [-0.0032, +0.0005], includes zero), 0.2486 untuned, 0.2182 base rate (DPO worse, interval excludes zero), 0.1663 `ml`. H-DPO1 and H-DPO2 hold; H-DPO3 (export loss) is not tested: the optional GGUF export cell failed on a notebook bug (`gc` not imported), fixed in the notebook. Not a live forecaster.
- [x] T300 · Showcase of Phase 16: skills rows, recruiter links, explainer 08, interview numbers (deps: T291, T292, T293, T294, T295, T296)
  - Done 2026-11-22: six new skills rows (shared by the README and the recruiters page), role links, `docs/explainers/08-production-skills.md`, README and interview numbers regenerated.
## Phase 17 - pandas and more topics (owner request 2026-11-22; EU and German rules)
- [x] T301 · pandas: DataFrame interface of `arena.analytics`, cross-check test, sklearn Pipeline on DataFrames (deps: T290)
  - Done 2026-11-22: `analytics/frames.py` (scored, leaderboard, calibration, wide and rolling views; a test proves the leaderboard frame equals `scoring.leaderboard`), `lab/stacking_study.py` (ColumnTransformer + LogisticRegression Pipeline on DataFrames, walk-forward, tested on synthetic data), `arena lab stacking`. pandas 2.3.3 was already pinned (ml.txt); it is now a direct, tested interface. The replay on the live record needs 5 test days: T301b.
- [x] T301b · Done 2026-12-03 (472 questions; stacking -0.0324 [-0.0490, -0.0192] against the equal-weight mean, -0.0018 [-0.0087, +0.0047] against `ml`; card docs/lab/stacking.md) · Run `arena lab stacking` on the live record and publish the card (deps: T301)
- [x] T302 · New topics: read terms and licences first (DWD pollen, UBA air quality, Autobahn API, Eurostat, Bundesbank), then add the domains that qualify as rehearsal-only (deps: T290)
  - Owner decision 2026-11-22: **no pollen topic**. DWD terms were read (CC BY 4.0, no registration) and are recorded in SOURCES; no other new topic is started. UBA, Autobahn, Eurostat and Bundesbank could not be read (hosts not on the network allowlist, H38) and are only considered if the owner names one.
- [x] T303 · Crypto domain live: forecasts of price thresholds only, no trading, not-advice notice, CoinGecko attribution (deps: T045d)
  - Done 2026-11-22: topic text states forecasting exercise, no recommendation, no trading; the footer on every page carries the "research project, not advice" notice and, when crypto questions exist, "Data provided by CoinGecko" (existing test); a topic added after the official start joins the overall boards only after 30 days (`settling_rule`, tests in `test_boards.py`).
- [x] T280 · Showcase and final sweep for the live lab (deps: T272, T274, T276a, T276b)
  - Done 2026-11-23: README lab table and Lab page list the real results (router not built, judge, distillation), recruiter skills rows, explainers 06, 09, 10, interview numbers and screenshot regenerated from the real ledger. `agent_hybrid` stays off until its own launch check (T279).

## Phase 18 - Ask the Arena (owner decision 2026-11-22: a free, browser-only chat over the published record, with tiers and document search)

- [x] T310 · Governance: SPEC 17 note, DECISIONS (why not a stock chatbot), this phase
  - Done 2026-11-22: a question like "price of Google stock on 24 Nov" is refused (MAR/BaFin duties, forecast-before-truth, no server or key); the chat only answers from published data.
- [x] T311 · Knowledge pack builder `src/arena/site/chatpack.py`, wired into `arena site build` (`chat/pack.json`, budget 1.5 MB) (deps: T310)
  - Done 2026-11-22: recent questions with every locked forecast and outcome, boards, document chunks; 396 KB on the live ledger; tests `tests/unit/test_chatpack.py`.
- [x] T312 · Orchestrator `site_ts/chat.ts` -> `static/chat.js` (guard, slots, tier 0 lookup, tier 1 BM25 documents, leader choice by difficulty) (deps: T311)
  - Done 2026-11-22: strict TypeScript, no dependencies; BM25 scores equal the Python index (test); `tests/unit/test_chat_orchestrator.py`.
- [x] T313 · Page `ask.html`, nav entry, styles, privacy line, accessibility and play tests (deps: T312)
  - Done 2026-11-22: `make a11y` passes (axe 0, layout, a chat conversation over http with no outside request).
- [x] T314 · Golden evaluation `evals/golden/chat-v1.jsonl`, Node runner, result `evals/results/lab-ask-arena.json` and card (deps: T312)
  - Done 2026-11-22: refusals 100%, no false refusals, no invented numbers 100%; the misses are listed on the card.
- [x] T315 · Explainer `docs/explainers/10-ask-the-arena.md` (deps: T314)
- [x] T316 · Optional tier 2: an opt-in in-browser model that only rephrases retrieved facts (deps: T314; owner OK 2026-11-23: H41)
  - Done 2026-11-23: `site_ts/chat-llm.ts` (button after a WebGPU adapter check, library fetched from a pinned URL and refused unless its SHA-256 matches, Qwen2.5-0.5B via WebLLM 0.2.87), grounding check in `chat.ts` (every number must be in the facts, guard on the output), page-specific CSP on `ask.html` only, privacy line, Node tests with a fake engine, browser test of the button. Not run against a real WebGPU browser in this environment (owner check).

## Phase 19 - forecast-audit: an open-source release that is also the hiring portfolio (owner brief of 2026-11-22)

- [x] T320 · Contract and offline example: `examples/forecast-audit/` (`forecast_audit.py` standard library only, `report.py`, `SCHEMA.md`, four-case golden fixture, `selfcheck.py`), tests with a bare interpreter from a path with spaces, an input-error matrix (exit 2, field/row message, nothing written) and conformance with `arena.scoring.core` (deps: T246)
  - Done 2026-11-22: golden table reproduced (candidate Brier 0.213333 / clipped 0.2134 vs 0.28 on the same three days; loss 1.00 vs 0.25 per day at 1:4); CI job `forecast-audit` runs on a bare Python 3.12.
- [x] T321 · German electricity adapter: `examples/forecast-audit/german-electricity/` (46 evening cases, 29 YES / 17 NO, base rate and GGUF probabilities, manifest with hashes, terms and attribution, `expected/` report, DuckDB `audit.sql` agreeing with Python, `build_case.py --check`) (deps: T320)
  - Done 2026-11-22: reproduces the brief's table (Brier 0.2337 vs 0.2499, both models 46 alerts / 17 false / 0 misses / loss 17; never-alert 116). Label: replayed. Only derived binary data shipped; SMARD terms read 2026-11-22 (CC BY 4.0, wholesale-price licensing under review).
- [x] T322 · Case and application pages: generated case page, neutral full-time recruiter entry beside the Werkstudent one, German proof line, README block (deps: T321)
- [x] T323 · Contributor and release path: CONTRIBUTING, issue form, focused test command, release note, archive test, data licence file (deps: T321)
- [x] T324 · Owner path and docs: pilot script, upstream candidate note, starter issues, explainer 09, HUMAN_TODO items (deps: T322)
- [x] T325 · AI / LLM engineering page `llm-engineering.html` generated from the lab result files (owner chose the role 2026-11-24): table of experiments with result, cost and decision, Brier bar chart, next steps; omitted without result files
- [x] T326 · GitHub profile README draft that features Forecast Arena (generated `docs/profile/PROFILE_README.md`, test, owner steps H42) (deps: T322)
- [ ] T327 · Evaluate the `ml`-first routing rule on fresh live days (pre-registration `lab/prereg/routing-ml-only.md`, committed 2026-11-23) (deps: T250)
  - Needs the 30 days 2026-11-24 to 2026-12-23 to resolve; the evaluation script and card are written then. No cost, no live change.


- [x] T328 · Readable judge labelling cards and a second LLM judge (LLM against LLM, labelled as such) (deps: T252b)
  - Done 2026-11-23: `scripts/judge_cards.py` -> `lab/judge/label-cards.md` (30 cards, nothing pre-filled); `arena lab judge-run --model --labels-only`, workflow inputs `model` and `labels_only`; `arena lab judge-compare`; Sonnet 5.5 list price added; first judge's scores kept as `lab/judge/scores-claude-haiku-5-5.json`. Open: after the merge, one dispatch of `lab-judge.yml` from main with `model=claude-sonnet-5-5`, `labels_only=true`, `max_tokens=100000` (estimate about US$0.22, ceiling about US$0.64; budget US$0.96 of 2.00 used), then `judge-compare` and the card. Also done 2026-11-23 (owner asked the agent to fill labels): `lab/judge/ratings-agent.json`, the agent's own ratings of the 30 items, compared with the judge in `evals/results/lab-judge-agent.json` (labelled not human; H29 stays open).
  - Second judge run done 2026-11-23 (`lab-judge` run 45258529928, US$0.134, 30 of 30 scored): Haiku against Sonnet weighted kappa 0.80 (data_use), 0.75 (direction), 0.76 (hedging); exact match 50% / 50% / 77%. `evals/results/lab-judge-llm.json`, `docs/lab/judge-llm.md`. Still LLM against LLM; H29 stays open.
- [x] T329 · More scheduled slots for the lock-critical jobs after the 2026-11-24 morning batch was missed (deps: T180)
  - Done 2026-11-24: morning cron `7,27,47 19-23,0-8`, evening `7,37 16-23`; evidence and reasoning in DECISIONS. The external dispatch (H20) stays the reliable fix.

## Phase 20 - Make the tool-using agent numerate (owner request 2026-11-26)

- [x] T340 · Pre-registration `lab/prereg/llm-quant-tools.md` (hypotheses, items, metrics, decision rule, replay limits)
- [x] T341 · Numeric tools `estimate_probability` and `calculate_probability` (`src/arena/agent/tools.py`, `agent/quant.py`); leakage-free by construction (stored context and question only)
- [x] T342 · `agent_quant` (prompt v3), experimental, flag `ARENA_AGENT_QUANT`, off
- [x] T343 · `agent_analyst` (prompt v4, starts from the `ml` forecast), experimental, flag `ARENA_AGENT_ANALYST`, off
- [x] T344 · Partly done 2026-11-26: `agent_quant` was evaluated against `agent` in the skills run (run 45883972017, November items: Brier 0.1369 vs 0.1302, paired -0.0067 [-0.0213, +0.0083] for agent minus quant, so no benefit shown; see `docs/lab/agent-skills.md`); `agent_analyst` (needs the replayed ml probabilities, which exist only for the October set) was not run and stays unevaluated. Original text: One capped paid evaluation on the frozen power set (`llm-eval.yml` input `quant`, replayed `ml` probabilities in `evals/golden/ml-probs-power.json`); result `evals/results/lab-llm-quant.json`, card, LAB_BUDGET row (deps: T340-T343 merged; needs the owner's OK for the exact estimate)
- [x] T345 · Decided 2026-11-26: not launched, `agent_quant` showed no gain over `agent` (T344). Launch check only if the pre-registered rule passes: dry run in an unsealed window, tokens against the 300,000 cap, flags one per day (deps: T344)

## Phase 21 - Forecasting skills for the tool-using agent (owner request 2026-11-26)

- [x] T350 · Pre-registration `lab/prereg/agent-skills.md`
- [x] T351 · Skill package and loader `src/arena/agent/skills/` (index, load, fingerprint, validation tests)
- [x] T352 · Six skills (core, electricity, weather, Wikipedia, currencies, crypto); tables generated by `scripts/skill_tables.py` from backtest rows up to 2026-10-31
- [x] T353 · `load_skill` tool (own limit of 2, no research call) and `agent_skills` (prompt v5), experimental, flag `ARENA_AGENT_SKILLS`, off
- [x] T354 · Offline tests (FakeLLM): loader, limits, flow, version fingerprint, wiring
- [x] T355 · One capped paid evaluation of `agent`, `agent_quant` and `agent_skills` on the November frozen items (`llm-eval.yml` inputs `golden` and `variants`, added 2026-11-26; owner approved about US$0.25-0.35 and a 3,000,000-token cap on 2026-11-26; run from `main`, once)
- [x] T356 · Launched live as an experiment on 2026-11-28 by owner decision although the pre-registered rule was not met (H-S1 interval includes zero, H-S2 1.31x against 1.30x; see DECISIONS): workflow default `ARENA_AGENT_SKILLS=1`, daily cap 500,000. The 2026-11-28 dry run could not measure tokens (a dry run makes no Claude calls); the first live morning run is the measurement. Live comparison with `agent` on the same questions after 30 official days (no prompt or skill edits meanwhile)

- [x] T357 · `agent_graph_skills`: the LangGraph agent plus the estimate, the calculator and `load_skill` (graph prompts v2), experimental, flag `ARENA_AGENT_GRAPH_SKILLS`, off (deps: T353)
- [x] T358 · `agent_hybrid_skills`: the hybrid-retrieval agent plus the same tools (prompt `agent_system_v5`), experimental, flag `ARENA_AGENT_HYBRID_SKILLS`, off; shares one retriever and reranker with `agent_hybrid` (deps: T353)
- [x] T359 · Decided 2026-11-26: not launched (agent_skills did not pass its rule). Launch check of both variants only after `agent_skills` passes its pre-registered rule (dry run in an unsealed window, tokens against the 300,000 cap), then live comparison against their base forecasters after 30 official days (deps: T356)

## Phase 22 - A2A and a multi-agent forecasting committee (owner request 2026-11-26)

- [x] T360 · Research and governance: A2A facts in `docs/SOURCES.md`, DECISIONS, SPEC 17 rows, `requirements/a2a.txt` (pinned, licence Apache-2.0)
- [x] T361 · Pre-registration `lab/prereg/agent-committee.md` (committed before any run) (deps: T360)
- [x] T362 · A2A layer `src/arena/a2a/` (cards, server, client, in-process transport), CLI `arena a2a serve|card|ask`, offline tests (deps: T360)
- [x] T363 · Committee members and chair as A2A agents, `agent_committee` (experimental, flag `ARENA_AGENT_COMMITTEE`, off), registration and traces (deps: T361, T362)
- [x] T364 · `arena-oracle`: the ledger as a read-only A2A agent, served from the Docker image, fetched by the Docker and kind CI jobs, contract test against the MCP server (deps: T362)
- [x] T365 · Paid evaluation of `agent_committee` on the November frozen items: **prepared** (variant in the eval harness, a fake-gate test and the `llm-eval.yml` choice); the run itself needs `main` and the owner's OK with an exact estimate (deps: T363)
- [x] T366a · Showcase text: explainer `docs/explainers/11-multi-agent-a2a.md`, the README skills table and the recruiter proof row (generated), explainer 06 row (deps: T363)
- [x] T366b · Committee section with a generated sequence diagram on the LLM engineering page, built from the evaluation result once it exists; no typed numbers (deps: T365)
- [x] T367 · Decided 2026-11-26: not launched, committee r1 answered 37 of 90 and did not meet H-C1 (see DECISIONS). Launch only if T365 passed its pre-registered rule: dry run in an unsealed window, then the flag; live comparison with `agent_skills` after 30 official days (deps: T365)
- [x] T368a · Built 2026-11-26 (owner said yes, H43): `committee-r2` (larger output budget for the scout and the skeptic, tolerant critique parsing) under a new pre-registration and a new paid run (deps: owner OK)
- [x] T368b · Done 2026-11-27 (run 45905311845: H-C5 met, H-C1 not met, H-C2 met; stays off; see DECISIONS). One paid run of the committee r2 arm only (`llm-eval.yml`: `golden=power-2026-11a.jsonl`, `variants=agent_committee`, `limit=90`, `max_tokens=1500000`, from `main` after the T368a PR is merged), then `arena lab agent-eval ... --experiment agent-committee-r2 --reference-run evals/results/eval-20261126T195707.json`, card, LAB_BUDGET row, decision by `lab/prereg/agent-committee-r2.md` (deps: T368a merged)

## Phase 23 - Crypto sentiment forecaster from GDELT news tone (owner request 2026-11-27, Part 1 of the hand-off plan)

- [x] T370 · Research and governance: GDELT TimelineTone/TimelineVolRaw, Reddit Data API terms, sentiment model licence in `docs/SOURCES.md`, DECISIONS, SPEC 7.6 and 8 rows, HUMAN_TODO H44, pre-registration `lab/prereg/sentiment.md` committed before any backtest code
- [x] T371 · Done 2026-11-27 (real responses recorded by the owner after GDELT rate-limited the sandbox and the runner; fixture in `tests/fixtures/gdelt/`). GDELT source `src/arena/sources/gdelt_tone.py` (daily tone and volume per coin; a day's value counts only after the day ended plus a recorded lag), recorded fixtures, as-of tests, `make smoke-sources` (deps: T370)
- [x] T371b · Closed 2026-11-27: owner decided "no Reddit, stay GDELT only" (H44); `sentiment-social-r1` and H-SE3 are dropped, nothing is built
- [x] T372 · Done 2026-11-27: module, ONNX export with parity 2.0e-5, and the morning-context archive of GDELT aggregates; the headline-title scoring has no consumer yet (see T375). Sentiment scoring `src/arena/nlp/sentiment.py` (pinned Apache-2.0 model, ONNX export script, `score(texts)` in [-1, 1], daily aggregates of GDELT titles in the morning context, no texts stored) (deps: T371)
- [x] T373 · Done 2026-11-27 as the module `forecasters/sentiment.py` with tests and the `ARENA_SENTIMENT` hook that archives GDELT aggregates in the crypto morning context (off); the live registration is not done because H-SE1 was not met (DECISIONS 2026-11-27). Forecaster `sentiment` (`sentiment-gdelt-r1`, experimental, flag `ARENA_SENTIMENT`, off): logistic model on GDELT tone and volume features plus the `ml` crypto probability (deps: T371, T372)
- [x] T374 · Done 2026-11-27 (50 of 50 GDELT chunks; `evals/results/lab-sentiment.json`, `docs/lab/sentiment.md`; H-SE1 not met). Walk-forward backtest against the pre-registration, `evals/results/lab-sentiment.json`, card `docs/models/sentiment.md` (deps: T373)
- [x] T375 · Prepared 2026-11-27, not run (owner decision H45 and a paid run from `main`; about US$0.03 to 0.10): pre-registration `lab/prereg/sentiment-labels.md`, `lab/sentiment_labels.py` (parser checked on a real article-list response), command `arena lab sentiment-labels-run` (refused outside Actions) and the manual workflow `lab-sentiment-labels.yml` (main only). The result file, card and LAB_BUDGET row go into the Part 2 PR once the run has happened.
- [x] T376 · Done 2026-11-27 (Crowd mood panel, Methods row, explainer 12, README line; `make a11y` passes, the panel itself is not in the e2e site). Site "Crowd mood" panel with attribution, Methods row, explainer `docs/explainers/12-sentiment.md`, README line through the generators, `make a11y` (deps: T373, T374)

## Phase 24 - Improve every forecaster and the code around them (hand-off plan Part 2, one PR)

Rules (I8): no change to a live forecaster's prompt, threshold or version; every improvement is a new id or version, pre-registered before any paid run. The goal is a fair contest, not a forced AI win. Paid evaluation of the new variants runs after this PR is merged, once, capped, with the owner's OK and a new budget decision (lab budget left US$0.32); its results go into the Part 3 PR.

- [x] T380 · Done 2026-11-27: `evals/golden/ml-probs-power-11a.json` (replayed `ml`, Brier 0.135 on the 90 November items against 0.203 for the base rate), the frozen live-day set `evals/golden/replay-weather-attention-2026-11-25.jsonl` (232 questions, 209 with a live `ml` forecast), `arena eval build --from-ledger`, the tool-calls-per-answer table. Evaluation infrastructure, no paid calls: replayed `ml` probabilities for the November power items (`evals/golden/ml-probs-power-11a.json`, built with the backtest harness), `arena eval build --from-ledger --topics weather,attention --until <date>` (frozen, hashed, labelled "replay of live days"), and a "tool calls per answer" table per forecaster and topic on the LLM observability page
- [x] T381 · Done 2026-11-27 (committed before any run; budget tier chosen by the owner in H46). Pre-registration `lab/prereg/analyst-and-calibration.md` (H: `agent_analyst` not worse than `ml` on power; H: `llm_context_cal` better than raw `llm_context`; H: weather replay results for `agent_quant`, `agent_skills` and `agent_analyst` reported per topic), committed before any run (deps: T380)
- [x] T382 · Done 2026-11-27 (`llm_context_cal` built and registered off, map fitted once on the training answers; `agent_graph_v2` not written, see DECISIONS; per-topic and cost-per-answered-question reporting in eval runs and lab results). New ids and versions, flags off, outside the headline board and the ensemble: `llm_context_cal` (Platt or extremizing map fitted on the lab training and validation splits only, `needs_peers`), the `agent_graph_v2` decision (prefer launching `agent_graph_skills`), and per-topic and cost-per-answered-question reporting in every eval result (deps: T381)
- [x] T383 · Done 2026-11-27 (catalog with a snapshot test, wiring split with an order test, version snapshot, token-cap single-source test, `lab_cmds.py` split with a command snapshot, prompt diff report, except audit; see DECISIONS). Catalog refactor: one table `forecasters/catalog.py` for ids, names, kinds, colours, information sets, flags and factories; every list derived from it; no behaviour change, all version strings pinned by a snapshot test; token-cap single source check; `wiring.build_forecasters` split with a registration-order test (deps: T382)
- [x] T386 · Done 2026-11-28: `llm-eval.yml` picks the replayed `ml` probabilities that belong to the golden set (the November set had none wired; a mismatch is also refused by the command), with a test; needed before the Tier A run of H46
- [x] T387 · Done 2026-11-28: `sentiment-labels-run` fetches headlines per coin with retries after 60 s and 120 s pauses (two runs had stopped before any paid call with US$0 spent); fetch logic in `sl.fetch_titles`, tested with a fake transport
- [x] T396 · Done 2026-11-28: GitHub profile README follows the new CV (`site_content/profile_cv.md`), open to all roles, shorter (6.6 KB, plan target 5 KB relaxed because the CV text alone is 3.5 KB); contact line shows the CV email (H48 for the owner's paste and profile settings); tests for size, no phone/visa, no completed-degree wording, generated numbers only
- [x] T388 · Done 2026-11-28: the label run prints `SL_FETCH=` (per-coin headline counts, no titles) before its floor check and waits longer between retries (120, 180, 240, 240 s); run 3 had stopped at 132 headlines (ripple failed), so the pool looks thin; floor 200 and the 7-day window stay as pre-registered; a CLI test checks counts-only output and a stop before any LLM client
- [x] T397 · Done 2026-11-28: stale text fixed on the README and the site: the README standings chart is now `standings.svg` served by the site (rebuilt daily) with a caption that separates the live chart from the dated snapshot; the committee card, the recruiter and stack pages and the README say which agents were evaluated and not launched; internal task ids removed from the Methods page
- [x] T398 · Done 2026-12-03 (the live day was checked, see T279 and T418) · In the PR (2026-11-28): `morning.yml` gets a dry-run-only `only` input (one experimental forecaster), tested; stale SPEC timing table and T279 wording fixed; the `agent_hybrid` launch is the owner's `ARENA_AGENT_HYBRID=1` after the dry run and the headroom check (H49); tick when the live day is checked
- [x] T399 · Done 2026-11-28: `agent_quant` r2: pre-registration first (`lab/prereg/agent-quant-r2.md`), estimate replaced by persistence with a normal error (and a same-weekday change model for `up_vs_today`, whose r1 form compared the latest day with itself), prompt `agent_system_v6`, weekday and distance in the estimate result, revision `quant-r2` (so `agent_skills`, `agent_graph_skills` and the committee's quant member change version too), selection on October and the one-time H-Q5 check on November generated into `docs/lab/quant-estimate-r2.md` (H-Q5 not met: the interval includes zero); H-Q6 and H-Q7 (paid) wait for the owner's OK and lab budget
- [x] T400 · Done 2026-11-28: `agent_skills` r2: pre-registration first (`lab/prereg/agent-skills-r2.md`), the system prompt lists only the question's topic skills plus the general one, electricity skill revision 2 (matches the r2 estimate), prompts `agent_system_v7` and `graph_system_v3`, eval rows name the skills loaded (H-S3), revision `skills-r2`; the paid comparison (H-S1', H-S2', shared with H-Q6) waits for the owner's OK and lab budget (H46)
- [x] T401 · Done 2026-11-28: `agent_committee` r3: pre-registration first (`lab/prereg/agent-committee-r3.md`), the chair's repair carries the failed reply (the skeptic's retry quotes it), prompts v2 (members cited in key_factors, topic skill text for the chair, the skeptic sees the stored data and no longer treats any gap from the estimate as a problem), revision `committee-r3`; replay retriever for the historian and structured output not done (see DECISIONS); the paid comparison (H-C1'', H-C2'', H-C5'') waits for the owner's OK and lab budget (H46)
- [x] T402 · Done 2026-11-28: `sentiment` r2 fixes (version `sentiment-gdelt-r2`): the tone of a day with no articles (GDELT `value: 0`, count 0) is dropped so the intended skip fires, and GDELT-wide outage days are unknown instead of zero articles (`outage_days`; the morning provider passes them); the pre-registered r1 result and its backtest behaviour are unchanged and the forecaster is still not registered live; lag note `docs/lab/sentiment-lag.md` (generated): news follows crypto moves, so at the lag the as-of rule allows there is no signal
- [x] T403 · Done 2026-11-28: the other forecasters that are not live, documented: ensemble threshold text corrected (75 questions, four members), `human_panel` never wired (note on T092), `bandit_hedge` is the owner's call (H51), `llm_local_ft` is live, and an answer of at least 99.5% or at most 0.5% shows as `>99%` / `<1%` on the question page (scoring clips to [0.01, 0.99]; the raw value stays in the ledger)
- [x] T404 · Done 2026-11-28: Tier A and B paid evaluations (owner OK; US$0.1326 and US$0.1030) written up: `src/arena/lab/analyst_eval.py`, `arena lab analyst-eval`, result `evals/results/lab-analyst-and-calibration.json`, card `docs/lab/analyst-and-calibration.md`, budget rows, lab limit raised to US$2.50 (owner). H-A1 met (`agent_analyst` better than the replayed `ml` on the 90 November electricity items), H-A2 not met, H-A3 met, H-C1 not met on November and on October (`llm_context_cal` stays off). T394 is unblocked (the measured AI + ML sentence for README, stories and case study is still to be written)
- [x] T405 · Done 2026-11-28: the r2/r3 agents evaluated once (run 46162162189, US$0.4942): `agent_quant` r2 H-Q6 and H-Q7 not met; `agent_skills` r2 H-S1' not met, H-S2' met; `agent_committee` r3 H-C5'', H-C1'' not met, H-C2'' met (12 skips from the run's own token cap, 12 from the skeptic returning no JSON); all stay off by the registered rules; PR #65's launch of `agent_skills` is an owner override of an unmet rule (see DECISIONS)
- [x] T406 · Done 2026-11-28: Tier C set up and pre-registered (`lab/prereg/tier-c-weather-attention.md`, committed before any code), run once (46172996456, US$0.4515, 120 questions, no skips, token cap not reached) and written up (`docs/lab/tier-c-weather-attention.md`, `arena lab tier-c-eval`): H-T1 met on weather and on attention (`agent_analyst` is better than the live `ml` on attention), H-T2 not met for all three arms (none beats `agent` on attention), H-T3 as expected, H-T4 met; on weather all three tool arms beat `agent` (descriptive); live-comparison pre-registration `lab/prereg/live-agents-comparison.md`; lab limit US$3.00 (owner)
- [x] T407a · Done 2026-11-28: home page: headline "Can AI predict tomorrow better than a classical ML model?" (the ML model is a calibrated gradient-boosted model, not simple; same in the social preview text) and the four key numbers moved into the empty lower-left of the hero (no empty column next to the two tall cards); the rest of T407 (status vocabulary, README and website updates) is planned
- [x] T407 · Done 2026-11-28 (first part): one status vocabulary for the experimental forecasters (`STATUS` in `forecasters/catalog.py`, tested against the cards and the morning workflow), shown on the Methods table, the Lab live list and a leaderboard footnote; the stale Stack committee sentence, the README rows and the generated agent bullet (now with the analyst, r2/r3 and Tier C/D results, all computed from the result files), the Lab page cost limit (was US$2.00, now from `BUDGET_LIMIT_USD`) and SPEC L5 text fixed
- [x] T407b · Done 2026-11-28 (the case study PDF is a by-hand step, see HUMAN_TODO): The rest of T407: LLM-engineering page sentences, recruiters page, case study PDF (needs `python scripts/case_study_pdf.py LEDGER_DIR` by hand), profile README, interview kit stories (T394 sentence). Done when: each shows the measured results from the cards, generated files `--check` clean, `make check` green
- [x] T408 · Done 2026-11-28 (result and card: `docs/lab/tier-d-crypto-currencies.md`; run 46184507665, US$0.33; H-D1 met, H-D2 met on crypto only, H-D3 met on crypto only, H-D4 met for the analyst only): Tier D set up and pre-registered Tier D set up and pre-registered (`lab/prereg/tier-d-crypto-currencies.md`, committed before the set was built): 60 crypto and 60 currency questions built offline from the recorded CoinGecko and ECB history (`scripts/build_golden_history.py`, files `evals/golden/replay-crypto-markets-history.*`, hash pinned by tests), replayed `ml` probabilities, the golden file added to `llm-eval.yml`, result builder `arena lab tier-d-eval`, lab limit US$3.50 (owner); the paid run (agent, agent_skills r2, agent_analyst; about US$0.40, token cap 3,500,000) is dispatched from `main` after the merge, then T408 is ticked with its card
- [!] T384 · Result of the Part 1 paid label run (T375) if it has run by then: result file, card, LAB_BUDGET row (deps: H45) BLOCKED(needs H45): the paid label run needs the owner's OK and a dispatch from `main` after the Part 2 PR is merged
- [!] T385 · data-gated work not in any of the three PRs: weather error-model fit and SMARD vintage features after 60 days, constrained ensemble after T093, GDELT archive re-test after 60 days if `ARENA_SENTIMENT` is switched on (needs a later PR the owner approves) WAIT(until=2027-01-15)



## Phase 25 - Hiring impact for German Werkstudent roles in AI, ML and data science (hand-off plan Part 3, one PR)

Part 3 is mostly subtraction and storytelling; no new technology is added. Everything quoted is computed from the ledger snapshot or the committed result files (I5); no candidate fact is invented (S12).

- [x] T390 · README first screen: one-line pitch, generated standings chart (`docs/img/standings.svg`), generated result bullets, "What I built", recruiter link and contact line from `recruiter_facts.json`; the rest behind one `<details>` block; tests for the first 30 lines
- [x] T391 · Site first screens: shorter home hero (one sentence, two buttons), three role cards on the recruiter page (what, a number, a code link) with the skills table moved to the stack page, German cards, the one-page case study page and PDF, walkthrough script
- [x] T392 · EU AI Act and GDPR note (`docs/EU_AI_ACT.md`, Methods section) with sources read and dated; one model card per forecaster plus a data sheet, generated (`scripts/model_cards.py`)
- [x] T393 · Interview kit: five STAR stories (`docs/interview/stories.md`), the 15 questions a German interviewer is most likely to ask, refreshed generated numbers
- [x] T394 · Done 2026-11-28 (README, stories, case study, profile and recruiters now carry the measured result; sentence generated from the cards) · The measured "AI + ML" result (the `agent_analyst` evaluation of Part 2) in the README, stories and case study - UNBLOCKED 2026-11-28 by T404: the measured result exists (`docs/lab/analyst-and-calibration.md`: `agent_analyst` vs replayed `ml` on 90 electricity questions, interval entirely below zero); the README, stories and case-study sentences are still to be written from that card, with its limits
- [x] T395 · Owner actions in HUMAN_TODO (H47): repository About, recruiter facts, walkthrough video, CV, applications

## Part 4 · Multimodal forecasters (owner request 2026-11-28; plan in the PR description)

- [x] T409 · Done 2026-11-28: Scope: SPEC (multimodal inputs bullet, three experimental rows), SOURCES (image input limits, 2026-11-28), DECISIONS (images only, Pillow, no images in the ledger, audio proposal), HUMAN_TODO H53 and H54. Done when: docs committed, `make check` green.
- [x] T410 · Done 2026-11-28: LLM layer: `ImageBlock`, `UserText.images`, Anthropic adapter blocks, `ModalityUnsupported` for the OpenAI-compatible and local clients, image token estimate, tracing counts, FakeLLM records images. Done when: golden test of the exact block JSON, text-only requests byte-identical to before, estimate for 800x450 is 493 tokens, no network.
- [x] T411 · Done 2026-11-28: Chart renderer `src/arena/vision/render.py` (Pillow), `arena vision render` and `arena vision rebuild`. Done when: same context gives the same SHA-256, one recorded context per domain renders, no point after the as-of time, PNG at most 200 KB.
- [x] T412 · Done 2026-11-28: `llm_vision` and `llm_vision_only`: forecaster, prompt `vision_user_v1`, catalog, wiring, flag, morning.yml, health, version snapshots, eval VARIANTS. Done when: FakeLLM tests (images sent, hashes in meta, skip reasons), `make check` with the flag on.
- [x] T413 · Done 2026-11-28: `agent_vision`: tool `get_chart` returning an image result, agent variant. Done when: guard tests (as-of, call caps), FakeLLM loop test with an image result, trace holds no bytes.
- [x] T414 · Done 2026-11-29 (run 46252931705, 46252934253, 46252936267, US$0.87; H-V1 and H-V2 not met, H-V3 and H-V4 met, no gain credited to the picture; card docs/lab/vision-charts-r1.md) · Pre-registration `lab/prereg/vision-charts-r1.md` committed 2026-11-28, before any call; the paid run waits for the owner's limit. Pre-registration `lab/prereg/vision-charts-r1.md` before any call; the paid run waits for H53 (owner states the lab limit). Done when: prereg committed; after the owner's OK and the run: result, card and verdicts.
- [x] T415 · Done 2026-11-28: Feasibility note for real weather imagery (DWD radar) and frame sequences: `docs/lab/vision-sources-feasibility.md`, SOURCES rows, H54. Done when: note committed, no code.
- [x] T416 · Done 2026-11-28: Explainer `docs/explainers/NN-multimodal.md` with ten interview questions. Done when: file committed.
- [x] T417 · Done 2026-11-28 (owner decision): every wired experimental forecaster live by default in `morning.yml`; token cap 1,500,000 and request cap 600 (measured), job timeout 90 minutes, `EXPERIMENT_GUARD` (experimental forecasters stop starting 15 minutes before the lock and record a skip), statuses, SPEC, README and pages updated. Done when: `make check` green; the next morning's ledger read for coverage, skips and `budget_exhausted` (core: none)
- [x] T418 · Done 2026-11-30 (read from the ledger; see PROGRESS) · Read the first live morning of the full set from the ledger: per forecaster answers and skips, tokens against the 1.5M cap, `run_time_budget` skips, parse failures, versions; write it into PROGRESS and fix what failed. Done when: written down, any failing forecaster has a task
- [x] T419 · Done 2026-11-30: `arena.memory.store` (`TrackRecordMemory`: deterministic cases, calibration card, closest cases, as-of filter, fingerprint, `build_from_record`) and the `recall_memory` tool (own limit, outside the research calls). Done when: unit tests for as-of exclusion, determinism, card readings, tool limits, trace without cases
- [x] T420 · Done 2026-11-30: `agent_memory` (`agent_skills` plus the tool; prompt `agent_system_v9`; meta records revision, case count and fingerprint): catalog (slot 23), wiring, config flag, morning.yml (default 0), health, snapshots, SPEC 17 row. Done when: FakeLLM loop test, registration tests green
- [x] T421 · Done 2026-11-30: pre-registration `lab/prereg/agent-memory-r1.md` (H-M1 to H-M4), written before any call. Done when: file committed
- [x] T422a · Done 2026-11-30: harness for the walk-forward replay (`agent_memory` in `AGENT_VARIANTS`, `history`, `recalls` row field, `llm-eval.yml` whitelist), `arena lab memory-eval`, lab limit US$6.50. Done when: tests green, FakeLLM end-to-end run
- [x] T422b · Done 2026-11-30 (runs 46453490952, 46453495594, 46453501244, US$1.06; H-M1 not met, H-M2 met but from the skills, H-M3 not met (3 of 330 recalls), H-M4 met; card docs/lab/agent-memory-r1.md; the first attempt 46451031246, 46451037410, 46451043731 was cut off by the provider limit and is not a result) · Paid run from `main` (three runs: power 90, weather-attention per-topic 60, crypto-markets per-topic 60; variants `agent,agent_skills,agent_memory`; ml-probs as for the vision runs; token cap 4M each; about US$1.1) with the owner's OK (HUMAN_TODO H57), then `arena lab memory-eval`, card, LAB_BUDGET rows, DECISIONS. Done when: result file, card and verdicts committed; nothing launches live from this alone
- [x] T423 · Done 2026-11-30: explainer `docs/explainers/14-agent-memory.md` with ten interview questions. Done when: file committed
- [x] T424 · Done 2026-12-01: vLLM sources and decision (SOURCES rows, DECISIONS, `requirements/vllm.txt`). Done when: rows dated, dependency recorded
- [x] T425 · Done 2026-12-01: `arena.llm.vllm_server` (`VllmServer`: start, health wait, cold start, always stop) with fake-process tests. Done when: tests green, no vLLM import in `make check`
- [x] T426 · Done 2026-12-01: pre-registration `lab/prereg/vllm-serving-r1.md` (H-S1 to H-S4), written before any run. Done when: file committed
- [x] T427 · Done 2026-12-01: `arena.lab.vllm_bench`, `arena lab vllm-bench`, manual workflow `vllm-bench.yml`. Done when: tests green, workflow YAML valid, lab command snapshot updated
- [x] T428 · Done 2026-12-01 (run 46493845766; H-S1, H-S2, H-S4 met, H-S3 not met by a hair; card docs/lab/vllm-serving-r1.md; explainer docs/explainers/15-vllm-serving.md) · Run `vllm-bench.yml` from `main` (`gh workflow run vllm-bench.yml`; no cost), collect the result, card `docs/lab/vllm-serving-r1.md`, README/Lab/LLM-engineering rows generated, explainer `docs/explainers/15-vllm-serving.md` with ten interview questions. Done when: result file, card, explainer and verdicts committed; nothing launches live from this
- [x] T429 · Done 2026-12-03 (cause: the skeptic hit its 1,024-token output limit on both calls; fixed as `skeptic-r4` with 2,048 tokens by the owner's decision; read the 4 Dec ledger) · Look into the `agent_committee` skeptic failures (18 `error` skips since 2026-11-30, 2 to 8 a day: "skeptic failed: no JSON object in the reply"): read the stored traces, say whether the cause is the model, the prompt or the parser, and propose (not apply) a fix. A fix would be a new frozen version after a pre-registration (I8), so the owner decides first whether the committee is still worth running. Done when: the cause is written in DECISIONS with a proposal


## Part 5 · Our own trained LLM forecaster `llm_own` (owner request 2026-12-03; plan in the PR description)

- [x] T440 · Done 2026-12-03: Step 0, Qwen3.5-4B licence and GGUF verified (Apache-2.0), Anthropic terms quoted, SOURCES, DECISIONS, HUMAN_TODO H59 to H62. Done when: docs committed, the artefact test refuses a licence outside the allow-list without a decision id
- [x] T441 · Done 2026-12-03: pre-registration `lab/prereg/llm-own-r1.md` (splits, gates M/S/R, stacking layer, ablations, hypotheses H-O1 to H-O5, daily update rule, decision rule, teacher rule), written before any training. Done when: file committed
- [x] T442 · Done 2026-12-03: library `own_features`, `own_reward`, `own_dataset`, `own_teacher` (locked until H62), `own_promote`. Done when: unit tests for no-leak splits, reward equals minus Brier, locked teacher, promote-or-keep
- [x] T443 · Done 2026-12-03: `LLMOwn` forecaster, artefact pin loader, registration with the flag off (catalog slot 24, config, morning.yml, health, wiring, snapshots, model card). Done when: skips with a reason when the artefact is missing, registration tests green
- [x] T444 · Done 2026-12-03: corpus builder `own_corpus` and the three notebooks (`scripts/make_own_notebooks.py`: first cell checks GPU, bf16, transformers and flash-linear-attention; `DRY = True` default). Done when: every code cell compiles, imports only real names, notebooks are current
- [x] T444b · Done 2026-12-03: `arena lab own-dataset` (library `own_export`, `own_replay`) writes `lab/data/own/{corpus,sft,val,rl,test}.jsonl.gz` and `manifest.json` from the replays of power, crypto and currencies (walk-forward `ml` for power) and the three frozen comparison sets; weather and attention history cannot be replayed (no archive of past DWD forecasts) and threshold augmentation is not in this version (T444c). Done when: planted-future, excluded-days, dropped-not-filled, determinism and walk-forward tests pass; a run writes all files
- [x] T444c · Done 2026-12-04: `arena.lab.own_augment` (thresholds at the `ml` model's own Student-t quantiles, seeded, outcome repriced from the realised return, `ml` probability from the site formula) for the crypto and currency big-move templates, wired as `arena lab own-dataset --augment-k N` (default 0: files unchanged); power and weather skipped and counted (no plain threshold in the text). Done when: reproducible with a seed and a test that no threshold depends on the outcome (`tests/unit/test_own_augment.py`)
- [x] T445 · Done 2026-12-03: `arena lab own-update` (rolling-window Brier, promote-or-keep, drift alarm) and the manual dry-run workflow `own-update.yml`. Done when: tests on synthetic numbers, workflow YAML valid
- [x] T446 · Done 2026-12-03: SPEC 17 row, TASKS, DECISIONS, explainer `docs/explainers/17-own-llm.md` with ten interview questions. Done when: files committed
- [x] T447 · Done 2026-12-03: `make check` and `make a11y` green, one PR for part B step 1 (no training). Done when: PR open, never merged by the agent
- [x] T449 · Done 2026-12-03: open-model teacher chosen and verified: Qwen3.5-9B (Apache-2.0, revision pinned, SOURCES), DECISIONS, pre-registration amendment before any run, HUMAN_TODO H64. Done when: files committed, nothing run
- [x] T450 · Done 2026-12-03: `OpenTeacher`, licence gate, cutoff filter and join checks in `own_teacher.py`. Done when: tests for the licence gate, the cutoff (planted early row), revision, prompt-hash and range checks, `soft_target` with a teacher, Claude path still locked
- [x] T451 · Done 2026-12-03: notebook `own_teacher.ipynb` (4-bit teacher, YES/NO margin on the student's prompt, resumable, deterministic output file) and the loader that tries `AutoModelForMultimodalLM` first. Done when: cells compile, DRY default, environment-check first cell
- [x] T452 · Done 2026-12-03: the SFT notebook joins the teacher probabilities (`W_TEACHER = 0` until the validation grid picks one), explainer teacher section. Done when: notebooks current, tests green
- [!] T453 · BLOCKED(needs H64) · Read the teacher arm in PR 2: teacher Brier and calibration on validation, `w_teacher` grid, kept only if it lowers validation Brier by at least 0.002
- [!] T448 · BLOCKED(needs H59) · After the owner runs the notebooks: collect adapters, choose export precision, score the test split once, card `docs/lab/llm-own-r1.md`, artefact pin `lab/artefacts/llm_own.json`. Part B PR 2

## Part 7 · AWS: Amazon Bedrock, Amazon Ergo, serverless, at minimum cost (owner request 2026-12-03)

- [x] T460 · Done 2026-12-03 (offline): `infra/aws/bootstrap` (state bucket, GitHub OIDC provider, three roles scoped by subject, Bedrock batch role and bucket, a US$10 budget whose 100% action attaches a deny-all policy), the main stack reworked for cost (the ECS service and load balancer behind `enable_container_api = false`, S3 backend with a native lock file). Done when: formatted and valid in CI (`terraform` job validates both stacks); not applied.
- [x] T461 · Done 2026-12-03 (offline): workflows `aws-plan.yml` (PR, read-only role), `aws-apply.yml` and `ergo-eval.yml` (manual, environment `aws`, OIDC only), tests that no AWS key appears and that they are manual and skipped until the variables exist. Done when: `tests/unit/test_aws_workflows.py` green.
- [x] T462 · Done 2026-12-04 (run 47351226631, after three attempts: VPC read, budget permission, then success) · Apply the stack from `main` with `aws-apply.yml`, read the plan output, report the resources and the month-to-date cost.
- [x] T463 · Done 2026-12-03: `arena.llm.bedrock_converse` (Converse adapter with tools, cache tokens, guardrail config, refusals; botocore Stubber tests), provider `bedrock` in the factory (no API key; AWS credential chain), Ergo price rows. Done when: tests green in the cloud job, `make check` green.
- [x] T464 · Done 2026-12-03: pre-registration `lab/prereg/ergo-r1.md` (H-E1 to H-E3, leakage cutoff May 2026, spend cap), written before any call. Done when: committed.
- [!] T465 · BLOCKED(needs H76) · 2026-12-04: the 3-question smoke ran (keyless login worked) and Bedrock answered "amazon.ergo-1.0 is not available for this account" (0 tokens, US$0); the error-only result file was not committed. · Run `ergo-eval.yml` from `main` (the first run is a 3-question smoke to confirm the reasoning-effort field), then the pre-registered runs; result file, card, a separate AWS column in LAB_BUDGET.
- [x] T466a · Done 2026-12-04 (offline): `arena.llm.bedrock_batch`: Converse-type batch input lines, output parsing (errors kept as errors, missing records listed, I6) and the `create_model_invocation_job` request; format from the AWS user guide (SOURCES). Done when: unit tests green.
- [!] T466b · BLOCKED(needs H76) · Built 2026-12-04 (offline): `arena.llm.bedrock_batch_run` (upload, create job, poll, read, list missing; fake-client tests), `arena lab ergo-batch` and the `batch_smoke` option of `ergo-eval.yml` (fixed public questions, names derived from the account). Open: run it after the stack is applied (T462) to see whether Ergo accepts Converse-type batch jobs and what the per-job record minimum is; only then batch the pre-registered replay.
- [!] T465b · BLOCKED(needs H80) · 2026-12-05: the 3-question smoke ran (run 47507744780, keyless login worked) and Bedrock answered "anthropic.claude-haiku-5-5 is not available for this account" (0 tokens, US$0); the same refusal as Ergo. Owner chose Claude Haiku 5.5 on Bedrock (EU profile) instead of Ergo. Built 2026-12-04 (offline): pre-registration `lab/prereg/haiku-bedrock-r1.md`, role policy and price row. Open: the owner re-applies the bootstrap (H77), then run `gh workflow run ergo-eval.yml -f model_id=eu.anthropic.claude-haiku-5-5 -f limit=3 -f max_tokens=20000` (smoke), then the registered run; result file, card and AWS column in LAB_BUDGET.
- [x] T467 · Done 2026-12-03 (offline): Ask API Lambda `apps/ask_api` (the site's guard in Python, retrieval from `chat/pack.json`, grounded-number check with fallback to the facts, no question text in logs), `scripts/build_ask_api.sh`, Terraform behind `enable_ask_api = false`. Done when: unit tests (guard never reaches the model, grounding, fallbacks).
- [x] T468 · Done 2026-12-03 (offline): hard limits: API Gateway throttling, reserved concurrency 2, a DynamoDB meter (calls per UTC day and micro-dollars per month, conditional updates), max tokens 300; Bedrock Guardrail in Terraform. Done when: meter tested against moto's DynamoDB.
- [x] T469 · Done 2026-12-04 (offline): opt-in cloud answer box on `ask.html` (`site_ts/chat-cloud.ts`: consent checkbox, POST with `consent: true`, text only), shown only when the site is built with an HTTPS `ARENA_ASK_API_URL` (empty until H68 and H69); privacy page text and CSP follow the setting. Done when: tests for on and off, `make check`.
- [x] T470 · Done 2026-12-04 (`ml` only; design in DECISIONS 2026-12-04 shadow runner): `arena.ops.shadow_run` replays `ml` of a sealed batch from the ledger copy baked into the image (stored `morning_context` snapshots, the original forecast time, no network, no ledger write) and puts `shadow/<batch>/forecasts.jsonl` in `$SHADOW_BUCKET`; `Dockerfile.shadow` (Lambda Python 3.12 base); manual workflow `shadow-image.yml` (environment `aws`, OIDC, no third-party actions). `enable_shadow` stays false until the owner applies it. Done when: `tests/e2e/test_shadow_run.py` (parity with the ledger via `shadow-parity`, ledger byte-identical, fake S3) and `test_aws_workflows.py` pass
- [x] T471 · Done 2026-12-03: `arena health shadow-parity` and `arena.ops.shadow_parity` (compares a shadow batch with the sealed ledger batch, exit 1 on a difference). Done when: tests green.
- [x] T472 · Done 2026-12-04 (workflow, not yet run): `.github/workflows/aws-mirror.yml` copies the Pages artifact of each successful morning, evening or resolve run to S3 and invalidates CloudFront with the deploy role; skipped until `AWS_ROLE_DEPLOY`, `AWS_SITE_BUCKET` (and `AWS_CLOUDFRONT_ID`) are set after the apply. Done when: workflow test green.
- [x] T473 · Done 2026-12-03 (offline): CloudWatch alarms (Ask errors, spend meter at 80%) and a dashboard in Terraform. Done when: valid in CI.
- [x] T474 · Done 2026-12-03: SPEC 17.y, SOURCES, DECISIONS, HUMAN_TODO H65 to H68, explainer `docs/explainers/18-aws-bedrock.md` with ten interview questions. Done when: files committed.


## Part 6 · Ask any question: estimates for any threshold, a trained selector and a router (owner request 2026-12-03)

- [x] T430 · Done 2026-12-03: trained selector `arena.lab.selector` (shrunk per-cell Brier, `select` and `blend`, walk-forward with the two-day lag), pre-registration `lab/prereg/selector-r1.md` committed before the first run, `arena lab selector`, result `evals/results/lab-selector-r1.json`, card `docs/lab/selector-r1.md`. Done when: planted-future test, synthetic test that it picks the better forecaster, result and card committed. Result: H-SEL1 not met, H-SEL2, H-SEL3 and H-SEL4 met.
- [x] T431 · Done 2026-12-03: `meta["dist"]` on the `ml` forecasts (power quantiles, weather normal, crypto and currency Student-t) and `arena.lab.estimates` (the Python reference of the browser formulas). Done when: the probability is byte-identical with and without the meta path; each `dist` reproduces its own `probability()` to 1e-9; pack v2 fields (`estimates`, `estimate_gate`, `selector`, `entities`, `router`) present, v1 fields unchanged, size under the cap.
- [x] T432 · Done 2026-12-03: `ask.html` orchestrator: slot parsing, estimates for typed thresholds (power, weather, crypto, currencies), selector-driven lead, fixed refusals, label on every estimate; `chat.ts` compiled to `static/chat.js`. Done when: Node tests (Student-t, normal and quantile formulas equal the Python values to 1e-6; 20 typed questions; refusals; v1 pack still answers).
- [x] T433 · Done 2026-12-03: calibration replay of the estimates `arena.lab.estimates_eval`, `arena lab estimates`, result `evals/results/lab-estimates-r1.json`, card `docs/lab/estimates-r1.md`. Done when: card committed with the H-EST1 verdict per topic. Result: not met for crypto, currencies and weather; power not yet measured.
- [x] T434 · Done 2026-12-03: docs: SPEC 17.x amendment, DECISIONS (reversal of 2026-11-22, the estimate gate, results), explainer `docs/explainers/16-ask-any-question.md` with ten interview questions, explainer 10 updated, PROGRESS. Done when: files committed, `make check` green.
- [x] T455 · Done 2026-12-03: pre-registration `lab/prereg/router-r1.md` and the frozen test file `evals/golden/ask-router-v1.jsonl` (whole template families per split, hash recorded before any fit). Done when: `scripts/build_ask_router.py --check` passes.
- [x] T456 · Done 2026-12-03: `arena.lab.router` (TF-IDF logistic regression exported as JSON), `arena lab router`, result `evals/results/lab-router-r1.json`, card `docs/lab/router-r1.md`. Done when: the Python reference equals the browser function; card committed. Result: H-RT1 not met, H-RT2, H-RT3 and H-RT4 met; the page routes with rules.
- [x] T457 · Done 2026-12-03: pack `router` block (classifier weights, route table, decision) with a size test. Done when: pack growth under 150 KB.
- [x] T458 · Done 2026-12-03: `route()` and the dispatch in `chat.ts`, route trace on every answer, hard refusal override. Done when: Node tests (route trace for typed questions, a refusal is never undone by the classifier, a v1 pack falls back).
- [x] T459 · Done 2026-12-03: docs for the router (SPEC, DECISIONS, explainer 16 router section). Done when: files committed.
- [x] T435 · Done 2026-12-04 (crypto and currencies; design in `docs/project/handoff/HANDOVER-2026-12-04.md`): pre-registration `lab/prereg/horizon-r1.md` written before the run, `arena.lab.horizon` and `arena lab horizon` (result `evals/results/lab-horizon-r1.json`, card `docs/lab/horizon-r1.md`: every lead 2 to 7 met in the backtest), pack `horizon_gate`, `chat.ts` answers a later day only where its lead is met and the topic's next-day check is not `not met`. Done when: Python and Node tests green (`test_horizon.py`, `test_chat_estimates.py`, `test_chatpack.py`)

- [x] T475 · AWS cost estimate and EU/German compliance review of the AWS parts (owner request 2026-12-04): `docs/AWS_COSTS.md`, new rows in `docs/COMPLIANCE.md`, S3 version expiry, CloudFront without access logs (tests). Done when: tests pass and the owner has the monthly estimate.
- [!] T476 · BLOCKED(needs H72) · Opt-in LangSmith export of the LLM call spans: built 2026-12-04 offline (`arena.llm.langsmith_export`, `arena lab langsmith-export`, `langsmith-export.yml`, tests; EU API URL by default, metadata whitelist, hand-written OTLP protobuf checked against the official decoder). Open: the first real send, after the owner's account, secret and approval; then read LangSmith's answer in the job log and, if it refuses, fix the encoding from its message (OTLP/JSON acceptance is not stated in its docs).

## Part 8 · Inference engines: vLLM, SGLang, TensorRT-LLM (owner request 2026-12-04; brief `docs/project/handoff/inference-engines.md`)

- [x] T477 · Engine simulator `arena.lab.engine_sim` (paged KV blocks, token-budget chunked prefill, vLLM-style hash-chain and SGLang-style radix prefix caching) driven by the token counts of the project's real prompts; explainer `docs/explainers/19-inference-engines.md` (17 and 18 were taken). Labelled a simulation everywhere. Done when: hand-checked synthetic workloads pass in `make check`, card and explainer committed Done 2026-12-04: `arena.lab.engine_sim`, `arena lab engine-sim`, result `evals/results/engine-sim-r1.json`, 10 hand-checked tests.
- [x] T478 · Backend-neutral serving harness: `ServingBackend` generalising `VllmServer` (vllm, sglang, llamacpp `llama-server`, trtllm), `arena lab serve-bench`, fake-process tests, SOURCES rows from the current official docs (deps: T477). Done when: tests green with fakes, no engine import in `make check`, lab command snapshot updated Done 2026-12-04: `arena.llm.serving_backends` (`ServingBackend`, `ServingServer`; `VllmServer` is untouched so r1 stays valid), `arena.lab.serve_bench` and `arena lab serve-bench` (backends vllm, sglang, llamacpp, trtllm, litertlm), fake-process and fake-HTTP tests, SOURCES section, lab command snapshot updated.
- [x] T479 · Pre-registration `lab/prereg/serving-r2.md` before any run (same 24 questions as r1; hypotheses per backend) (deps: T478). Done when: committed before the first run Done 2026-12-04: `lab/prereg/serving-r2.md` committed before any run (arms llamacpp-server, sglang, vllm, trtllm, litertlm; H-R2-1..3, H-LR1, H-LR2).
- [x] T479a · Done 2026-12-05 (llama.cpp server arm ran: result `evals/results/serving-r2-llamacpp.json`, card `docs/lab/serving-r2.md`; H-R2-1 and H-R2-2 supported) · CPU runs on the GitHub runner (`serve-bench.yml`, manual, HF cache): llama.cpp server arm, SGLang only if its docs state CPU support; result file and card `docs/lab/serving-r2.md` (deps: T479). Done when: result and card committed, verdicts published whatever they show 2026-12-04: workflow `serve-bench.yml` built (manual, llama.cpp from Homebrew, concurrency 1/4/16, result `evals/results/serving-r2-llamacpp.json`, test `test_serve_bench_workflow.py`); GitHub can dispatch it only once it is on `main`, so the run waits for the PR merge. SGLang CPU arm not attempted (its docs target NVIDIA GPUs).
- [ ] T479b · GPU arms (vLLM, SGLang, TensorRT-LLM) in a Colab notebook run by the owner; results added to the card (deps: T479; needs: H73). Done when: results or a stated "not supported" per engine
- [x] T488 · Done 2026-12-04: removed the bare `env:` from `.github/workflows/aws-plan.yml` (GitHub rejected the file and recorded a failed run on every push) and added `tests/unit/test_workflow_syntax.py` over every workflow file (it fails on the old file, passes on the new one). Done when: unit tests green; the `aws-plan.yml` run on this branch is no longer a startup failure
- [x] T487 · LiteRT-LM lab arm (Qwen4-35B-A3B, Google Colab); brief `docs/project/handoff/litertlm-qwen4.md` (deps: T478, T479; needs: H75). Done when: backend tests green with fakes, prereg arm committed before any run, notebook preflight committed, result or "not runnable" recorded 2026-12-04: code part built on PR #99 (backend `litertlm` in `serving_backends`, `arena.lab.litertlm_preflight`, notebook `lab/notebooks/litertlm_qwen4_colab.ipynb` with the preflight first, prereg arm in `serving-r2`); left open for the owner's Colab run (H75): result or `not_runnable` JSON to `evals/results/`. DROPPED by the owner 2026-12-17: scope freeze until the second read-out (T594); the code part stays as built, the Colab run (H75) is not needed.

## Part 9 · Review follow-ups: cost, performance, efficiency (owner request 2026-12-04; `docs/project/REVIEW-2026-12-04.md`)

- [x] T480 · Scheduled-job reliability: `workflow-evidence.yml` skips runs whose trigger was skipped and leaves the `arena-ledger` group; install-free gate step; `data_cache` keyed per day with conditional save (review B1 items 1 to 3). Done when: workflow tests updated and green, one real morning cycle checked in Actions 2026-12-04: built on PR #99 (install-free `scripts/gate_due.py` with parity tests against `is_due`, own concurrency group and skip filter for `workflow-evidence`, per-day `data_cache` keys); left open until one real morning cycle after the merge is checked in Actions (a gate answer, the batch sealed before the lock, no cancelled `morning` run). 2026-12-05 closed from real runs on the merged main (PR #99 merged 2026-12-04 18:53): scheduled `morning` run 47463276315 (01:44 UTC) gate answered `due`, ran and sealed the batch at 02:26:45 UTC, before the 09:30 UTC lock; scheduled run 47506360435 (09:51 UTC) gate answered and `run`/`deploy` were skipped (batch already sealed, idempotent); none of the 10 `morning` runs since the merge was cancelled.
- [x] T481 · CI speed: pip or uv cache in `check`, `weekly`, `resolve`, `aws-mirror`; `paths-ignore` for docs; `COVERAGE_CORE=sysmon`; one Docker build with a GHA layer cache; pytest-xdist only after a DECISIONS line (review B1 items 4 and 5). Done when: CI green and the `check` duration before and after recorded 2026-12-04: pip cache added to every `setup-python` that installs (CI jobs except the bare-Python `forecast-audit`, `weekly`, `resolve`, `aws-mirror`); baseline CI wall time on main today 15 to 23 min (runs 47372685555, 47362889969, 47377974965); the after figure is read from this PR's CI. Not built, by decision: `paths-ignore` (a docs-only push would leave `promote` without a green CI for that commit), `COVERAGE_CORE=sysmon` (built 2026-12-05 after measuring: 72 s to 29 s on a test subset, identical line totals, no branch mode is configured; the after figure for the whole `check` job is read from this PR's CI), pytest-xdist (new dependency), one shared Docker build (needs a build action or an artifact hand-off): see DECISIONS.
- [x] T482 · (2026-12-05: profiled; `list_files` via os.walk and one listing for `verify` built, outputs byte-identical, verify 2.13 s to 0.84 s; the parse cache, site indexes and indexed History not built because loading takes 0.43 s: DECISIONS) Ledger and site scaling: id index on append, parsed-sealed-day cache keyed by the seal hash, one read pass for load and verify, per-question and per-forecaster indexes in the site build, mirrored head-to-head pairs, indexed `History.instances`, vectorised Brier and bins (review B4 items 17 to 20 and 24). Done when: outputs byte-identical on the e2e ledger (test), timings recorded 2026-12-04: only the id index on append is built (`Ledger.ids` remembered per object, keyed by file names, sizes and mtimes; verify never uses it; tests: same ids as a full scan, one parse instead of one per append, changes by another object seen, duplicates still refused). Left open on purpose: sealed-day parse cache, single read pass for load and verify, site build indexes, indexed `History.instances`; and vectorised Brier/log score, which would change the floating-point summation order of published scores (SPEC 10 territory): proposal in DECISIONS. 2026-12-05 real-run timing (morning run 47463276315): the whole morning job took 2208 s, of which verify the ledger 5 s, build the site 32 s, health check 6 s, dependency install 66 s; the rest is forecasting (LLM and model calls). Ledger load, site build and HTTP fetch together are about 2 percent of the job, so no parse cache, site index, keep-alive or hashed assets is built: none could move the total by a measurable amount. Closed 2026-12-17 (Part 14, owner-approved plan: finish T482 and T485 before new work): built and kept are the id index on append and the one-listing `verify` (byte-identical outputs, `test_ledger_store.py`); timings are recorded in `evals/results/ledger-timing-r1.json` (2026-12-15: load and score 0.88 s, verify 1.24 s, site build 13.46 s on 32 batch days) and in the morning run above. Not built, by decision (DECISIONS 2026-12-17): the parse cache, the single read pass, the site-build indexes, mirrored pairs and indexed `History.instances` (no measurable share of the job), and vectorised Brier and bins (would change the summation order of published scores, SPEC 10). Reopen as a new task if a timing shows a case.
- [x] T483 · AWS hardening: scoped CloudFront and Guardrail rights, ECR lifecycle on the API repo, state-bucket noncurrent expiry, arm64 Lambdas, published guardrail version (review B2 items 7 to 9). Done when: `terraform validate` in CI green, `aws-plan` shows only the intended diff 2026-12-04: only the ECR lifecycle on the API repo (keep last 5, as the shadow repo keeps 3) is built; its `terraform validate` runs in this PR's CI. Left open: scoped CloudFront and Guardrail rights and the state-bucket expiry (bootstrap: the owner re-applies it, H74), arm64 Lambdas (needs matching builds), a published guardrail version (built 2026-12-04: `aws_bedrock_guardrail_version` with `skip_destroy`, the Lambda uses its number; validated in CI only). The rest cannot be applied or tested here (no terraform, no apply right). 2026-12-05 decision: the scoped CloudFront and Guardrail rights are NOT narrowed: CloudFront and Guardrail ids are generated at creation, and the create and list actions take no resource-level permission, so a scoped statement would break the first apply and cannot be tested here (recorded in DECISIONS). The state-bucket noncurrent expiry is built (90 days, H81); arm64 stays only where an arm64 image exists (the llm Lambda).
- [!] T483b · BLOCKED(needs H74) · built 2026-12-05 (offline): the bootstrap variable `budget_extra_denied_roles` (default empty, only `<prefix>-app-*` names accepted) adds the named Lambda roles to the 100 percent deny-all action and to the budget action role's rights; a test pins it. It is a variable, not a hard-coded list, because the roles exist only while their switch is on and a budget action may refuse a role that does not exist. Not applied: the owner re-applies the bootstrap (H74). Done when: owner re-applied the bootstrap
- [x] T484 · LLM layer: explicit `cache_control` on the stable prefix and in agent loops, per-run memo of news and Wikipedia tool calls and of peer probabilities, thread-safe budget guard then per-question parallel forecasters, Message Batches for lab workflows, local model thread count, one explicit budget-reserved retry for 429/529 (review B3 items 10 to 15), each a new version where outputs could change (I8). Done when: tests with FakeLLM, a dry run, version labels visible 2026-12-04: every item changes accounting, timing or possible outputs, so none was built; written as versioned proposals in DECISIONS (open for the owner's choice). 2026-12-05 (built, opt-in only): `arena.llm.retry.RetryOnceLLM`, one retry for HTTP 429 or 529, placed inside `SpendLLM(attempts=2)` so the reservation covers both calls; not wired into any live forecaster (I8). Not built, each needs a measured case: explicit `cache_control` (changes billed tokens), per-run tool-call memo (changes what a repeated tool call returns), parallel forecasters and Message Batches, local-model thread count. Left as proposals in DECISIONS.
- [x] T485 · Data path: batched calibration in `ml_power`, keep-alive HTTP client with jitter and HTTP-date Retry-After, partial ledger clone, incremental site build and hashed static assets (review B4 items 21 to 23 and 25). Done when: tests green, outputs unchanged on the e2e ledger 2026-12-05: built only the HTTP-date `Retry-After` and optional jitter (`jitter` defaults to 0.0, so every existing wait is unchanged; tests in `test_http.py`). Left open: keep-alive (urllib has no connection reuse; needs a new dependency or a rewrite, DECISIONS first), batched calibration, partial clone, incremental site build and hashed assets. 2026-12-05 (second look, nothing more built): the calibration map is fitted once per model and applied to a vector already, so there is nothing to batch; a partial ledger clone saves nothing because `verify` reads every sealed file; keep-alive would help a few dozen requests per morning run and needs a rewrite of the transport; hashed asset names and an incremental site build have no measured gain (the whole site builds in the time of one test file). Each stays a proposal in DECISIONS until a slow Actions timing shows a case. 2026-12-05 real-run timing (morning run 47463276315): the whole morning job took 2208 s, of which verify the ledger 5 s, build the site 32 s, health check 6 s, dependency install 66 s; the rest is forecasting (LLM and model calls). Ledger load, site build and HTTP fetch together are about 2 percent of the job, so no parse cache, site index, keep-alive or hashed assets is built: none could move the total by a measurable amount. Closed 2026-12-17 (Part 14, owner-approved plan: finish T482 and T485 before new work): built and kept are the HTTP-date `Retry-After` and the optional jitter (default 0.0, `test_http.py`); outputs unchanged. Not built, by decision (DECISIONS 2026-12-17): batched calibration (already applied to a vector), keep-alive (a transport rewrite for a few dozen requests a run), partial clone (`verify` reads every sealed file), incremental site build and hashed assets (no measured gain; the site builds in 13 to 32 s of a 2,208 s job). Reopen as a new task if a timing shows a case.
- [x] T486 · Methodology proposals for the owner: multiplicity correction on the head-to-head matrix, CORP reliability diagrams, shrunk ensemble weights (review B5); written under "Proposals" in DECISIONS, not built. Done when: proposals written Done 2026-12-04: written under "Proposals 2026-12-04 · T484 and T486" in DECISIONS.
- [x] T489 · Done 2026-12-04: site page `aws.html` (Cloud (AWS)) generated from `infra/aws/*.tf`, the variable defaults and the AWS workflows by `arena.site.aws_page` (counts by service, switches and their defaults, deploy workflows; says what the code defines, not what is deployed). Tests: counts match a fresh scan, switches default off. Linked from the Tech stack page and the nav.
- [x] T490 · Done 2026-12-04 (offline): site-freshness watchdog. `apps/watchdog/handler.py` (reads `api/v1/latest.json`, emits the metric `SiteAgeHours` as an embedded-metric line), `scripts/build_watchdog.sh`, `infra/aws/watchdog.tf` behind `enable_watchdog = false` (arm64 Lambda, hourly EventBridge Scheduler, alarm over 30 h, role limited to that one object), `enable_watchdog` input in `aws-apply.yml`, tests with a fake S3. Not applied: it needs the S3 mirror filled (H70) and the owner's apply; no notification topic (an SNS right would need the bootstrap stack).
- [x] T491 · Done 2026-12-04 (offline): retrain on AWS. `arena.lab.aws_retrain` (train the LightGBM challenger and the champion on the same cut, score both on a held-out window, write `models/ml_power/<date>/` to a folder or S3; promotes nothing), `arena lab aws-retrain`, pre-registration `lab/prereg/aws-retrain-r1.md`, `Dockerfile.retrain`, `retrain-image.yml`, `infra/aws/retrain.tf` (Fargate Spot arm64 task, monthly Scheduler entry, models bucket, egress-only security group, `enable_retrain = false`), bootstrap rights, `aws-apply` inputs. Open: the first cloud run (owner, H78) and its result file.
- [x] T492 · Done 2026-12-04 (offline): ledger data lake. `arena.analytics.lake`, `arena site publish-lake`, four Athena SQL files in `analytics/athena/` (a test proves the same rows as the site's DuckDB queries), `infra/aws/lake.tf` (bucket, 7-day expiry of results, Glue catalog from one column map that a test keeps equal to the exported tables, Athena workgroup with a scan limit, saved queries; `enable_lake = false`), bootstrap rights, `aws-apply` input. Open: the first apply and one real query (owner, H78).
- [x] T493 · Done 2026-12-04 (offline): AWS cost on the site. `arena.lab.aws_cost` (one Cost Explorer request, cost per service, total and share of the cap), `arena lab aws-cost`, manual workflow `aws-cost.yml` (read-only, prints and uploads the JSON, commits nothing), a "What it cost" section on `aws.html` read from the newest `evals/results/aws-cost-*.json`. Open: the first run (owner or agent after an approval line, H78) and committing its result.
- [x] T494 · Done 2026-12-04 (offline): the shadow day as a Step Functions state machine. `infra/aws/state_machine.asl.json` (replay with bounded retries and a catch, a check that rows with probabilities came out, failure states), `infra/aws/pipeline.tf` (role, state machine, ExecutionsFailed alarm; the daily schedule starts it instead of the bare Lambda; `enable_pipeline = false`, needs `enable_shadow`), bootstrap rights, `aws-apply` input; tests prove every state is reachable and every task retries and catches. Open: the first apply (owner, H78).
- [x] T495 · Done 2026-12-04 (offline): the serverless llama.cpp arm (item 2). `apps/llm_lambda/handler.py` and `Dockerfile.llm_lambda` (pinned GGUF baked into an arm64 Lambda image), `arena.llm.lambda_llm.LambdaLLM` (reads REPORT lines), `arena.lab.lambda_bench` (cold start, billed GB-seconds, cost per 1,000 answers as an upper bound), `arena lab lambda-bench`, `infra/aws/llm_lambda.tf` (`enable_llm_lambda = false`, reserved concurrency 1, no public URL), `llm-lambda-bench.yml` (manual, steps `image` and `bench`), pre-registration `lab/prereg/serverless-llm-r1.md`. Run 2026-12-05 (owner said to run it): status `ran`, 15 of 24 answered (parse rate 0.625), p50 214 s per answer at 3,008 MB, cost per 1,000 answers about US$10.13 (x86 upper bound), whole bench about US$0.18. Result: `evals/results/aws-lambda-bench-r1.json`. Descriptive only; too slow to be useful at this memory size.
- [x] T496 · Done 2026-12-04 (offline): AWS page and docs (item 6). `aws.html` has a card per AWS part (state read from the switches and result files) and a state-machine diagram drawn by code from `state_machine.asl.json`; the "Cloud and platform" role card, the stack page and README name the new parts; explainer `docs/explainers/20-aws-platform.md` with ten questions; `docs/CODE_TOUR.md` stop 7b.
- [x] T497 · Done 2026-12-05 (offline): the gated improvement loop for the `agent` system prompt, adapted from OpenAI's agent-improvement-loop cookbook. Pre-registration `lab/prereg/agent-improve-r1.md` (splits by batch day: train `power-2026-10` 90 sampled, validation `power-2026-11a`, test weather and attention after 2026-11-15; gate: paired day-block Brier difference <= -0.005 and upper bound < 0.005, parse rate not more than 2 points lower, tokens <= 1.25x; at most 3 iterations; worst case about US$0.76, hard stop US$0.95). `arena.lab.improve_loop` (traces export, feedback computed from outcomes, checked proposals, candidate file `agent_system_vN.md` never over an existing file, gate, round, handoff, `LabResult`), reviewer prompt `agent_reviewer_v1`, `arena lab improve-loop` (`--dry-run` uses a fake model), `--agent-prompt NAME=VERSION` on `arena eval run` and `agent_prompts`/`trace_sink` in `arena.evals.run.run` (the live class and its version string are unchanged, tested), manual workflow `agent-improve.yml` (dry run by default), tests in `tests/unit/test_improve_loop.py`, explainer `docs/explainers/21-agent-improvement-loop.md`.
- [x] T498 · Done 2026-12-05 (paid run, owner OK H82): the paid round of `agent-improve-r1` ran from `main` (run 47560009320, hard cap US$0.80, spent US$0.1767). Verdict: no candidate passed the validation gate (3 iterations: 2 invalid proposals, 1 candidate `v10` rejected, validation Brier +0.0041 vs current, interval [-0.0049, +0.0131]); the test set was not used and nothing is merged. Result `evals/results/lab-agent-improve-r1.json`, card `docs/lab/agent-improve-r1.md`, LAB_BUDGET row added. A negative result, published as such (I8).
- [x] T499 · Done 2026-12-05 (offline): cost-quality Pareto frontier from the committed runs. `arena.lab.pareto` (points from `eval-*.json`, newest per set, variant and model; compared only within the same golden sha256 and size; frontier; SVG scatter), `arena lab pareto`, result `evals/results/lab-pareto.json`, card `docs/lab/pareto.md`, charts `docs/lab/pareto/*.svg`, tests `tests/unit/test_pareto.py`. Source: OpenAI cookbook "Optimizing Customer Support Agents for Cost and Quality" (read from the index only; its page is read again when a deeper use is built).
- [x] T500 · Done 2026-12-05 (offline, no model call): behaviour clusters of the agent's stored traces. Pre-registration `lab/prereg/macro-evals-r1.md` (written before the first run on the live ledger), `arena.lab.macro_evals` (behaviour features without the outcome, k-means seed 0 with k by silhouette, per-cluster loss share computed afterwards, names made by code), `arena lab macro-evals`, tests `tests/unit/test_macro_evals.py`. First run on the live ledger snapshot (218 scored `agent` forecasts): k=6, silhouette 0.479; H-MA1 yes (two clusters carry about 1.4 times their share of the loss) but H-MA2 **no**: those clusters are single domains (crypto, markets), so the pattern found is the topic, not a behaviour. Published as it is (`evals/results/lab-macro-evals-r1.json`, card `docs/lab/macro-evals-r1.md`). A version without the domain columns would be a new pre-registered round (r2), not an edit of r1.
- [x] T501 · Done 2026-12-05 (offline, no model call): tool evaluation in three layers. a: direct tests of each tool on a recorded golden as-of context (values, as-of news filter and cap, bad arguments and missing backends are error results, normal arithmetic); b: scripted fake-model loops through `AgentForecaster` (parallel calls beyond the limit refused, final prompt sent, an injected instruction in a tool result changes nothing, two unparseable answers are a skip); c: `arena.lab.tool_evals` audits the stored live traces (`arena lab tool-evals`, `evals/results/lab-tool-evals.json`, card `docs/lab/tool-evals.md`). First run on the live ledger snapshot: 702 trace lines, 703 calls, 0 rule violations; descriptive finding: `estimate_probability` failed in 55.8% of its calls and `search_news` in 82.1% (topics without data or no backend), which is where a tool fix would pay first. Tests in `tests/unit/test_tool_evals.py`.
- [x] T502 · Done 2026-12-05 (offline, no model call): claim-level evidence check. Pre-registration `lab/prereg/claims-r1.md` (grammar frozen before the first run on the live ledger), `arena.lab.claims` (date + metric + number in one clause, checked against the stored `daily` table the forecaster saw: supported / contradicted / unverifiable; electricity only), `arena lab claims` (`--sheet` writes the 30-claim label sheet), tests `tests/unit/test_claims.py`, result `evals/results/lab-claims-r1.json`, card `docs/lab/claims-r1.md`. First run on the live ledger snapshot: for `agent` 36 claims, 31 supported, 3 contradicted (8.8% of checkable), 2 unverifiable. Parser precision is **unknown** until the owner labels the sample (H83); known weakness: "about 377" against a stored 374.09 counts as contradicted (tolerance 0.5%), and word forms such as "peaked" are not matched. Changing either is a new round (r2), not an edit.
- [x] T503 · Done 2026-12-05 (offline, no model call): read-only SQL analyst over the ledger. Pre-registration `lab/prereg/sql-analyst-r1.md` and the 40-question golden set `evals/golden/sql-analyst-v1.jsonl` first; `arena.lab.sql_analyst` (guard on DuckDB's own parse tree: one SELECT, four allowed tables or CTEs, no table function, deny-listed functions, 200-row and 10-second limits, external access switched off), prompt `sql_analyst_v1`, `arena lab sql-analyst` (arm `oracle` = harness check; arm `api` only inside GitHub Actions), tests `tests/unit/test_sql_analyst.py` (29 attack strings rejected, golden references run, no leakage of the prompt examples into the golden set). Result `evals/results/lab-sql-analyst-r1.json`, card `docs/lab/sql-analyst-r1.md`: the oracle scores 40/40 on the live ledger snapshot, which shows that the harness and all 40 reference queries work and says nothing about any model. The model arms (API, local) have **not** run (H84).
- [x] T504 · Done 2026-12-05 (offline): USD per-run spending controller. `arena.llm.spend` (`SpendController`, `SpendLLM`): reserve the worst-case cost of a call (input estimate at the cache-write price, full output cap, times the attempts), refuse when spent + reserved + worst case would pass the cap (recorded as a `budget_exhausted` skip, never a silent value), settle to the cost of the reported usage (unknown usage stays charged at the worst case), refuse a model without a price row (I6), local models free. Wired as an optional `spend=` into `arena.evals.run.run` (outermost wrapper, outside the token guard) and into the improvement loop (`make_evaluator(spend=...)`; the live path of `arena lab improve-loop` now holds the cap inside every run, for the agent and the reviewer, not only between runs). Tests `tests/unit/test_spend.py` incl. a run that is row-for-row identical with an unreached cap and without any cap. Live forecasting is unchanged (no flag added).
- [x] T505 · Done 2026-12-05: pages and docs for T499 to T504. Role card "Evaluation engineering" (six cards now), stack page section, README bullet generated from the result files (`scripts/readme_sections.py`), explainer `22-evaluation-engineering.md` (ten questions), CODE_TOUR stop 7c, DECISIONS, PROGRESS. Not done: a Pareto SVG embedded in the Lab page (cards and SVGs are committed; the Lab page shows the result rows).
- [x] T503b · Done 2026-12-05 (offline): the SQL analyst model arm is ready to run: `arena lab sql-analyst --arm api --max-usd` (hard USD cap through `SpendLLM`, a refused or failed call is a recorded `error`, the row and its cost are added to `lab-sql-analyst-r1.json`), manual workflow `sql-analyst.yml` (default arm: free harness check). Owner approved the paid run in chat 2026-12-05 (H84); it is dispatched after PR #102 is merged.
- [x] T506 · Done 2026-12-06: facts for the decision-value study in `docs/SOURCES.md` (15-minute market time unit since 2025-10-01, 12:00 gate closure from a search summary, SMARD hourly = mean of four quarter-hours, BNetzA dynamic-tariff page). Not verified from the full pages: the exact text of EnWG 41a; the study does not depend on it.
- [x] T507 · Done 2026-12-06: legibility (handover PART 0 v2). Recruiter role cards use measured numbers (serving, Lambda, SQL analyst) and no "pending" text (test); the recruiter hero and the README lead with the euro result; the README SQL bullet no longer says "no model arm run yet"; menu: "Euro value" is a primary item and "Tech stack" moved to More (7 primary items); `scripts/docs_lint.py` (warn-only, in `make lint`); owner pack `docs/owner/` (`defend.md` with the five decisions, 20 questions and the `cheapest_hours` exercise, generated `cv_bullets.md`). Not built: the industry-mirror table (no company claim has a verified source yet, I5), the Lab "Featured 5" block and a German summary (needs a German speaker).
- [x] T508 · Done 2026-12-06 (offline): pre-registration `lab/prereg/decision-value-r1.md` (committed before the real run), `arena.decision` (cheapest hours, earliest hours, cheapest block, battery LP; tested against brute force), `arena.lab.power_profile` (hourly 13-quantile LightGBM, as-of features, leakage test), baselines yesterday / last week / 28-day mean.
- [x] T509 · Done 2026-12-06: `arena lab decision-value` ran on the cached SMARD data: `evals/results/lab-decision-value-r1.json`, card `docs/lab/decision-value-r1.md`, demo data `evals/decision/decision-value-r1-days.json`. H-DV1 met: `model_risk` beats yesterday's prices for the EV (+16.3 EUR a year [11.8, 21.1]) and the battery (+32.1 [23.8, 42.1]); heat pump difference includes zero. A backtest (I4).
- [x] T510 · Done 2026-12-06: page `value.html` (result table from the result file, browser demo for the EV and the heat pump; `site_ts/charging.ts` with a Node parity test against the Python scheduler; no storage, no third-party request). The battery is in the result table only (its LP has no browser twin).
- [x] T511 · Daily shadow plan (`decision_shadow`, flag off, scored after the auction, outside the ledger). Not built in this round (it adds a daily output; owner OK needed, see H85). Ready after the owner's OK. DROPPED by the owner 2026-12-17: scope freeze until the second read-out (T594); not built.
- [x] T512 · Done 2026-12-06: docs (explainer 24, DECISIONS, PROGRESS, CODE_TOUR, HUMAN_TODO H85 to H88).
- [x] T513 · Done 2026-12-06: control strings (`<|...|>`, `<think>`, `<tool_call>`) inside untrusted text are broken by a zero-width space before they reach the local model (`src/arena/llm/sanitize.py`, used in `llm/local.py` and `lab/finetune/format.py`). Plain text stays byte-identical (test), so no live prompt changes (I8). Idea from minbpe's `allowed_special` warning (docs/project/handoff/karpathy-repos.md, K0).
- [x] T514 · Done 2026-12-06: own transformer (`arena.lab.tsfm`: day-patch decoder-only model, three stages, `depth` dial, 446,520 parameters), prereg `lab/prereg/tsfm-own-r1.md`, real CPU run with three seeds, result `lab-tsfm-own-r1.json`, card. Pinball 7.262 against 8.299 for LightGBM (H-TS1 met), 80% coverage 71.9% against 79.8%, a tie in euros. Evaluation only; no live forecaster (a flag-off `tsfm_own` forecaster was not built because the daily-profile task has no ledger form).
- [x] T515 · Done 2026-12-06: capped autoresearch-style search (`arena lab autoresearch`, Muon optimiser written by us, seeded search, 30 of 216 trials, one test scoring, `results.tsv`, progress chart). Validation gain 0.321, test gain -0.031 [-0.290, 0.227]: H-AR1 not met, selection optimism published.
- [x] T516 · Done 2026-12-06: the transformer's forward pass in plain TypeScript on `value.html` (`site_ts/tsfm.ts`, weights file from the site build), parity with PyTorch below 1e-4 (Node and Python tests), no request outside the site.
- [x] T517 · Done 2026-12-06: tokenizer study (`arena.lab.tokenizer_study`, result `lab-tokenizer-study-r1.json`): every digit is its own token in the real Qwen tokenizer. The prompt-format arm (`number-format-r1`) was not run: it needs a CPU-runner run of the free local model and was left out of this PR.
- [x] T518 · Done 2026-12-07: tiny forecasting GPT from scratch (`arena.lab.nanoforecaster`, 0.51 M parameters, byte-level, LM pretraining then Yes/No margin finetune and Platt calibration, `lab/prereg/nanoforecaster-r1.md` written first, test sets scored once). Result `evals/results/lab-nanoforecaster-r1.json`, card `docs/lab/nanoforecaster-r1.md`: it is WORSE than the base rate (October 0.2346 vs 0.2255, difference not distinguishable from 0; November 0.2631 vs 0.2030, interval above 0), as the preregistration expected. Evaluation only, no forecaster.
- [x] T519 · Done 2026-12-06: owner learning path `docs/owner/learning-path.md` and three exercises with failing tests in `exercises/` (outside `make check`; the owner implements them, H-item in HUMAN_TODO).
- [x] T520 · Done 2026-12-06: docs and pages for T513 to T522: explainers 25 and 26, a seventh recruiter card "Models from scratch" with numbers read from the result files, stack page section, README bullet, CODE_TOUR stop 9, defend.md, CV bullets.
- [x] T521 · Done 2026-12-06: the Lab page "Start here: five experiments" (`arena.site.featured`), each line built from a result file.
- [x] T522 · Done 2026-12-06: off-policy evaluation and a contextual bandit (`arena.lab.ope`, `arena lab ope`, prereg `lab/prereg/ope-r1.md`, result `evals/results/lab-ope-r1.json`, card, explainer 26). IPS, SNIPS, DM and cross-fitted DR checked against the full-information truth of the ledger; H-OPE1 to H-OPE3 met; DM had the lowest RMSE, LinUCB did not beat the best single arm. Evaluation only, no live change.
- [x] T523 · Done 2026-12-07: GitHub profile visuals: generated banner and two project cards in light and dark (`arena.site.profile_cards`, `scripts/profile_readme.py`), served by the site build under `/profile/`, README rebuilt around them (under 7 KB), owner steps in `docs/profile/OWNER_STEPS.md` (pins, bio, old repos). Nothing pushed to the profile repository.
- [x] T524 · Done 2026-12-07: model-health panel on the Status page (`arena.ops.model_health`: PSI of forecast probabilities, Brier change and calibration gap, last 14 days against each forecaster's own history; warn-only, never fails a run).
- [x] T525 · Done 2026-12-07: industry-mirror table on the recruiter page (`site_content/industry_mirror.json`, `arena.site.industry`): six published works (DeepAR, Chronos, TimesFM, Uber DeepETA, doubly robust evaluation, LinUCB), each read from its own page on 2026-12-07 (docs/SOURCES.md), with one number per row from a result file. Rows without a verified source were not added; no company or employer claims beyond the cited papers.
- [x] T526 · Done 2026-12-07: what-if sliders on `value.html` ("Forecast with our own transformer"): shift, scale and number of recent days changed, forecast re-run in the browser; `perturb` in `site_ts/tsfm.ts` equals the Python reference `evaluate.what_if` (Node parity test). The local forecasting game already exists on `play.html`, so it was not duplicated.
- [x] T528 · Done 2026-12-07: SQL explorer on `data.html` (sql.js 1.17.0 self-hosted, `data/record.sqlite` written by the site build, SELECT-only guard in `site_ts/explore.ts`, loaded on click, nothing stored, no outside request; `tools/a11y/sql.js`; DECISIONS 2026-12-07).
- [x] T527 · Done 2026-12-07: residual transformer over LightGBM (`arena.lab.residual_tx`, Uber DeepETA pattern, 70,541 parameters, `lab/prereg/residual-tx-r1.md` written first, test year scored once). Result `evals/results/lab-residual-tx-r1.json`, card `docs/lab/residual-tx-r1.md`: NOT better than LightGBM. Pinball gain -0.147 [-0.475, 0.174] (no gain); in euros the EV plan is the same (-0.3 EUR/year [-2.2, 1.8]) and the battery plan is worse (-29.0 EUR/year [-37.9, -21.3]). Published as it is; evaluation only, no forecaster.
- [x] T529 · Done 2026-12-07: `agent_committee` skeptic cut off at 1,024 tokens (7 of 15 sampled questions on 2026-12-07 ended "skeptic failed: no JSON object"): `GuardedLLM` clamped every call to `ARENA_LLM_MAX_OUTPUT_TOKENS` (1,024 in `morning.yml`), so the T429 limit of 2,048 never reached the model. New `Caps.output_ceiling` (`ARENA_LLM_OUTPUT_CEILING`, default 2,048) lets a caller that asks for more get up to the ceiling; callers that ask for less are unchanged; the daily token cap stays the cost guard. The home page spotlight card now lists each forecaster without a bar with its recorded reason (`not_sampled`, `error`, ...) instead of a bare dash. To read after the next real morning run: committee error count and the skeptic `stop_reason`.
- [x] T532 · Done 2026-12-07: website redesign stage 1 of 6 (`docs/project/handoff/website-redesign.md`): warm-paper palette with one teal accent, calm dark theme, no gradients, glow or shadows, 4 px radius, plain-text labels instead of pills, Source Serif 4 headings (self-hosted variable font, 51 KB, OFL, sha256 pinned), tabular figures; screenshots in `docs/site-screenshots/stage1/`. Stages 2 to 6 (nav and names, home, results and about, lab and charts, writing) follow as T533 to T537, one PR each.
- [x] T533 · Done 2026-12-07: colours back to the previous blue design at the owner's request (`style.css` restored; serif headings, tabular figures and plain labels from T532 kept); stages 2 to 6 continue on the blue base; screenshots in `docs/site-screenshots/stage1b/`.

## Part 10 · Big-tech interview plan: experienced-hire ML / AI engineer, India and Germany (owner request 2026-12-15; plan in the PR description)

- [x] T540 · Done 2026-12-15: README front cut to one screen (five one-line "What I built" items, generated "How this was built" block; the long list moved under "What I built, in detail"); test keeps the first screen at most 45 lines and 560 words.
- [x] T541 · Done 2026-12-15: recruiter page now aimed at experienced hires (`recruiters.html`: work experience from `site_content/profile_cv.md` first, owner facts shown only when filled); the Werkstudent version kept as `recruiters-student.html`.
- [x] T542 · Done 2026-12-15: "How this was built" (`scripts/authorship_stats.py --collect` from `git log` and `docs/project/`, `docs/data/authorship.json`, `docs/HOW_THIS_WAS_BUILT.md`, card on the recruiter page, README block); `--check` without git.
- [x] T543 · Done 2026-12-15: two CV drafts from `profile_cv.md` (`docs/owner/cv-ml-engineer-india.md`, `cv-ml-engineer-germany.md`) through `scripts/cv_bullets.py`, project lines read from result files.
- [x] T544 · Done 2026-12-15: the 50 lab results grouped under five areas (`arena.lab.results.LAB_GROUPS`) on `lab.html` and in the README lab table; a test fails if a result has no area.
- [x] T545a · Read-out r1 (30 official days) under `lab/prereg/live-readout-r1.md`: run `make reproduce-report` on the day, publish the result as found (split from T545 on 2026-12-17 so that Part 14 can wait for r1 alone; the day is the 30th resolved official day counted from the ledger, not from the calendar). Done 2026-12-28 on ledger commit `922926df`: 2026-11-23 to 2026-12-23, 420 common questions, no question open; `agent` against `ml` +0.0063 [-0.0079, +0.0208], no difference shown.
- [ ] T545b · Read-out r2 (60 official days) under `lab/prereg/live-readout-r1.md`: run `make reproduce-report` on the day, publish the result as found (deps: T545a)
- [x] T546 · Done 2026-12-15: read-out pre-registered (`lab/prereg/live-readout-r1.md`, committed before any read-out): agent against ml primary, Holm over the topic family, pending until the window is full.
- [x] T547 · Done 2026-12-15: `arena.analytics.readout` (fixed window, common set, paired day-block bootstrap and DM, Holm) and the technical report (`scripts/tech_report.py`: `docs/report/forecast-arena-report.md`, PDF, `readout.json`; a test fails on a number not in the result file), `make reproduce-report`.
- [x] T548 · Done 2026-12-15: batch endpoint `POST /predict/power/batch` and `OnnxPowerModel.probabilities` (equal to the one-by-one path in a test).
- [x] T549 · Done 2026-12-15: serving load test pre-registered (`lab/prereg/serve-load-r1.md`) and run (`scripts/serve_load.py`, `evals/results/serve-load-r1.json`, card `docs/lab/serve-load-r1.md`): H-S1 met, H-S2 not met, H-S3 met; manual `serve-load.yml` for a runner copy.
- [x] T550 · Done 2026-12-15: ledger timings (`scripts/ledger_timing.py`, `evals/results/ledger-timing-r1.json`) and `docs/DESIGN.md` (design-doc form, numbers checked against the result files by a test). T482/T485 code items not built: the measured data path is a small share of the job (DECISIONS).
- [x] T551 · Done 2026-12-15: `exercises/core/` (hash-chained ledger, Brier and day-block bootstrap, as-of gateway): specs and failing tests for the owner, outside `make check`.
- [x] T552 · Done 2026-12-15: `scores` contribution rules and open issues re-read (SOURCES), three small candidates in `docs/upstream/scores-candidate.md`; opening them is the owner's (H40).
- [x] T553 · Done 2026-12-15: interview and application pack: `docs/interview/ml-system-design.md` (six walk-throughs), `star-stories-work.md` (owner fills the facts), `docs/owner/weekly-plan.md`, `applications.csv`, `referral-kit.md`, `targets.md` header; serving numbers in `docs/interview/numbers.md`.

## Part 11 · Hugging Face: the record, our models and one live Space (owner request 2026-12-16; brief `docs/project/handoff/huggingface.md`)

- [x] T554 · Done 2026-12-16: `HUMAN_RE` accepts `H\d{2,3}`; `summarise()` split out of `main()` (output on the real files unchanged); first test of the script `tests/unit/test_status_script.py` (a ticked H100 unblocks its task).
- [x] T555 · Done 2026-12-16: Hugging Face pages, terms and content policy read into `docs/SOURCES.md`; SPEC 17.z; DECISIONS; `requirements/hub.txt`; `Settings.hf_namespace` and `hf_links` with empty-value handling and tests.
- [x] T556 · Done 2026-12-16: `arena.hub` (`policy`, `dataset`, `cards`) and `arena hub build-dataset|check-extension|check-card`: tables through `analytics.sql`, standings through `build_api` and `scoring.boards` (equal to the site's `leaderboard.json`), labelled estimates of gate-open topics, `derived/forecasters.json`, `MANIFEST.json` (ledger commit, last chain hash, row counts, content hashes, file hashes, redactions), generated card with the SPEC 10 wording; default-deny values (crypto, attention); `check-extension` refuses a rewound ledger, fewer rows or a lower policy version. Tests `tests/unit/test_hub_dataset.py` (13).
- [x] T557 · Publish the record: workflow `hf-publish.yml`, target `dataset` (deps: T556; needs: H96). Do: keyless job (Trusted Publisher, no secret, no `environment:`) after `morning`, `evening` and `resolve` succeed and by dispatch with `dry_run` default true; the first step stops when the `ledger` head equals `ledger_commit` in the Hub MANIFEST; code from `stable` on the automatic path; verify, build, `check-extension`, then one `hf upload` commit without deletions; `scripts/smoke_hub.py`; workflow policy test. Done when: a dry run from `main` prints the plan, a real run publishes, the viewer shows four subsets, `MANIFEST.json` on the Hub matches the ledger's seal, a second run stops at its first step. Progress 2026-12-16: `hf-publish.yml` target `dataset` (keyless, no `environment:`, first step stops when the Hub copy holds the ledger head, `stable` on the automatic path, verify, build, `check-extension`, one upload without deletions), `scripts/hub_commit_message.py`, `scripts/smoke_hub.py`, policy test `tests/unit/test_hf_workflows.py`. A dry run needs the variable and `main`. Done 2026-12-16: published at ledger commit `022dda2` (run 49810528159; 1,312 questions, 8,003 forecasts, 1,207 resolutions, 8,795 skips); Hub `MANIFEST.json` names the `ledger` head; viewer lists four subsets; a second real run stopped at its first step (run 49813373693).
- [x] T558 · Model folders and cards: `arena hub build-model` (deps: T555). Do: `hub/manifest.json`; cards with YAML metadata generated from the pin, the lineage record and the result files (`--check`); safetensors export of `tsfm-own-r1`; deny list (distilled student and labels until H62). Done when: offline tests pass: hash mismatch refused, denied artefact refused, card numbers equal the result files, safetensors output equals the `.pt` output (in the CI extras job, which already installs torch and safetensors). Done 2026-12-16: `hub/manifest.json` (four repositories, deny list), `arena hub build-model` and `list-models`, generated cards; tsfm safetensors export checked tensor by tensor; GGUF asset is fetched in CI (T559).
- [x] T559 · Publish the models and the fine-tuning set (deps: T557, T558). Do: targets `models` and `sft`: fetch the `lab-qlora-r1` release assets, verify sha256 against `lab/artefacts/llm_local_ft.json`, publish adapter, GGUF, `tsfm` and `lab/data/forecast-sft/`. Done when: every file's sha256 on the Hub equals its pin, the adapter is listed under its base model, each card links the dataset, the result and the repository. Progress 2026-12-16: targets `sft` and `models` in `hf-publish.yml` (release assets fetched with `gh release download`, every file checked against its pin by `arena hub build-model`, one upload per repository, `smoke_hub.py lab` compares the Hub content with the pins). Done 2026-12-16: `forecast-arena-sft` (run 49811923302) and the three model repositories (run 49812672214) published; `smoke_hub.py lab` found every file equal to its pin.
- [x] T560 · Space core, tested offline (deps: T556). Do: `arena.hub.reader.HubBenchmark` over a built dataset folder with the four methods of `mcp_server.Benchmark` (reuses `check_sql`, locked DuckDB); `estimate_probability` (reuses `lab.estimates`, gate, label); replay scorer behind the `Scorer` protocol with a fake for tests. Done when: tests prove `HubBenchmark` and `Benchmark` agree on the e2e ledger, a closed topic is refused with its measured reason, a failed model call is shown as an error and never as a number (I6). Done 2026-12-16: `arena.hub.reader.HubBenchmark` (rows and leaderboards written at build time by the MCP server's own functions, `derived/questions.json` and `derived/leaderboards.json`; SQL over the published Parquet with the same guard), `estimate_probability` with refusals, `arena.hub.replay` (Platt maps read back exactly from the recorded validation scores, never fitted).
- [x] T561 · Space app: Gradio, ZeroGPU, MCP (deps: T560). Do: `apps/hf_space/` (`app.py`, `README.md` with the Space metadata, `requirements.txt` that installs this package at one commit); the tabs, tools and footer of brief section 4; one base model in memory with the adapter switched on and off; a short declared GPU `duration`; a re-read of the dataset when the Hub MANIFEST changes; CI job `space` with a fake model, no torch, no network. Done when: the job builds the app and calls every handler, the MCP schema lists exactly the five tools, a test keeps the notice wording equal to the site footer, `apps/hf_space` is in `CI_COVERED`. Done 2026-12-16: `apps/hf_space/` (app, Space README metadata, exact pins); CI job `space` on `requirements/space.txt` runs every handler with a fake model and launches the app on localhost: the MCP schema lists exactly the five tools; footer notice read from the site template and tested word for word; package copied in by the deploy step instead of pip (pin conflict, DECISIONS).
- [x] T562 · Deploy the Space (deps: T561, T559). Do: target `space` (uploads `apps/hf_space/` with the package pinned to the commit; a deployment copy, so deletions are allowed here only); `scripts/smoke_space.py` (running, notices present, MCP schema, one SQL call). Done when: the Space runs on ZeroGPU, the smoke passes, an MCP client lists the tools, the replay answers for a test row. Progress 2026-12-16: target `space` in `hf-publish.yml` (`scripts/hub_space_folder.py` copies the app and the package at one commit, `--delete "arena/**"` only there); `scripts/smoke_space.py` (notices, Imprint and Privacy links, MCP schema of five tools, one SQL call), tested against the app launched on localhost in the CI job `space`. 2026-12-16: dry run green (run 49813048752); the real upload was refused because `short_description` was 67 characters (the Hub allows 60); shortened with a test. The next real run (49820592222) was refused again: the new text held a colon, which the Hub parses as invalid YAML; the colon is gone and the test now parses the header with PyYAML. The real run 49830166259 uploaded the Space, which then stopped in `CONFIG_ERROR` (torch 2.15.0; ZeroGPU accepts at most 2.13.0); the lock is recompiled with 2.13.0, with a test. Run 49839573894 then failed in the Space build: the platform installs `spaces==0.52.1` next to our `spaces==0.53.0`; our pin is removed, with a test (PR 122). Run 49846832361 built, then the app stopped at start-up: PEFT loaded the adapter onto "cuda", which ZeroGPU has only inside a `@spaces.GPU` call; the adapter is now read on the CPU, with a test (PR 124). Run 49859878050: the Space runs on ZeroGPU, smoke green, the MCP schema lists five tools. The replay: signed out, refused for allowance (`ZeroGPUQuotaExceeded`); signed in (owner), `RuntimeError`, the input embedding still on the CPU inside the GPU call (container log); start-up now moves what the load left off "cuda", with tests (PR 125). Run 49872630950: start-up moved nothing (everything reports "cuda" there) and the signed-in replay failed the same way; the move now also runs inside the GPU call, with a test (PR 126). Run 49912530863: the move inside the call worked, then the 4-bit forward failed in bitsandbytes (`invalid argument to getCurrentStream`), the third 4-bit failure; the Space now follows brief trap 5: fp16, the replay refuses until the runtime's own calibration run (552 validation rows, both arms, record and maps committed; H105) exists, with tests. PR 128 merged; run 49921779467 deployed fp16. H105 (owner, signed in): all 1,104 margins were 0.0; record discarded. Root cause, confirmed in the `spaces` 0.52.1 source: the model was passed into the GPU call as an argument, which ZeroGPU pickles, so the worker got zero-filled copies; this also explains every earlier failure. Fix: the model in module state, GPU functions take strings only, all-zero logits are an error, a calibration with constant margins is refused; the Space returns to the recorded runtime `nf4` (tests). PR 129 merged; run 49934587097 deployed `nf4`. Done 2026-12-16: the owner's signed-in replay of `power-max_gt-DE_LU-2026-10-02-v1` returned both arms (base margin 1.4375, the recorded value; adapter margin -0.2656 against -0.2734 recorded, probability difference 0.0051). That row was seen before T563's pre-registration, which must say so.
- [x] T563 · Measure the Space: pre-registered parity and latency (deps: T562). Do: `lab/prereg/hf-space-r1.md` before any measurement: agreement of the GPU path with the recorded per-row scores of `lab-qlora-r1` (limit 0.005, as `arena lab ft-parity`), the calibration rule of brief trap 5, cold start, warm p50 and p95 on 24 fixed rows, SQL tool latency; `scripts/space_bench.py` runs signed out from a GitHub runner and, if the GPU call is refused for allowance, once by the owner signed in (the result says who ran it); result `evals/results/hf-space-r1.json`, card, one row in the serving comparison. Done when: result and card committed, verdicts published as found; the Space shows the parity verdict beside the number, met or not. Progress 2026-12-17: `lab/prereg/hf-space-r1.md` committed and pushed first (`48c1103`); `arena.hub.bench` (row rule, `finalize` with `ft_parity.compare`), the Space panel that runs the 24 rows signed in (DECISIONS 2026-12-17: browser, not a token script), `scripts/space_bench.py` (`sql`, `finalize`), tests; H106. Merged (PR 131) and deployed (`hf-publish.yml` run 49946506564, target `space`, commit `011d52d`). SQL half: run once, signed out, at 01:01 UTC on 2026-12-17 by the Hugging Face session (`evals/results/hf-space-r1.sql.json`, commit `5549f94`, brought into PR 132 unchanged); a second run by the Part 14 session at 02:00 UTC was reverted, the first counts. 2026-12-17: the owner moved T563 to the Part 14 session (PR 132). H106 done 2026-12-17: the owner's signed-in run, 23:49:43 to 23:49:58 UTC, 24 rows, none failed (`evals/results/hf-space-r1.raw.json`, the file as the Space wrote it). `scripts/space_bench.py finalize` (recorded scores downloaded and checked against their SHA-256 pin): adapter met (Brier loss 0.0007, limit 0.005), base met (0.0); warm p50 0.441 s, p95 0.599 s; SQL p50 0.758 s, p95 0.952 s. Found and reported, not relabelled: the Space process had served `gpu_calls_before` = 25 GPU calls before the run, so it was not the first GPU use after the deployment and the cold start was not measured; `finalize` now names the first call `first_call` (3.78 s) and leaves `cold_start` empty unless the count is 0, as the pre-registration defines (DECISIONS 2026-12-17, T563 deviation). Result `evals/results/hf-space-r1.json`, lab record `evals/results/lab-hub-space-r1.json` (not `hf-...`: that prefix is the Hugging Face credit ledger), card `docs/lab/hf-space-r1.md` and the serving row generated by code. Left: the Space shows the verdict only after a redeploy from `main` (`scripts/hub_space_folder.py` reads it from the result file), so after this PR is merged the agent starts `hf-publish.yml` with target `space` (standing approval 10) and checks the GPU tab's text. Done 2026-12-18: PR 135 merged; `hf-publish.yml` run 50194953533 (target `space`, commit `cb2de12`) deployed; the Space's `space_config.json` and its running GPU tab read "Checked against the recorded run (hf-space-r1): adapter met (Brier loss 0.0007 on 24 rows, limit 0.005); base met (Brier loss 0.0 on 24 rows, limit 0.005)." beside the replay; "Not yet checked" no longer appears.
- [x] T564 · Open-weights arm: pre-registration and code, no paid call (deps: T555). Do: `lab/prereg/hf-open-r1.md` (models picked by a written rule from `GET /v1/models`: open licence, knowledge cutoff before the first test day, price limit; exact model and provider ids pinned; arm `llm_context` on frozen golden sets; primary comparison with Claude Haiku 5.5 on the same questions, paired day-block bootstrap); price rows with source and date; `SpendLLM` cap; a separate Hugging Face credit limit outside the US$6.50 lab limit; FakeLLM dry run. Done when: prereg committed before any call, dry run green, a budget test covers the separate limit. Done 2026-12-16: `lab/prereg/hf-open-r1.md` with the candidate snapshot; `arena hub open-eval` (`--fake` dry run green: 6 runs, 630 answers, no skips); price rows; `hf-*.json` credit limit kept off the lab budget (tests).
- [!] T565 · Run the open-weights arm (deps: T564; needs: H97). Do: workflow `hf-open-eval.yml` (manual; secret `ARENA_HF_INFERENCE_TOKEN` sent to router.huggingface.co only; hard cap US$0.80); result `evals/results/hf-open-r1.json`, card, budget row. Done when: result and card committed, every pre-registered verdict published whatever it shows. Progress 2026-12-16: `hf-open-eval.yml` (manual, `fake` default true, the secret only in the run step, cap at most US$0.80). BLOCKED(needs H97)
- [x] T566 · GPU serving arms on Hugging Face Jobs (deps: T555; needs: H97). Do: a dated amendment to `lab/prereg/serving-r2.md` before the first job (it names Colab and no cost: the host becomes Hugging Face Jobs, same GPU class, paid from the included credit); one job per engine on `t4-small` with a 45-minute timeout (the timeout is the cost cap): a `uv` script, or the engine's official image, that installs this repository at one commit, runs `arena lab serve-bench` and prints the result JSON between markers; TensorRT-LLM is started only if its current support list names the GPU, otherwise `not_runnable` is recorded as pre-registered; the exact owner commands and their highest cost in H97; results into the `serving-r2` card. Done when: a result or `not_runnable` per engine is committed; T479b is ticked with a pointer to this task (H73 stays the owner's to tick). DROPPED by the owner 2026-12-17: scope freeze until the second read-out (T594); not built, no job started, no credit spent.
- [x] T567 · Site, README and recruiter proof (deps: T562). Do: links to the Space, the dataset and the models, shown only when `ARENA_HF_LINKS=1` (plain links, no embed, no request to huggingface.co from any page); both variables passed to the four workflows that build the site (`morning`, `evening`, `resolve`, `weekly`), the flag as `${{ vars.ARENA_HF_LINKS || '0' }}`; a "Hugging Face" row in `PROOFS`; stack page section; one "try it live" line inside the README first screen; privacy section and COMPLIANCE row; RUNBOOK section. Done when: site tests, a11y, link check, the honesty test and the README check are green. Progress 2026-12-16 (built ahead of T562 at the owner's request): `arena.hub.links` from `hub/manifest.json`; stack page section (always, with the GPU tab's honest status) and links on the stack, data and privacy pages only when `ARENA_HF_LINKS=1`; both variables in `morning`, `evening`, `resolve`, `weekly`; PROOFS row; README line; draft privacy section; COMPLIANCE row; RUNBOOK section; H104. Done 2026-12-16 after T562: the stack page states the GPU tab as it now works (signed-in visitors, 4-bit); the links stay off until H104.
- [ ] T568 · Numbers and words for interviews (deps: T567, T600). 2026-12-17 (Part 14): waits for T600, which moves the owner's notes out of the public tree; the owner-only outputs below (`docs/interview/`, `docs/owner/`) then go to a git-ignored directory. Do: `scripts/hub_stats.py --collect` (downloads and likes from the public Hub API into `docs/data/hub_stats.json`; `--check` offline); generated CV lines; `docs/interview/numbers.md`; explainer `docs/explainers/28-hugging-face.md` with ten questions; `docs/owner/defend.md`, CODE_TOUR stop, PROGRESS summary. Done when: every `--check` is clean and `make check` is green.
## Part 12 · README, website and code polish for big-tech reviewers (owner request 2026-12-15; plan `docs/project/handoff/readme-site-code-polish.md`)

Renumbered on 2026-12-16 from T554 to T576 (owner items H95 to H98) to T569 to T591 (H100 to H103), because the Hugging Face part merged first with the same ids; the commits of this part keep the old numbers in their messages (old id + 15 = new id).

- [x] T569 · Done 2026-12-15: plan saved under `docs/project/handoff/`, DECISIONS entry, H100 to H103, `scripts/golden_hash.py` (ledger and site hash of the offline run; two seeds give the same hashes). Done when: two runs with different `PYTHONHASHSEED` print the same two hashes.
- [x] T570 · Done 2026-12-15: `race_data` plots only the headline group (`COMMON_GROUP`), home and topic pages; texts say so; late-joiner test. Done when: late-joiner test passes; the chart is drawn on the e2e home page.
- [x] T571 · Done 2026-12-15: owner interpretation shown only when written; e2e scan for placeholders; LLM chart labels off the reference line; long words wrap (lab was 642 px wide at 390 px); board tables use display names and 3 decimals (`score`, `signed`, `plain_ids` filters); the offline site build now includes the lab results, which surfaced and fixed in-text links without underline, Pareto chart text at 5.6 px and labels outside the picture; `golden_hash.py` pins `code_sha`. Done when: built-site scan test passes.
- [x] T572 · Done 2026-12-15: `SECURITY.md`, `CHANGELOG.md` (by phase), PR template with the integrity checks, bug issue form, `docs/README.md` (index by reader). Done when: files exist; `docs_lint` clean.
- [x] T573 · Done 2026-12-15: twelve records in `docs/adr/` with an index, from DECISIONS with original dates; link test `test_adr.py`. Done when: every code and test link resolves.
- [x] T574 · Done 2026-12-15: README 160 lines, no `<details>` (pitch, chart, generated answer sentence, problem, diagram and four decisions linked to ADRs, four-row generated results table, run it with `make demo`, code map and five files, numbers, limits, authorship); detail moved to `docs/lab/README.md`, `docs/USAGE.md`, `docs/README.de.md`, `docs/DATA.md` with links rewritten; no dated live numbers; tests badge 1800+ and a check that fails on a 20% gap. Done when: at most 200 lines; `readme_sections.py --check` clean; badge check fails on a 20% gap.
- [x] T575 · Dependency rule, module moves, `tests/unit/test_architecture.py`. Done when: no core-to-site and no live-to-lab import; golden hashes equal.
- [x] T576 · `build_site` split into `arena/site/pages/` with `SiteContext`. Done when: `build_site` at most 60 lines; golden hashes equal.
- [x] T577 · Five-item menu, "All pages", sitemap, robots, canonical, descriptions. Done when: one test each; CSP test passes.
- [x] T578 · `arena.site.markdown` and the six engineering notes. Done when: number test passes.
- [x] T579 · "About me" page. Done when: budget 2,800 / 6,000 px.
- [x] T580 · Four role pages and the `recruiters-ml.html` stub. Done when: every row link resolves.
- [x] T581 · Lab index and one page per experiment. Done when: old anchors land; lab budget met.
- [x] T582 · Home and long pages; `tools/a11y/budget.js`. Done when: budgets met inside `make a11y`.
- [x] T583 · Chart style, opening sentences, print stylesheet, screenshots.
- [x] T584 · `cli/lab_cmds.py` split by area. Done when: command-tree snapshot equal.
- [x] T585 · Long functions; ruff `C901`, `PLR0915`, `PLR0913` with a named list. Done when: golden hashes equal.
- [x] T586 · Strict mypy for the core, `scripts/quality_report.py`. Done when: strict mypy passes for the core.
- [x] T587 · Wider ruff families. Done when: `ruff check` clean, no blanket ignore.
- [x] T588 · Property-based tests for seven invariants.
- [x] T589 · `tests/unit/` in folders, `tests/README.md`. Done when: same collected test count. Fallback taken (DECISIONS 2026-12-16): files stay flat because a pre-registration and a result file cite their paths; `tests/README.md` has a generated map by package.
- [x] T590 · Composite setup action, SHA pins, dry run of `morning.yml`. Done 2026-12-16: 104 uses pinned to SHAs, one shared setup action; dry run from the branch green (run 49793504753; the first one, 49699360861, failed only because its health step read the real ledger before that day's batch was sealed).
- [x] T591 · Explainer 28, PROGRESS, ROADMAP, PR ready. Done 2026-12-16: PR 115 out of draft; `main` (Hugging Face part) merged in, ids renumbered, its new code brought under the layer rule, wider lint and SHA pins.

## Part 13 · Site look: light and blue, after the owner's DataPilot site (owner request 2026-12-16; plan `docs/project/handoff/website-datapilot-look.md`)

- [x] T592 · Restyle the whole site in the DataPilot look: new light and dark colour tokens with four soft tints, light tinted home and recruiter heroes, white header with a blue current-page marker, blue buttons, tinted tags, Plus Jakarta Sans and DM Sans self-hosted in place of Source Serif 4, new brand mark, favicon, theme-color and og.png. Presentation only: no wording, number, URL, element id or series colour changed. Done when: `test_site_font.py` pins both fonts; site tests and `scripts/colour_check.py --check` pass; `make a11y` green (0 serious or critical violations on 105 pages in both themes, layout, play, SQL, budgets); hero text and every tint pair at least 4.5:1 in both themes (lowest 5.0:1, DECISIONS). Done 2026-12-16: all of these pass. `make check` in the cloud container stopped at two `mypy` unused-ignore notes in `lab/tsfm/muon.py` and `lab/residual_tx.py` and 16 unit tests that need torch, yaml, tokenizers or pytz; the same ones fail without this change, CI has those packages.
- [x] T593 · Owner follow-up to T592 (2026-12-16): remove "M.Sc. Data Science student" and "Open to relocating anywhere in Germany" everywhere they come from (`site_content/profile_cv.md`, `site_content/recruiter_facts.json`, the banner role in `scripts/profile_readme.py`; README, profile README, banners and the generated CV drafts regenerated), and no purple anywhere: sky and slate tints instead of violet, teal AI bars, rose attention topic, AI agent `--s4` navy / pale ice and agent with skills `--s16` olive / sand. Done when: the phrases are absent from the built site (test); the purple grep in DECISIONS is empty; `scripts/colour_check.py --check` passes with a better worst pair; every new text pair at least 4.5:1; `make a11y` green. Done 2026-12-16: all pass (worst colour-blind pair 15.7, was 12.1; lowest new contrast 4.6:1).
- [x] T606 · Owner request (2026-12-17): refresh the README after the site restyle and recent code, without pre-empting T599. Do: live-site badge in the site accent; `docs/img/home.png` regenerated with `scripts/screenshots.py` from the public ledger; the diagram names CoinGecko, GDELT and the Hugging Face publish path; the code table lists `src/arena/hub/` and `apps/`; one sentence on how the site is built; counts regenerated by `authorship_stats.py`, `quality_report.py` and `readme_sections.py`; crypto and Hugging Face in `docs/README.de.md`. Done when: the three `--check` scripts pass and the README tests pass. Done 2026-12-17: all pass; screenshot of the light blue site from ledger commit of that day.

## Part 14 · Focus: publish the read-outs, then smaller and deeper (owner approved 2026-12-17; plan `docs/project/handoff/focus-2026-12-17.md`)

Order (revision 4 of the plan, 2026-12-17, DECISIONS): T482, T485 and T602 done. T545a and T601 on the day the ledger allows. Then T607, the table of T595, T603, T604. Then T597 (H108), T598, T599. T594 done 2026-12-17 (H107); T596 with H112. With H109: T600. After the second read-out (T545b): T605 (H110). Nobody changes `src/arena/ops/jobs.py` before T545b is published, nor the forecaster set before T545a. Measures for 2027-03-31: both read-outs published, no missed batch in 30 days, the live set is the list the owner approves in H112 (ten or fewer; 16 wrote forecasts on 2026-12-17), five navigation entries. Rules added in revision 4: a short session report in `PROGRESS.md` at the end of every session; text that leaves the repository under the owner's name is drafted as a fact sheet; no proposal to delete, duplicate, transfer or re-create a Hugging Face Space or dataset.

- [x] T594 · Scope freeze (needs: H107). Do: record in `DECISIONS.md` that until the second read-out there are no new forecasters, lab experiments, cloud services or site pages beyond this part; close T487, T511 and T566 with the repository's convention for tasks that are not built (`[x] ... DROPPED by the owner <date>: <reason>`). Done when: `python scripts/status.py` no longer lists T487, T511 or T566 as open. Done 2026-12-17: the owner approved the freeze in chat (H107 ticked); DECISIONS 2026-12-17 records it; T487, T511 and T566 closed as dropped; the retirement-list approval moved to H112 for T596.
- [ ] T595 · Measure before reordering the morning job (deps: T545a). Changed 2026-12-17 (second issue of the plan, DECISIONS): the earlier version moved the core forecasters ahead of the experimental ones in `_forecast_batch` (`src/arena/ops/jobs.py`). The public record does not show the failure that would justify that change: in the 24 official forecast files up to 2026-12-17 (15,507 records) no record carries the stop of the `EXPERIMENT_GUARD` (`run_time_budget`); of the 183 recorded morning runs the longest took 45.7 minutes and none that started before the lock ended later than 08:37 UTC; the one day without a batch (2026-11-24) started at 12:27 UTC, after the lock (figures of the planning session, re-computed from ledger commit `b68c28f` on 2026-12-17 with the same result). What the record shows is the risk of a late start, which is the owner's H20 (a scheduler outside GitHub). Do: a small script that reads the run records on the `ledger` branch (`runs/YYYY/MM/DD-morning-n.json`) and the forecast files and prints, per official day: first start, end of the forecasting run, minutes to the lock, guard stops, late runs; put the table in `PROGRESS.md`. Change the order only if that table shows a guard stop or a forecasting run that ended less than 30 minutes before the lock, and then not before the second read-out (T545b) is published. If it is built then: each question's context is computed once and reused for every forecaster; the ensemble stays behind its four members in the first group; the single atomic append, the guard and the discard-if-late rule stay exactly as they are (I1, I2). Done when: the script and its table are committed and `DECISIONS.md` records the result and the decision.
- [!] T596 · Retire what did not meet its own rule (deps: T545a; needs: H112). Do: for each live experimental forecaster whose note in `catalog.py` says its pre-registered rule was not met, or that it has no evaluation of its own, or that it showed no measurable edge: set the existing status `retired` from a dated batch on, with a `DECISIONS.md` entry and a line on its page. Old records stay (I2). Keep the read-out set (`base_rate`, `ml`, `llm_context`, `agent`) and anything that met its rule. Read the list from the file on the day; on 2026-12-17 the rule names six (`llm_local_ft`, `agent_skills`, `agent_committee`, `agent_hybrid`, `agent_graph_skills`, `agent_hybrid_skills`) of the 16 forecasters that wrote forecasts that day. The entry gives each forecaster's own recorded reason and the first batch date, and states that this is not a change made because of the read-out (the pre-registration's "What will not happen") and that the four common-group forecasters, which are also the ensemble's only members (`forecasters/ensemble.py`: `MEMBERS = COMMON_GROUP`), do not change; the second read-out names that date under its limits. The live set after this task is the list the owner approves in H112 (split from H107 on 2026-12-17). Done when: the site's live set equals the catalog's, and model spend per day and morning wall time before and after are in `PROGRESS.md` from run records. List approved 2026-12-28 (H112); each one stops after its 30th own official day (DECISIONS 2026-12-28). WAIT(until=2027-01-01)
- [ ] T597 · Intervals that stay valid under daily looks (deps: T545a; needs: H108). Extended (revision 4 of the plan, 2026-12-17, DECISIONS). Do: `lab/prereg/anytime-r1.md` first: unit = one Europe/Berlin day (daily mean Brier difference on common questions, bounded in [-1, 1]); a day enters the sequence only when all of its questions are resolved, so no half-known day is added; estimand = the average expected daily difference up to that day, which may change over time (Choe and Ramdas, Operations Research 2024), not one fixed mean; pairs = the three of `lab/prereg/live-readout-r1.md`; alpha 0.05 shared across the three; start = the official start, all days in order; role = monitoring, shown beside the fixed-n read-out, never instead of it, and the page says that an interval valid at every look is wider than a test made once (Henzi and Ziegel, Biometrika 2022). The read-out pre-registration calls any further analysis of its window exploratory, so the sequence is labelled exploratory for every day before its own registration and prospective only from that date on, and the page states the date. Then `src/arena/scoring/anytime.py` next to `scoring/stats.py` (`day_block_bootstrap`, `diebold_mariano`): an empirical-Bernstein confidence sequence for the running mean difference. Simulation before any live number: under no difference and a look every day for 365 days the false-alarm rate is at most alpha, and the same looks with the fixed-n test exceed alpha. Cross-check in the development environment only: run the authors' package `comparecast` (pinned; not a runtime dependency) on the same simulated streams; both must keep the error rate at most alpha, and the document shows both widths on one fixture side by side. Equality is not expected, because the tuning differs. If the package's interface is not what search results said, record what was found and compare with a second hand-coded reference. Label the head-to-head matrix "descriptive, not corrected" or apply Holm (review of 2026-12-04). No new runtime dependency. Done when: a seeded small simulation runs in `make check` and the full one in a `make` target; the pre-registration commit is older than the first live result; the leaderboard page shows the sequence with three plain sentences written by the owner.
- [ ] T598 · One front door (deps: T601, T604). The home part was done early in T644 on 2026-12-29 (the owner's decision): the verdict, the three actions and the four facts are on the first screen. Still to do: when T604 is live, "Try a decision" points to its page instead of `value.html`. Main navigation of five entries (board, questions, decisions, research, about), the rest under "All pages"; merge `recruiters.html`, `recruiters-ml.html`, `recruiters-student.html` and the role pages into one page (About itself moved into `case-study.html` in T657, 2026-12-30); removed addresses redirect through the existing `moved.html`. Done when: link, accessibility and speed gates stay green and `docs/img/home.png` is regenerated at 1366 by 768.
- [ ] T599 · README first screen (deps: T598). Extended (revision 4 of the plan, 2026-12-17, DECISIONS). Do: one sentence; the board screenshot; the pre-registered result with interval and date; the same three actions as links. Every read-out date in the README, the leaderboard and the site comes from the ledger count, not from the calendar. Move the build statistics to `docs/HOW_THIS_WAS_BUILT.md` behind one link; replace the contact and language lines by a profile link; keep two labelled lists, "runs every day" and "validated in CI only". A short section "How this differs from other forecasting benchmarks", in the README and on the research page, written from pages read on the day: ForecastBench, Prophet Arena, FutureX and Metaculus FutureEval; for each, what it asks, how often, how it scores, and whether it shows intervals. The repository names none of them today. Claim only what holds here: daily short-horizon questions built from official German and European data; tuned classical baselines on the same questions as the language models; a pre-registered read-out with intervals; a public hash-chained record (with outside timestamps once T607 is done); decision value next to scores. Do not present "no contamination" or "questions generated automatically" as new: ForecastBench does both (to be confirmed on its page). Done when: every number is produced by the existing check scripts and every statement about another benchmark has its page and date in `SOURCES.md`.
- [!] T600 · Owner notes leave the public tree. Do: remove `docs/owner/`, `docs/interview/`, `docs/profile/` and the owner's personal items inside `docs/project/HUMAN_TODO.md` (replace each by "kept privately"); rewrite `docs/ROADMAP.md` as a project roadmap; T568 writes to a git-ignored directory; fix scripts that read those paths. The public CV page under `site_content/` stays unless the owner says otherwise. History is not rewritten (S5). Done when: a test asserts the paths are absent on `main` and `make check` is green. BLOCKED(needs H109)
- [ ] T601 · Read-out pack (deps: T545a). Do: after `make reproduce-report`, a read-out page with the verdict exactly as `src/arena/analytics/readout.py` produced it; figures (cumulative score difference with interval, reliability, per-topic table); two tables labelled descriptive (skipped and missing forecasts per forecaster, cost per forecast); a private draft post built only from `docs/report/`. If the common set is under 300 questions the published verdict is "too early to tell" and the announcement waits for the second read-out. The page claims nothing as new beyond the list of T599 (revision 4 of the plan, 2026-12-17, DECISIONS). Done when: the page is live and reproduces from the public ledger.
- [x] T602 · Hub polish and the existing audit tool (deps: T562). Do: Space and dataset cards (description, tags, schema, licence, citation). Do not write a second audit example: add a small adapter that turns the Hub dataset's `questions`, `forecasts`, `resolutions` (and `skips`) into the `cases.csv` and `predictions.csv` of `examples/forecast-audit/` (`SCHEMA.md`), and show that one command on the dataset card and in the README. Done when: CI runs adapter and tool on a fixture and the cards' numbers are test-checked. Done 2026-12-17: `arena.hub.audit_input` and `arena hub audit-input` (questions with their documented 09:30 UTC lock as cases, unresolved and voided as `pending`; forecasts and recorded skips as predictions; optional `--since` and `--forecasters`); dataset card sections "Audit a forecaster's decisions" (the command with `ml` against `base_rate`, the official start as `--since`) and "Citation" (BibTeX, the project as author, year from the last sealed day); Space card sections "Data" and "Licence and citation"; the command in the README and in `examples/forecast-audit/README.md`. Tests (`test_hub_audit_input.py`, in `make check`): lock times equal the ledger's, rows equal the ledger, the tool runs on the adapter's output and its raw and clipped Brier equal the project's arithmetic, both cards' numbers and flags are checked.
- [ ] T603 · One scoring implementation (deps: T545a). Do: the Brier or log score is defined again in several lab and forecaster modules (`lab/improve_loop.py`, `lab/ft_eval.py`, `lab/prompt_opt.py`, `lab/ft_parity.py`, `lab/finetune/train.py`, `forecasters/bandit.py`, `forecasters/own/own_reward.py`) beside `scoring/core.py` and `scoring/stats.py`. Import the one in `arena.scoring` where the module runs in the main environment; where a copy must stay (code that runs in a separate training environment) say why in a comment and pin equality with a test. No live number may change. Done when: the equality tests pass and published lab results reproduce unchanged.
- [ ] T604 · "Try a decision" page (deps: T545a). Rewritten (revision 4 of the plan, 2026-12-17, DECISIONS). One page, three scenarios; the first is the lead. (1) "Would switching models change a decision?" on the published electricity example (`examples/forecast-audit/german-electricity/`, 46 resolved cases, the base rate against the fine-tuned model). The visitor moves one control: the cost of a missed event relative to a false alert. The page shows the alert threshold (false-alert cost divided by the sum of both costs), both losses, the cases where the two decide differently, and one chart: mean regret against the threshold for both models, with the visitor's threshold marked. At threshold t a false alert costs t and a miss costs 1 - t; the Brier score is twice the area under that curve (a Murphy diagram; Ehm and others 2016). The page must reproduce these numbers of the committed example: at costs 1:4 both lose 17 and no decision differs; at 1:1 the model loses 25 against 17 and 14 decisions differ; Brier 0.2337 for the base rate against 0.2499. (2) "Is rain cover worth booking tomorrow?" on the rain questions that already exist for the four DWD stations in `src/arena/config.py` (Frankfurt/Main, Berlin-Dahlem, Hamburg-Fuhlsbüttel, München-Flughafen). The visitor picks a station, a backup cost, an avoidable loss and a forecaster. The page shows the break-even probability (cost divided by loss; cover costs money also when it rains, so this threshold differs from the alert case), today's decision per forecaster, a replay over all resolved official days (total cost per forecaster against "always cover" and "never cover"), and the relative value curve: for each ratio of cost to loss, the share of the gap between the better of "always" and "never" and a perfect forecast that a forecaster closes (Richardson 2000). (3) The battery value page (`value.html`) as a section. For all three: a stated rule for late, missing, skipped, pending and void forecasts, with the number of fallbacks next to every loss as the Python tool prints it; quality scores on shared on-time predictions only; charts per forecaster labelled descriptive; "hypothetical, not advice" (S12). It runs in the browser from the static API (`src/arena/site/api.py`); nothing is stored or sent; the inputs are kept in the address so a scenario can be shared. The arithmetic equals `examples/forecast-audit/forecast_audit.py`. `audit.html` and `value.html` become sections, so the number of pages does not rise. Second step, once the page is live: "use your own file". The visitor drops two CSV files in the tool's schema (`examples/forecast-audit/SCHEMA.md`); they are read in the browser only and scored by the same code. Done when: a browser test enters cost 20 and loss 100, sees a break-even of 20%, and gets totals equal to the Python tool's on a fixture; a second one reproduces the electricity numbers above; unit tests show that twice the area under the regret curve equals the Brier score on the fixture and that the relative value at a ratio equal to the base rate is hit rate minus false-alarm rate; for the second step, a test shows that no request leaves the page; the accessibility and speed gates stay green and the page works by keyboard. Addendum: the committed report of the electricity case (`german-electricity/expected/report.json`) holds the decision at costs 1:4 and, as sensitivity, at 1:1 and 1:9. At 1:4 both models alert on all 46 cases, exactly as "always alert" does, and the page says so. Three more conditions for "done": the page offers the shown result as a JSON file whose `decision` block has the same fields as the tool's `report.json` (cutoff, both costs and, per policy, cases, alerts, false alerts, misses, losses and fallbacks used), and a test compares that block at 1:4, 1:1 and 1:9 with the committed file; run on the four-case fixture in `examples/forecast-audit/`, the page's arithmetic gives the values that `selfcheck.py` there expects; at a width of 390 pixels nothing scrolls sideways and the cost control works by touch.
- [ ] T605 · One report from existing results (deps: T545b, T604; needs: H110). Corrected (revision 4 of the plan, 2026-12-17, DECISIONS). Do: a page "Do better forecasts lead to better decisions?" assembled only from committed result files: `docs/lab/tsfm-own-r1.md` (own 446,520-parameter transformer against LightGBM on 320 days: pinball loss 7.262 against 8.299; battery saving difference -1.0 EUR a year, interval -6.0 to 3.7), the electricity alert case, both read-outs, and the replay of T604. In the electricity case the fine-tuned model scores worse than the base rate (Brier 0.2499 against 0.2337), makes the same 46 decisions at a 1:4 cost ratio and loses more at 1:1 (25 against 17); the earlier text of this task had the scores the wrong way round. Frame: a forecast can be good in three ways, consistency, quality and value (Murphy 1993); a score averages over all users, while one user sits at one cost ratio, and the regret curve of T604 shows where the ranking flips. Cite the outside result that matches the transformer finding: on German day-ahead prices, forecasts tuned for a better probabilistic score did not earn more (Nitka and Weron 2023; read the paper first). Labelled a technical report, limits stated, every number generated from the files as `src/arena/site/forecast_audit.py` does. No new experiment. The owner writes the argument. Done when: the page builds from the committed files and its check passes.
- [ ] T607 · A timestamp that does not depend on this repository (deps: T545a). New (revision 4 of the plan, 2026-12-17, DECISIONS); proposed as T606, which pull request 133 had taken. The record is a hash chain on a branch the owner controls, and its times are commit times. A reader who does not trust the owner has no outside proof that a day's forecasts existed before the answers; the repository has no such proof today. Do: a new workflow that touches neither `morning.yml` nor `src/arena/ops/jobs.py`. It starts when the morning workflow has finished and once more on a daily schedule. It reads the `ledger` branch and, for each official forecast file that has no attestation yet, creates a GitHub artifact attestation for the file's SHA-256 (the `actions/attest` family; job permissions `id-token: write` and `attestations: write`; for a public repository the signature is written to the public Sigstore transparency log, which records the time). It writes nothing to the repository, uses no secret, and cannot fail the batch because it runs after it. Its first run also attests the current chain head, which fixes everything before it as of that date. A page "Verify a day yourself": download the day's file from the `ledger` branch, run `gh attestation verify <file> --repo <owner>/<repository>`, and compare the log time with the questions' resolution times. The weekly job verifies a sample of days and reports a day without an attestation as found. The page states the limits: an attestation proves that the file existed at that time and came from this workflow at that commit; it does not prove what a forecaster had seen, which is the as-of gateway's job; days before the first run have only the chain. Addendum: the plan read the tooling in GitHub's documentation source on 2026-12-17: for a public repository the signed bundle is also written to an immutable, publicly readable transparency log; a private repository has no such log; the documented example needs the two job permissions and one step, `actions/attest` with `subject-path` or `subject-digest`; datapilot's `deploy-api.yml` already attests its release manifest with `actions/attest-build-provenance` (a working example by the same owner). Re-read GitHub's page before building (SOURCES). Pin the action to a full commit id with the version as a comment, as this repository's workflows do. Where the log time is read (the output of `gh attestation verify --format json`, field `verifiedTimestamps`) is from memory: check it in the first run and name the field that was found on the page. Done when: yesterday's file verifies on a clean machine with the documented command, the log time is earlier than that day's first resolution, and a test covers the "already attested" path with a stubbed lookup.
- [x] T608 · Interactive portfolio and accessible research navigation (deps: T592). Preserve the scoring protocol and ledger. Test the site and Space before release.

## Part 15 · Live use: correct at every hour, four things to try, cleaner code (owner approved 2026-12-21; plan `docs/project/handoff/live-use.md`)

One pull request per phase: A (T615 to T620), B (T621 to T627), C (T628 to T633). T609 to T614 and H113 are reserved for the agent-memory plan. The plan holds the full text of each task; the lines below are the short form. Not touched by this part: `src/arena/ops/jobs.py`, live forecasters, prompts, scoring, question templates, read-out numbers.

- [x] T615 · Record the decisions. Do: the plan as `docs/project/handoff/live-use.md`, this part, H114, the DECISIONS entry and the SPEC 11 amendment. Done when: `status.py` lists T616 to T633; `make check` green.
- [x] T616 · Correct at every hour (deps: T615). Do: `phase_line` states the official record once it has begun; the home question list and the estimates of Ask use the newest batch that has forecasts, and home says how many questions are already published for the next batch. Done when: a test at 21:00 UTC with a newest batch without forecasts shows probabilities on the home page and an electricity estimate in the pack, and nothing calls the current record a rehearsal.
- [x] T617 · Ask answers what visitors ask (deps: T616). Do: commit 30 visitor questions first (`evals/golden/ask-visitor-v1.jsonl`) and measure; short answers built in Python and shared with the guide's FAQ; one passage with heading and link from the documents; place and day are enough to list published questions. Done when: at least 27 of 30 right, `chat-v1.jsonl` no worse, no invented number.
- [x] T618 · Working addresses (deps: T615). Do: `seo.canonical` quotes the path; `linkcheck.py` resolves sitemap and canonical addresses; `smoke_site.py` fetches 20 sitemap addresses. Done when: a unit test covers a title with `&`; after the deploy the 20 sampled addresses answer 200.
- [x] T619 · Pages that stay still (deps: T615). Do: no theme button; controls that need a script are in the HTML with their space reserved and hidden by `<noscript>` rules; `budget.js` gates layout shift at 0.1. Done when: every measured page is at 0.1 or less at both widths; the no-JavaScript checks pass.
- [x] T620 · An archive that can grow (deps: T618, T619). Do: newest 14 days on the archive and topic lists, one part per week, the search index loaded on demand, checks at a year's size, a page-weight check in `smoke_site.py`. Done when: the archive is under 400 KB before a click, old share links give the same results, every question is two clicks away without JavaScript.
- [x] T621 · Script groundwork (deps: T620). Do: `play.ts` and `dist.ts` split out; pytest-through-Node tests for `app.ts` and `portfolio.ts`; the "no `any`" rule for every file. Done when: `tools/chat-eval/run.js` gives the same output before and after, apart from latencies.
- [x] T622 · Shorter question page (deps: T621). Do: the four headline forecasters open, the others in one disclosure, each probability once in the open part. Done when: a test finds every forecast, version, time, skip reason and hash still on the page.
- [x] T623 · Fair game (deps: T621). Do: one fixed round of five charted questions per day from `data/play/<day>.json`, chart before guess, personal link after `#`. Done when: the round does not depend on forecasts or answers; no chart point is later than the forecast; the visitor's numbers appear in no request; the page is under 300 KB.
- [x] T624 · Try to cheat the record (deps: T621). Do: a sealed day on `guide.html` to edit, with four checks in the browser and an honest end. Done when: the untouched day passes, each change fails exactly the expected checks, the full rewrite passes with the explanation.
- [x] T625 · Watch an agent work (deps: T622). Do: a timeline of each recorded run on question pages and `llm-engineering.html`. Done when: tests cover a failed tool, no tools and `a2a_calls`; step totals equal the recorded totals.
- [x] T626 · What-if tools (deps: T622). Do: the threshold table and slider where the estimate rule allows it; "what breaks first as the load grows" on `case-study.html`. Done when: at the real threshold the value equals the published ML probability within 0.001; a test recomputes every factor.
- [x] T627 · Ways in for hiring managers (deps: T623, T624, T625, T626). Do: three links per role from `pages/roles.py`, `ask.html#q=`, the MCP address on `api.html` when the Hugging Face links are on, one README line. Done when: the link check covers every link; no page exceeds its height budget.
- [x] T628 · One stylesheet (deps: T627). Do: merge `portfolio.css` and `forecast.css` into `style.css`, remove dead rules, a test for unused classes. Done when: screenshots of 10 pages are identical before and after.
- [x] T629 · Faster site build (deps: T627). Do: profile with the real ledger; group forecasts and skips by question once. Done when: `golden_hash.py` unchanged; the profile is in DECISIONS.
- [x] T630 · Strict types everywhere (deps: T627). Done when: the whole package is strict in `pyproject.toml`, mypy passes and every remaining ignore names its error code and reason.
- [x] T631 · Faster CI (deps: T627). Do: `pytest-xdist` for development, smaller slow tests. Done when: the `check` job takes at most half the time in two runs, with no test removed and the coverage gate unchanged.
- [x] T632 · One workflow audit a day (deps: T627). Do: `workflow-evidence.yml` once a day with `--days 2`, no `workflow_run` trigger; old files stay (I2). Done when: two days later each day has its audit and `arena ledger verify` passes. Built on 2026-12-22; the two days count from the merge of the phase C pull request (first run at 04:10 UTC the day after). Checked on 2026-12-31: one audit commit a day from 23 to 29 December, `arena ledger verify` passes (5,620 files). The run of 30 December stopped on one GitHub API error (run 52743264276) before it wrote the audit of 29 December; the next run covers that day again.
- [x] T633 · Explainer and report (deps: T628, T629, T630, T631). Do: `docs/explainers/NN-live-use.md` with ten interview questions; session report.

## Part 16 - AI provider outage (approved by the owner in chat, 2026-12-27)

The prepaid API credit ran out on 2026-12-24. No forecaster, prompt, sample or line of `src/arena/ops/jobs.py` changes here (freeze T594, I8).

- [x] T634 · Notice when the AI provider stops answering (deps: T033). Do: health check `llm_available` on the latest batch; incident after any job, red run only for the morning job. Done when: replayed over the real ledger it fires on 2026-11-13 and 2026-12-24 to 27 and on no other day; tests cover a full outage, a partial one, a stray error and the hours before the next morning run.
- [x] T635 · Say why a forecaster did not answer (deps: T634). Do: home, question and Status pages read the cause from the recorded skip detail; the ledger and its schema stay as they are. Done when: the pages built from the real ledger name the used-up credit, and a detail that names no cause keeps the general text.

## Part 17 - Retirement after the live test, and memory (approved by the owner in chat, 2026-12-28)

Order: T545a and T638 now, T596 when the 30-day windows are complete, then T639. T640 waits for the second read-out (freeze T594). T636 and T637 are used on a branch that is not merged.

- [x] T638 · Code for the registered live comparison (deps: -). Do: `src/arena/analytics/live_agents.py` applies `lab/prereg/live-agents-comparison.md` as DECISIONS 2026-12-28 reads it: own official days, a new version restarts the window, H-L1 to H-L4 against `agent`, `ml` and `base_rate`. Before a window is complete it returns the day count and no score. Done when: tests cover a pending window, an outage day, a version change, a window that later days do not move, a day still waiting for answers, and a planted better and a planted equal forecaster.
- [!] T639 · Publish the live comparison once (deps: T638, T596). Do: run T638 on the ledger when every window is complete and answered; result file, card, one line per forecaster. A forecaster that meets the exception of DECISIONS 2026-12-28 is proposed to the owner. Done when: result and card are committed as found. WAIT(until=2027-01-08)
- [ ] T640 · Memory retest `memory-r2` (deps: T545b). Do: pre-register first; the calibration card that `TrackRecordMemory` already builds goes into the prompt, so the agent always sees it, with the same as-of filter (I3); compare with the same agent without the card in a walk-forward replay of about US$1, after the owner's OK for that run. Done when: result, card and verdicts are committed; nothing goes live from this alone.

## Part 18 - Website, evolved (approved by the owner in chat, 2026-12-29)

Plan, limits and pinned checks: `docs/project/handoff/website-evolve.md`. Presentation only: no new page, no change to `src/arena/ops/jobs.py`, scoring or forecasters.

- [x] T641 · Foundations (deps: -). Do: section T641 of the plan. Done when: the header is one row at 1024, 1280 and 1440 px and lines up with the content; "How 28 Dec turned out" has its spaces (T642 supplies the date format); the new token test passes.
- [x] T642 · Shared parts (deps: T641). Do: section T642 of the plan. Done when: a unit test covers the date filter; on the built home, leaderboard, lab and question pages no raw id appears outside `code`, `title` and evidence tables; `python scripts/colour_check.py --check` passes.
- [x] T643 · Charts (deps: T642). Do: section T643 of the plan. Done when: tests cover ticks for page views, negative temperatures and a flat series; no label overlaps another on the five topic charts and the calibration chart.
- [x] T644 · Home (deps: T643). Do: section T644 of the plan. Done when: tests cover complete, pending and missing read-outs and all label types; the first screen at 1280 × 800 shows verdict, actions and the start of the demo; `play.js` and `budget.js` pass with unchanged limits.
- [x] T645 · Results pages (deps: T643). Do: section T645 of the plan. Done when: no number appears twice above the first fold on the leaderboard; best and worst calls show titles.
- [x] T646 · Question pages and archive (deps: T643). Do: section T646 of the plan. Done when: a question page has at most four top-level folds; the archive on a phone is under half of today's 16,714 px; old archive links, search and paging still pass in `play.js`.
- [x] T647 · Lab and tools (deps: T642). Do: section T647 of the plan. Done when: `make site-ts` leaves no uncommitted change; all four pages work by keyboard and at 390 px; the value tool never shows an empty card.
- [x] T648 · Long reading pages (deps: T642). Do: section T648 of the plan. Done when: no paragraph is wider than 75ch on these pages; no two folds on a page share a name; `layout.js` passes at 1366, 1024 and 390 px.
- [x] T649 · Recruiter pages (deps: T642). Do: section T649 of the plan. Done when: `test_recruiter_cards.py` and `test_home_hero.py` pass unchanged and the height is under 2,800 px.
- [x] T650 · Images, records, final check (deps: T644, T645, T646, T647, T648, T649). Do: section T650 of the plan. Done when: the full verification below passes on the final commit.

## Part 19 - Website, second round (approved by the owner in chat, 2026-12-30)

Plan, limits and pinned checks: `docs/project/handoff/website-round-two.md`. Presentation only: no new address, no change to `src/arena/ops/jobs.py`, scoring, hypothesis rules or forecasters.

- [x] T651 · Fix what is broken on the live site, and catch it next time (deps: -). Do: section T651 of the plan. Done when: all six bugs are gone on the real-data build; each new check fails on the old code and passes on the new.
- [x] T652 · Shared frame (deps: T651). Do: section T652 of the plan. Done when: every page in a section with three or more pages shows the section row; no page has two trails; `layout.js` passes at 390, 1024 and 1366 px; the height limits hold.
- [x] T653 · Experiment pages (deps: T652). Do: section T653 of the plan. Done when: no raw id is visible outside `code` and `title` on any experiment page; no table is cut at 1280 px; `test_lab_results.py` passes unchanged.
- [x] T659 · Simple frame and home page (deps: T653). Do: section T659 of `docs/project/handoff/website-simple.md`. Done when: the home page is under 2,000 px at 1280 and 4,200 px at 390 on real data and under 400 words; the limits in `tools/a11y/budgets.json` are lowered to match.
- [x] T654 · Evidence pages, simpler (deps: T659). Do: section T654 of `docs/project/handoff/website-simple.md`. Done when: no heading is a run id; the backtest and evaluation labels are at the top of their pages; findings are under 2,800 px and the lab index under 2,500 px at 1280.
- [x] T655 · Topics and forecasters, simpler (deps: T659). Do: section T655 of `docs/project/handoff/website-simple.md`. Done when: the base rate is visible in the forecaster list; `test_topics.py` and `test_profiles.py` pass.
- [x] T656 · Guide, methods, status and engineering pages, simpler (deps: T659). Do: section T656 of `docs/project/handoff/website-simple.md`. Done when: status is under 2,500 px, and methods, guide and stack are under 3,500 px at 1280, or the reason is recorded; no fold sits inside a fold.
- [x] T657 · Merge the About pages (deps: T656). Do: section T657 of the plan. Done when: `test_recruiter_cards.py` and `test_try_links.py` pass unchanged; the old address forwards; no visitor page links to it.
- [x] T658 · Records and final check (deps: T651, T652, T653, T654, T655, T656, T657, T659). Do: section T658 of `docs/project/handoff/website-simple.md`. Done when: the full verification of the plan passes on the final commit.
- [x] T660 · Shorter README (deps: T658). Do: a banner with three generated numbers, the answer, a small diagram, four results, one row per role; the folder table, the counts, the full diagram and the audit command move to `docs/`. Done when: `python scripts/readme_sections.py --check` passes; the README has at most 110 lines; every moved part is tested at its new place.

## Part 20 - Outside benchmark and model comparison (approved by the owner in chat, 2026-12-31)

An exception to the scope freeze (T594), see DECISIONS 2026-12-31. Evaluation only: no change to `src/arena/ops/jobs.py`, live prompts, forecasters, scoring or repository variables, and no question after 2026-12-23 is looked at. Last paid run: 2027-01-13.

- [x] T661 · ForecastBench entry, unpaid part (deps: -). Do: question parser, classical set, Claude client under a USD cap, files and their check, manual workflow, pre-registration `lab/prereg/forecastbench-r1.md`. Done when: `make check` passes and a dry run of `forecastbench.yml` on GitHub (`due=2026-12-20`) writes three files that pass the check.
- [ ] T662 · ForecastBench pilots and the round of 3 January 2027 (deps: T661; needs: H117, H118). Do: on 2 January two pilots of 20 questions, base rates frozen again with `--asof 2027-01-03`, both added to the pre-registration; on 3 January from 01:30 UTC (no paid run between 23:45 and 01:30) the real run, all three sets under the anonymous number (DECISIONS 2026-12-31). Done when: three checked files are ready for the owner (H119) before 20:00 UTC and the cost is in `LAB_BUDGET.md`.
- [ ] T663 · ForecastBench result (deps: T662; needs: H119). Do: `docs/lab/forecastbench-r1.md` with "submitted" first; when the benchmark's data repository shows the round (about 2027-02-22), the scores in the registered wording, without a rank. Done when: the card states the result as found.
- [x] T664 · Model comparison, unpaid part (deps: -). Do: the 420 questions of read-out r1 frozen with their hash, a USD cap and one overload retry in `arena eval run`, model input in `llm-eval.yml`, `arena lab model-tier`, pre-registration `lab/prereg/model-tier-r1.md`. Done when: `make check` passes; `ml` and `base_rate` on the frozen file score what the read-out published.
- [x] T665 · Done 2026-12-31: Opus 5.6 and Fable 5.2 are shown better than Haiku 5.5, Sonnet 5.6 is not, and no model is shown better than `ml` (US$20.45). Model comparison, runs (deps: T664; needs: H117). Do: pilots, then Haiku 5.5, Sonnet 5.6, Opus 5.6, Fable 5.2 in this order, at most US$32. Done when: `docs/lab/model-tier-r1.md` shows Brier against cost per 1,000 questions with intervals.
- [ ] T666 · Repeat runs (deps: T665). Do: the second part of the pre-registration with the money left, until 2027-01-13. Done when: the card has the movement between identical runs, or says that no run fitted.
