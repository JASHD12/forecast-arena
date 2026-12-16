# Forecast Arena: make the website, the README and the code read like a senior engineer's work

Hand-over plan for the implementing model. Version 4, written 2026-12-15.

**Who does what.** The planning model wrote this plan and does not implement it. **If you
are told that this plan is approved and that you can start coding, you are the
implementing model: begin at Part 0.** `AGENTS.md` and `CLAUDE.md` apply as always; this
plan adds no permission.

**For the owner.** Switch to the model that will code before you approve this plan. If
the planning model is still active when you approve, it only sends you this file and
stops.

**Owner decisions (2026-12-15).** One pull request for the whole plan. New page structure,
same blue look. The About-me page leads with "ML / AI engineer". All coding of this plan
is done by the implementing model.

**Changed since the first approved version.** (1) The PR #114 fix is pushed (`55d2b00d`)
and all its checks are green; Part 0 is now short. (2) Work may start before PR #114 is
merged. (3) New: traps already met, how to prove "byte-identical", the race-chart fix in
detail, the menu mapping, starting rows for the role pages, and a task list with ids and
checks. Parts A to D are otherwise as approved.

## State at hand-over

- `main` is at `05f6d125`. PR #114 (`claude/big-tech-plan-1797340752`) is **open, not
  merged**, head `55d2b00d`, no conflict with `main`.
- **All 13 CI jobs are green on `55d2b00d`** (read 2026-12-15 23:03 UTC), `a11y` and the
  full `check` job included. The pull request waits only for the owner to merge it.
- The working tree is clean; nothing is left uncommitted.
- Next free ids: task **T569**, owner item **H100**, explainer **28** (check `TASKS.md`,
  `HUMAN_TODO.md` and `docs/explainers/` first). `docs/adr/` does not exist yet.
- T545 (30-day read-out) waits until 2026-12-24.
- The owner merges pull requests with merge commits (`git log --merges origin/main`).

## Context

**Goal.** A hiring manager or engineer at a large tech firm in India or Germany opens the
website, the README or the code and decides to interview the owner for a full-time role
(AI engineer, ML engineer, data scientist, software engineer).

**What this plan is.** PR #114 added the content for experienced hires (work experience on
the recruiter page, authorship page, technical report, load test, `docs/DESIGN.md`). This
plan adds **no feature, model or service**. It fixes how the existing work is shown and how
the code reads. It also finishes stages 2 to 6 of the design brief
`docs/project/handoff/website-redesign.md`, which were never built ("brief" below).

**What the research says** (read 2026-12-15; guides and job postings, not hiring statistics):
- A reviewer decides in seconds to a few minutes and starts with the README. It should lead
  with the problem and the key decision. Choosing what to show is itself judged.
- The signals named again and again: an evaluation method (not only a score), trade-offs
  with numbers, failure modes, a baseline, reproducible runs, a live or one-command demo,
  clean structure, tests and CI, honest limits, "what I would do next".
- AI-written code is accepted when the owner can show the decisions and explain the code.
  Unexplained output is the red flag.
- Postings read: AI engineer (owns an evaluation loop, LLM-as-judge variance, cost and
  latency trade-offs, observability, prompt regression); ML engineer (models in production,
  low latency, reusable pipelines, code quality); data scientist (statistical analysis, SQL,
  turning analysis into recommendations; experiment design in several listings that I saw
  only as search summaries).

The project already has almost all of this. A reviewer cannot find it, and a few visible
defects cost trust. That is what the plan fixes.

## What I measured (the plan rests on these)

**Website** (live site, 2026-12-15, Playwright at 1280 px and 390 px):

| Finding | Evidence |
|---|---|
| Home page chart "The race" is empty | `race_data` (`src/arena/site/shaping.py:71`) needs questions answered by *every* forecaster, experimental ones included, so the set is empty; page says "starts after the first day of answers" after 21 official days. Same call for topic pages (`build.py:741`) |
| Pages far too long | lab 64,859 px (106,198 px on a phone, with sideways scroll); LLM observability 25,051; stack 20,030; evals 17,991; experiments 17,822; data 16,146; backtests 13,898; methods 11,021; home 5,351 (12,104 on a phone) |
| Too many places to go | 24 menu items (7 + 17 under "More"), `site/content.py:23-52` |
| About/recruiter page is a wall of text | first screen = two dense statistics paragraphs; right half of the hero empty; no picture or diagram; 7 text cards; on a phone no contact button in the first two screens |
| Raw ids and long decimals in view | leaderboard: 163 raw ids (`llm_context`, "better than base_rate"), 445 four-decimal numbers |
| Placeholder text is published | Findings: "The project owner will write their own interpretation here"; `site_content/recruiters.md` is still `[FILL IN]` |
| Chart defect | LLM engineering page: value labels sit under the dashed reference line |
| Search and sharing basics missing | no `sitemap.xml`, `robots.txt`, canonical link, per-page description or structured data; one share text for every page (`templates/base.html`) |
| PR #114 failed `a11y` | the "Working-student version" link was white on a light background (contrast 1.07), last line of `templates/recruiters.html`. Fixed in `55d2b00d`; CI green |

**README and repository front:**

| Finding | Evidence |
|---|---|
| Most of the README is hidden | lines 40 to 555 sit in one `<details>` (architecture, quick start, limits); 555 lines, 7,127 words |
| Stale numbers | "snapshot of 2026-12-03 (9 days)" from `docs/data/standings.json` (refreshed by hand); tests badge says "500+", measured 1,844 |
| Top bullets are 60 to 90 word statistics sentences | `README.md` `top` block |
| GitHub front is empty | no description, website or topics; community profile 42%; no `SECURITY.md`, `CHANGELOG.md`, PR template; `docs/` has 192 Markdown files and no index |

**Code** (`src/arena`: 48,700 lines; tests 27,000 lines, 1,844 passing, 87.5% coverage):

| Finding | Evidence |
|---|---|
| One 560-line function with 14 parameters builds the whole site | `site/build.py:205 build_site` |
| A 1,706-line command file with 65 commands | `cli/lab_cmds.py` |
| Long functions | 18 over 100 lines, 63 over 60: `ops/weekly.py:weekly` 189, `ops/health.py:run_checks` 157, `evals/run.py:run` 145, `api/app.py:create_app` 140, `ops/jobs.py:morning` 120 |
| Layers are not enforced | core imports the site: `scoring/cv.py` -> `site.build`; `llm/spend.py`, `evals/run.py`, `lab/paid.py` -> prices in `site/llm_obs.py`; `mcp_server.py`, `vision/render.py` -> `site`. Live code imports the lab: `forecasters/llm_own.py`, `llm_ft.py`, `ops/wiring.py`, `backtest/decision_value.py`, `analytics/lake.py`. Nine package pairs import each other |
| Types are loose | mypy is not strict (`pyproject.toml:52`); `Any` 1,118 times, `dict[str, Any]` 624 times |
| Lint is narrow | ruff: E, F, W, I, B, UP, DTZ, RUF only; no complexity, simplify or security rules |
| Tests are hard to browse | 260 Python files flat in `tests/unit/` (10 are shared helpers); one property-based file (6 tests) |
| Workflows repeat themselves | 34 workflows, 38 copies of the Python setup, none shared; 135 actions pinned by tag, 0 by commit SHA (GitHub's hardening guide asks for SHA) |

**Strengths to keep and show:** small core files (`ledger/store.py` 240 lines, `ledger/verify.py`
157, `scoring/stats.py` 217, `llm/budget.py` 173, `forecasters/registry.py` 153); 92% of public
functions have docstrings; library code does not print (5 `print` calls, all in command entry
points); no bare `except`; the clock is injected; offline end-to-end test; `ruff format` clean;
scheduled jobs run from `stable`, which moves only after CI is green (`promote.yml`).

## Rules for the implementing model

- **No behaviour change on the live record** (I8): no model, prompt, threshold or scoring
  change. The ledger hash (next rule) is the same at the first and the last commit.
- **Refactors (C1 to C4) are proved byte-identical** with a new `scripts/golden_hash.py`:
  - it runs the offline schedule and the site build the way `scripts/build_e2e_site.py`
    does (`run_schedule` from `tests/e2e/test_e2e.py`, `FixedClock(2026-10-27)`), but with a
    **constant `site_url`**: `build_e2e_site.py` writes the output folder's path into the site;
  - it prints two SHA-256 values, one over the ledger files and one over the site files
    (sorted relative path plus bytes);
  - first prove that the untouched code repeats: run it twice with different
    `PYTHONHASHSEED` values. If a file differs, that is an ordering bug: fix it with a sort
    in its own commit, or leave that one file out by name with the reason in the script;
  - each refactor commit says "hash before = hash after"; the PR body lists them.
- Every number on a page, in the README or in a note comes from code (I5). Personal facts
  come only from `site_content/`; a placeholder is never published.
- Keep the blue look (owner decision, T533). No new runtime dependency, no CSS or JS
  framework, no third-party request. Keep every URL (leave a stub page when one moves) and
  every id that a test, `site_ts/*.ts` or `tools/a11y/*.js` reads. Update a test only where
  the wording changed on purpose; never weaken one.
- Before each push: tests first; `make check` with the CI flags; **`make a11y`**;
  `make site-e2e`; all generator `--check` commands; `scripts/docs_lint.py`; screenshots
  before and after (1280 and 390 px, light and dark) in `docs/site-screenshots/`.
- The numbers in "What I measured" are from 2026-12-15. Measure again before you start a
  part and put before and after in the PR body.
- If the wait on T545 (2026-12-24) expires during this work, do that task first: it is
  bound to a date. The generated result sentence (A1, B5) then uses it.
- External facts (action SHAs, job postings for the role pages) are read on the day and
  written to `docs/project/SOURCES.md`.
- Stop and ask the owner only when a check cannot pass without weakening a test, when the
  permission system refuses a command (AGENTS 2.4), or at the layout checkpoint after
  step 3. Otherwise decide, write it in `DECISIONS.md` and carry on. A task that is not
  byte-identical after three tries is split (AGENTS 2.3), never forced.

## Traps already met

- `make check` does **not** run the accessibility checks. `make a11y` runs four programs
  (`tools/a11y/check.js` axe, `layout.js`, `play.js`, `sql.js`) and stops at the first
  failure, so one fix can uncover the next. Rerun until the whole target exits 0. PR #114
  failed CI because only `make check` was run.
- `make a11y` needs `npm ci --ignore-scripts` in `tools/a11y` (as CI does). In a Claude
  cloud session do not run `npx playwright install`: the pre-installed Chromium matched
  the pinned Playwright 1.63.0 in the planning session.
- `btn-ghost` is white text for the dark hero only. `layout.js` reports "glued" when two
  boxed siblings sit less than 4 px apart at 390 px.
- CI runs only for pull requests to `main` and pushes to `main` (`ci.yml`). A branch
  without a pull request gets no CI: open the draft PR early.
- README text between the markers is generated by `scripts/readme_sections.py`; a hand
  edit fails its `--check`. The other generators work the same way (`badges.py`,
  `authorship_stats.py`, `tech_report.py`, `profile_readme`, `model_cards`,
  `interview_numbers`, `cv_bullets`).
- Scheduled jobs run the code on `stable`; `promote.yml` moves it after CI is green on
  `main`. A workflow change is live only after that.
- In the Claude cloud environment `gh pr ...` and other GraphQL commands fail; use
  `gh api` with REST paths (for CI: `gh api repos/JASHD12/forecast-arena/commits/<sha>/check-runs`).
- Tests find the repository through `__file__` (115 of 260 files use `parents[...]`), and
  `tests/unit` is named by path in `scripts/build_e2e_site.py:15`, `scripts/serve_load.py:34`,
  `tests/e2e/test_ml_inference.py:99`, `Makefile:33,81` and `ci.yml:266,312,313`. This
  matters for C7.

## Part 0 · Where to start: PR #114 is green and waits for the owner

What was fixed (`55d2b00d`, `T541: working-student link readable on the light page (a11y)`):
the link to the working-student version in `src/arena/site/templates/recruiters.html` used
`btn btn-ghost` on a light background (contrast 1.07). It is now a plain link in its own
paragraph, and `tests/unit/test_site_layout_markup.py` has a test that keeps `btn-ghost`
inside the dark hero. Nothing in this fix is left to do.

1. Look once: `gh api repos/JASHD12/forecast-arena/pulls/114 --jq '.merged, .head.sha'`.
   - Merged: create the one new branch from `origin/main`.
   - Still open: tell the owner in one line that PR #114 is green and ready for them to
     merge (do not merge it yourself), and **do not wait**: create the one new branch
     from the PR #114 head. When #114 is merged later, merge `origin/main` into the
     branch (no rebase, no force-push). If the draft PR opens before that, say in its
     body that the first commits belong to #114 and leave the diff once it is merged.
   - Head is no longer `55d2b00d`: someone pushed to the branch. Read the new commits and
     the check-runs before you build on it.
2. Start with T569.

## Part A · README and repository front

- **A1 · README in the open** (`scripts/readme_sections.py` and its tests; the text is
  generated). Target at most 200 lines, no long `<details>`:
  1. title, one sentence, four badges;
  2. the live standings chart and **one generated plain sentence** of the current answer
     (labels from `arena.analytics.readout`; before day 30: "the first read-out is on day 30");
  3. the problem in three lines (leakage, cherry-picking, hidden cost);
  4. one Mermaid diagram (now at line 338) and four design decisions, one line each, linked
     to their decision records (A4);
  5. results table, four rows, one number each: live record, one-year backtest, euro value,
     one negative result;
  6. run it: `make setup`, `make check`, new `make demo` (builds the offline site and serves
     it locally), and the one command that verifies the public ledger;
  7. repository map (folder, what it is, file to open first) and "read these five files
     first": `ledger/store.py`, `ledger/verify.py`, `scoring/stats.py`, `domains/base.py`
     (`AsOfStore`, the as-of gateway), `llm/budget.py`;
  8. engineering in numbers, read from `docs/data/quality.json` (added with C5);
  9. limits and what I would do next; how this was built (block exists).
  Move the rest to `docs/`: lab table to `docs/lab/README.md`, usage (Docker, MCP, A2A) to
  `docs/USAGE.md`, German text to `docs/README.de.md`, data attribution to `docs/DATA.md`
  (one attribution line stays in the README).
- **A2 · No stale numbers.** Remove dated live-standings numbers from the README (the chart is
  live; text numbers come from pinned result files and the read-out of T545). Regenerate the
  tests badge; make `scripts/badges.py --check` fail when the badge is more than 20% below the
  measured count.
- **A3 · Front files.** `SECURITY.md`, `CHANGELOG.md` (Keep a Changelog form, from the three
  releases and the done log), `.github/PULL_REQUEST_TEMPLATE.md`, a bug issue template,
  `docs/README.md` (index of the docs by reader: reviewer in ten minutes, interviewer,
  operator, owner).
- **A4 · Decision records.** `docs/adr/` with about 12 records (context, decision,
  consequences, code and test links), distilled from `DECISIONS.md` with the original dates;
  nothing new is decided. Topics: ledger on a git branch with a hash chain; lock before truth;
  as-of gateway; common question set and day-block bootstrap; official start rule; a skip
  instead of a guess; budget caps without hidden retries; promotion by rule; `stable` branch
  for scheduled jobs; static site without third-party requests; pre-registration; code
  written by agents under rules.

## Part B · Website

- **B0 · Defects first.**
  - **Race chart.** `race_data` (`site/shaping.py:71`) takes every forecaster in the records
    and keeps only the questions that all of them answered (line 79), so one late or
    experimental forecaster empties the chart. Add a parameter `group` (default
    `arena.scoring.boards.COMMON_GROUP`): plot the group members that have records, keep
    the questions that all plotted members answered, same return shape (`days`, `series`,
    `n`, `fids`). Callers: `site/build.py:316` (home) and `:741` (topic pages). Take the
    common-set rule from `board()` (`scoring/boards.py:117`); do not invent a second one.
    In `templates/index.html:105-116` the caption names the group, and the empty text must
    be true. Regression test: a forecaster outside the group that joins on the last day
    does not shorten the chart.
  - No placeholder ever rendered (Findings "interpretation" block only when filled); a test
    scans the built site for `[FILL IN`, "will write" and similar.
  - Chart labels never overlap a reference line (`site/llm_engineering.py`, `site/charts.py`).
  - No sideways scroll at 390 px on any page (lab).
  - One name per forecaster and one number format everywhere: filters for score (3
    decimals), percent, interval; raw ids only inside `<details>` and the JSON API.
- **B1 · Navigation and search basics** (brief stage 2). Five menu items instead of 24
  (`NAV` and `NAV_MORE` in `site/content.py:23-52`):

  | Menu item | Opens | Its group on "All pages" |
  |---|---|---|
  | Today | `index.html` | `questions/index.html` |
  | Results | `leaderboard.html` | findings, calibration, value, backtests, experiments, audit |
  | How it works | `guide.html` | methods, stack, the notes (B4), lab, evals, llm-engineering, llm, aws, status |
  | Try it | `play.html` | ask, data (SQL), api |
  | About me | `recruiters.html` | the four role pages (B3), about, how this was built |

  A new "All pages" page, linked in the footer, lists every page in these groups (test:
  every built top-level page is linked from it). Breadcrumbs on deep pages. Then
  `sitemap.xml`, `robots.txt`, a canonical link, a description and share text per page
  (one table in `site/content.py`), and structured data for the person and the code
  repository built only from filled owner facts (a JSON data block; check it against the
  content-security-policy test before adding it).
- **B2 · "About me" page** (`recruiters.html`, URL kept). First screen on desktop and phone:
  name and role (owner facts; default "ML / AI engineer"), one plain sentence that names
  the three backend years as the base, three proof tiles (one number, five words, a link;
  all generated), buttons for CV, contact and code; a system diagram or the owner's photo
  fills the right side. Then: work experience (from #114), four role tiles (B3), how this
  was built (from #114). The seven text cards and the published-work table move to the
  role pages. Budget: 2,800 px desktop, 6,000 px phone.
- **B3 · Four role pages:** `for-ai-engineer.html`, `for-ml-engineer.html`,
  `for-data-scientist.html`, `for-software-engineer.html` (`recruiters-ml.html` becomes a
  stub that points to the ML page). Same skeleton: a table "what the role asks for → where
  I show it" (five or six rows; each row has one sentence, one generated number, a page
  link and a code link), two deep dives (B4), "what I would do differently", and questions
  to ask me. Reuse the role cards in `site/recruiters.py` and the skills table on
  `stack.html`. The skill wording comes from postings read that day. Starting rows; keep a
  row only when its page, its number and its code link exist (I5):
  - AI engineer: evaluation loop and the check that caught a bug (`evals.html`); cost,
    tokens and latency per forecast (`llm.html`); budget caps and a skip instead of a guess
    (`llm/budget.py`); an agent with read-only tools inside a harness (`llm-engineering.html`,
    traces on question pages); prompt and model versions shown on the site.
  - ML engineer: serving latency and the load test (`scripts/serve_load.py`,
    `docs/DESIGN.md`); leakage control (`domains/base.py`); retraining and promotion by
    rule (`retrain-image.yml`, `promote.yml`); live and backtest kept apart
    (`backtests.html`); monitoring (`status.html`); `make reproduce-report`.
  - Data scientist: pre-registered read-out (`arena.analytics.readout`, `lab/prereg/`);
    day-block bootstrap and paired tests (`scoring/stats.py`); days needed for an answer;
    calibration (`calibration.html`); euro value (`value.html`); SQL on open data
    (`data.html`); the technical report (`docs/report/`).
  - Software engineer: append-only hash-chained ledger (`ledger/store.py`, `verify.py`);
    restartable jobs with atomic writes (`ops/jobs.py`); the dependency rule and its test
    (C1); API and load test (`api/app.py`); CI, `stable` and promotion; tests and types in
    numbers (`docs/data/quality.json`).
- **B4 · Six engineering notes** (`notes/<slug>.html`, 500 to 800 words, one diagram each),
  written from `docs/explainers/`, `docs/DESIGN.md`, the lab cards and the report; numbers
  are filled from result files and a test fails on a number that is not in one (pattern of
  `tests/unit/test_tech_report.py`). Promote the Markdown converter in
  `scripts/tech_report.py` (`to_html`) to `arena.site.markdown` and use it here.
  1. The ledger: forecast before truth, hash chain, verification.
  2. No look-ahead: the as-of gateway and its leakage tests.
  3. The evaluation that caught a silent bug.
  4. How many days until we know: intervals, power, many comparisons.
  5. Serving at 3 ms, and the batching hypothesis that failed.
  6. Keeping an agent inside a budget: caps, reservations, a skip instead of a guess.
- **B5 · Long pages become an index plus detail** (brief stages 3 to 5).
  - Lab: `lab.html` is an index by the five areas (`LAB_GROUPS`): name, one-line result,
    verdict; each experiment gets `lab/<id>.html`; old `#exp-<id>` anchors stay as stubs.
  - Home: headline, the generated sentence, one chart, today's questions as compact rows
    with the three headline forecasters, "show all" expands; tag cloud and icon cards go.
  - LLM observability, stack, evals, experiments, data, backtests, methods: summary first,
    long tables behind `<details>` or on sub-pages.
  - Budgets in one JSON file, checked by a new `tools/a11y/budget.js` inside `make a11y`:
    home 3,000 / 6,500 px (desktop / phone), lab index 6,000 / 12,000, every other
    top-level page 9,000 / 18,000; no page over 600 KB before a click (today `play.html`
    loads 1.4 MB and `ask.html` 1.0 MB).
- **B6 · Chart style and writing** (brief stages 5 and 6). One chart style for the Python
  SVGs and the TypeScript charts, direct labels, colour-blind check written to DECISIONS.
  Each page opens with one plain sentence; "too early to tell" becomes a sentence with the
  read-out date; print stylesheet for notes and the case study.

## Part C · Code

- **C1 · One dependency rule, enforced.** Layers, lowest first: `models`, `clock`, `config`
  → `ledger`, `sources` → `scoring`, `domains` → `llm`, `forecasters`, `agent` → `evals`,
  `backtest`, `analytics`, `ops` → `lab` → `site`, `api`, `cli`. Nothing imports upward;
  live code never imports `lab`. Moves (imports updated, no behaviour change):
  `official_start` to `arena/ledger/`; prices from `site/llm_obs.py` to `arena/llm/pricing.py`;
  names from `site/titles.py` to `arena/naming.py`; `site/qchart.chart_data` to `analytics`;
  the runtime parts of `lab/ft_runtime.py`, `lab/artefacts.py`, `lab/own_*.py` to
  `arena/forecasters/own/`; `lab/power_profile.py` and `lab/aws_retrain.ObjectStore` out of
  the lab; untangle `agent` and `forecasters` (`render_context`, `daily_sample`). New
  `tests/unit/test_architecture.py` (plain `ast`, no new dependency) fails on a forbidden
  import; the layer table lives in one place and `docs/DESIGN.md` shows it.
- **C2 · Split `build_site`** before the page work of B1 to B6. A typed `SiteContext`
  (ledger views, scored records, names, settings), a page registry, one module per page
  family under `arena/site/pages/` (home, results, questions, hiring, lab, operations,
  tools, legal); `build_site` at most 60 lines. Output byte-identical.
- **C3 · Split `cli/lab_cmds.py`** into `cli/lab/<area>.py` by the five lab areas. A snapshot
  test of the whole command tree (`arena --help` and every sub-command) proves nothing moved.
- **C4 · Long functions.** Extract steps from `weekly`, `run_checks`, `evals.run.run`,
  `create_app` (routers), `morning`; byte-identical. Then switch on ruff `C901` (12),
  `PLR0915` (60 statements), `PLR0913` (8 arguments) with a named, shrinking list of
  exceptions in `pyproject.toml`; new code cannot add to it.
- **C5 · Types and a quality report.** Strict mypy for the core (`models`, `clock`, `config`,
  `ledger`, `scoring`, `sources`, `domains`, `analytics`) through `[[tool.mypy.overrides]]`.
  Typed page data instead of `dict[str, Any]` for the home, results and About pages.
  New `scripts/quality_report.py` writes `docs/data/quality.json` (lines, tests, coverage,
  count of `Any`, longest function, lint rule families); the README and the software
  engineer page read it.
- **C6 · Wider lint.** Add ruff `SIM`, `C4`, `PIE`, `RET`, `PTH`, `PERF`, `T20`, `BLE`, `S`,
  `PT`; fix, or list a named exception; no blanket ignore.
- **C7 · Tests.** Property-based tests (Hypothesis is already installed) for the invariants:
  appending twice changes nothing; any reorder or edit of a sealed day fails verification;
  paired difference is antisymmetric; the interval contains the estimate; the Holm result
  is monotone and at most 1; the as-of gateway never returns a row from after the as-of
  time; question generation is deterministic. Then, as its own task, move `tests/unit/`
  into folders that mirror the packages and add `tests/README.md`. The move is not a plain
  `git mv` (see the last trap): first make every test take the repository root from one
  shared helper, with the files still flat and the suite green; then move, keep the ten
  helper modules importable (pytest `pythonpath`), and update the eight path references.
  The collected test count is the same before and after. If the move is not green after
  three tries, leave the files flat, write the map by package in `tests/README.md` and
  record that in `TASKS.md`.
- **C8 · Workflows.** One composite action `.github/actions/setup-arena/action.yml` replaces
  the 38 setup copies. Pin every third-party action to a full commit SHA with the tag in a
  comment (look each one up in the action's own repository that day). Do the workflows
  that run from `stable` last (`morning`, `evening`, `resolve`, `weekly`, `players`,
  `workflow-evidence`); start a dry run of `morning.yml` from the branch before the merge
  with `gh workflow run` (approval 6), and check the first scheduled run after it. If the
  command is refused, record it (AGENTS 2.4) and ask the owner to start the dry run.

## Part D · Owner steps (new `HUMAN_TODO` items; the agent prepares exact text)

- **H100** Fill `site_content/recruiter_facts.json` (role, locations, notice period, work
  authorisation, LinkedIn, CV link) and write the "About me" text (extends H16, H90);
  optional photo.
- **H101** Approve the first-person text on the About and role pages.
- **H102** On GitHub: set the About text, the website link and the topics (exact text in
  the item), pin the repository, upload `static/og.png` as the social preview, publish the
  profile README (H42).
- **H103** When the draft PR shows the screenshots, and again after the merge: look at the
  About page on a phone and say what still reads badly.

## Not in this plan

No new forecaster, model, framework or cloud service. No colour change. No change to the
live record, prompts or scoring. No second repository. No move of Dockerfiles or public
URLs. Mutation testing and a personal site at `jashd12.github.io` go under "Proposals" in
`DECISIONS.md` for the owner.

## Task list (copy into `TASKS.md` as a new part; check the ids are free)

Every task is also done only when `make check` and `make a11y` are green.

| Id | Part | Task | Done when |
|---|---|---|---|
| T569 | rules | This plan saved as `docs/project/handoff/readme-site-code-polish.md`; `DECISIONS.md` entry; H100 to H103; `scripts/golden_hash.py` | two runs with different `PYTHONHASHSEED` print the same two hashes |
| T570 | B0 | Race chart on the common group, home and topic pages | late-joiner test passes; the chart is drawn on the e2e home page |
| T571 | B0 | No placeholder published; chart labels clear; no sideways scroll at 390 px; one name and number format | built-site scan test passes |
| T572 | A3 | Front files and `docs/README.md` | files exist; `docs_lint` clean |
| T573 | A4 | About 12 decision records in `docs/adr/` | every code and test link resolves |
| T574 | A1, A2 | README in the open, no stale numbers, badge check, `make demo` | at most 200 lines; `readme_sections.py --check` clean; badge test fails on a 20% gap; `make demo` serves the site |
| T575 | C1 | Dependency rule, module moves, `test_architecture.py` | no core-to-site and no live-to-lab import; hashes equal |
| T576 | C2 | `build_site` split into `arena/site/pages/` with `SiteContext` | `build_site` at most 60 lines; hashes equal |
| T577 | B1 | Five-item menu, "All pages", breadcrumbs, sitemap, robots, canonical, descriptions, structured data | one test each; the content-security-policy test still passes |
| T578 | B4 | `arena.site.markdown` and the six notes | number test passes; each note has one diagram |
| T579 | B2 | "About me" page | budget 2,800 / 6,000 px; contact button on the first phone screen |
| T580 | B3 | Four role pages and the stub | every row has a number, a page link and a code link that resolve |
| T581 | B5 | Lab index and one page per experiment | old `#exp-<id>` links still land; lab budget met |
| T582 | B5 | Home and the seven long pages; `tools/a11y/budget.js` | all budgets met inside `make a11y` |
| T583 | B6 | Chart style, opening sentences, print stylesheet, screenshots | screenshots committed; colour-blind check in `DECISIONS.md` |
| T584 | C3 | `cli/lab_cmds.py` split by area | command-tree snapshot equal |
| T585 | C4 | Long functions; ruff `C901`, `PLR0915`, `PLR0913` | hashes equal; rules on with a named list |
| T586 | C5 | Strict mypy for the core, typed page data, `quality_report.py`, README block "engineering in numbers" | strict mypy passes for the core; `quality_report.py --check` clean |
| T587 | C6 | Wider ruff families | `ruff check` clean, no blanket ignore |
| T588 | C7 | Property-based tests | the seven invariants are tested |
| T589 | C7 | `tests/unit/` in folders, `tests/README.md` | same collected test count before and after |
| T590 | C8 | Composite setup action, SHA pins, dry run of `morning.yml` | every workflow still runs; dry run green |
| T591 | records | Explainer 28, `PROGRESS.md`, `ROADMAP.md`, PR body, PR ready for review | `scripts/status.py` shows no open task of this plan |

## Order and the one pull request

One branch, one PR (owner's decision). Because the PR is large:
- Step 1: T569 to T574 (cheap, seen first). Step 2: T575, T576 (structure). Step 3: T577
  to T583 (pages). Step 4: T584 to T590 (code). Step 5: T591.
- One commit per task (`T###: summary`), each one green on `make check`, so any step can be
  found and reverted on its own.
- Open the PR as a **draft** after step 1 so that CI runs on every push. Put the new
  screenshots in the PR body after step 3 and tell the owner: the page layout is the part
  they may want changed, and it is cheaper to hear it before step 4.
- Mark the PR ready only when every part is done, the `morning.yml` dry run from the branch
  has passed, and all checks are green.

## Verification

- `COVERAGE_CORE=sysmon make check PYTEST_ARGS="--cov=arena --cov-report=term --cov-report=xml --junitxml=junit.xml --cov-fail-under=87 --durations=15"`,
  then `scripts/badges.py --check coverage.xml junit.xml`; `make site-e2e`; `make a11y`
  (with the new budget check); every generator `--check`; `scripts/docs_lint.py`.
- Refactors: equal hashes from `scripts/golden_hash.py` before and after; the ledger hash
  equal at the first and the last commit; the command-tree snapshot;
  `tests/unit/test_architecture.py` green.
- Site: no empty chart, no placeholder, no raw id or four-decimal number outside
  `<details>` on the ten main pages (tests on the built site); budgets met; screenshots
  committed; `scripts/smoke_site.py` against the live site after the merge.
- README: at most 200 lines, every link resolves, each quick-start command exists in the
  `Makefile`, `make demo` works from a fresh clone (CI job).
- After the merge: CI and `promote` green on `main`; the next `morning` run is live and
  sealed before the lock.

## Sources (read 2026-12-15)

[Underdog.io, what hiring managers look for on GitHub](https://underdog.io/blog/what-hiring-managers-look-for-on-github) ·
[techinterview.org, what "built with AI" means in 2026 interviews](https://www.techinterview.org/post/3233475399/ai-portfolio-built-with-ai-2026-interviews/) ·
[SlateGit, signals on an AI/ML GitHub profile](https://slategit.com/blog/github-profile-ai-ml-engineer-2026-signals) ·
[DataTalks.Club, AI engineering portfolios](https://datatalks.club/wiki/ai-engineering-portfolio-projects) ·
postings: [AI engineer for LLM ops and evaluation, Munich](https://jobs.techstars.com/companies/auxilius-ai/jobs/83530063-ai-engineer-for-llm-ops-evaluation-m-f-d),
[Google senior product data scientist, Bengaluru](https://jobs.anitab.org/companies/google-24698/jobs/83438358-senior-product-data-scientist-aim),
[Walmart staff software engineer (ML), India](https://jobs.anitab.org/companies/walmart/jobs/88809024-staff-software-engineer-machine-learning) ·
[GitHub: security hardening for Actions (pin to a commit SHA)](https://docs.github.com/en/actions/security-for-github-actions/security-guides/security-hardening-for-github-actions) ·
format references: [design docs at Google](https://www.industrialempathy.com/posts/design-docs-at-google/),
[decision records](https://adr.github.io/), [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).
Not found: survey data on how big-tech reviewers read portfolios, or any official big-tech
statement on it. The guides above are practitioners' advice; treat them as that.
