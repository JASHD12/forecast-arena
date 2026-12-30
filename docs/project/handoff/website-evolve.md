# Handover 2026-12-29: evolve the website (clearer, better looking, easier to use)

Another agent implements this. Read `AGENTS.md`, `CLAUDE.md`, `docs/project/PROGRESS.md` and this file first.

## Context

The owner wants the pages of https://jashd12.github.io/forecast-arena/ to look better and be easier to use. On 2026-12-29 I read the templates, stylesheet, chart code and browser checks, and opened 25 page types of the live site at 1280 and 390 px. All 25 load, and none is wider than the screen. The palette and fonts work. What fails is hierarchy, repetition, charts and small bugs, and the home page never answers its own headline.

**Decisions by the owner (2026-12-29, in chat)**

| Topic | Decision |
|---|---|
| Look | Evolve it. Keep the light-blue palette and both fonts. Add hierarchy, topic icons and colour, better charts, fewer identical white boxes. |
| First reader | Hiring managers. In 30 seconds they see the result, something to try, and who built it. |
| T598 | Do its home part now: published verdict and three links to existing pages. Leave the new menu labels, the merge of the About pages and new pages to T598. |

**Outcome:** a visitor can say within 30 seconds what was tested, what came out, and who built it.

**Already rejected by the owner, do not bring back:** warm paper and teal, purple (hues 225 to 335), a dark hero, a sidebar menu, a theme toggle.

## What is wrong today

**Bugs**
1. The header wraps to two rows (103 px) up to 1280 px wide, a common laptop width. Five items need about 700 px. Its edges also miss the content column.
2. The home page reads "How2026-12-28turned out". `details.fold-table > summary` is a flex box (`style.css:908`), so text around a wrapped date loses its spaces. The "See all 47 questions for …" button has uneven gaps for the same reason.
3. Chart axes show impossible or odd values: page views of −1,190, ticks such as 448 and −9.17. The threshold label is crossed by the line, and the calibration axis title overlaps "0.5".
4. On Status, the LLM usage table is clipped. On Methods, two folds carry the same name.
5. On `value.html`, inputs and buttons are unstyled, and the "Try it" card is empty until its data loads.

**Hierarchy**
6. The home page asks "Can an AI agent beat a classical model?" and only says the agent beat the base rate. The first read-out is published: no difference shown, 420 questions, 30 days.
7. In the standings bars, short means better. Readers expect the opposite.
8. The leaderboard shows the same numbers three times (podium, chart, table). A question page stacks about ten disclosures for AI runs and prints the rule twice.
9. The lab lists 51 experiments with no verdict filter. The archive opens 2 days of 47 rows each.

**Consistency**
10. One forecaster has up to three colours (`series_class`, `bar_class`, `sfill`).
11. Visitors see raw names: ISO dates, `gust gt`, `not_sampled`, `agent_quant (weather) against agent`.
12. The stylesheet has 52 font-size declarations, 16 corner radii and 29 `max-width` media queries.
13. Notes run about 1,060 px wide, far too long to read. Elsewhere the right third of the page is empty.

## Rules that limit the work

- **Presentation only.** Do not touch `src/arena/ops/jobs.py`, scoring, question templates, the forecaster set or the ledger. No new pages (freeze T594).
- **Integrity.** Every number comes from code (I5). Live and backtest stay apart and labelled (I4). The base rate is on every board (I7). "Research, not advice" and the source attributions stay visible on every page (S12, SPEC 11).
- **Technical.** No third-party requests, cookies, storage or new dependencies. Reading works without JavaScript. Light and dark follow the system.
- **Protected paths** (`CLAUDE.md`): `.claude/`, `.devcontainer/`, `.vscode/`, `.husky/`, `.pre-commit-config.yaml`, `.mcp.json`.
- **Git.** `main` rejects direct pushes (H21). Work on a branch. Open a pull request only when the owner asks. The owner merges.
- **Never weaken a check to pass it.** The only tests this plan changes on purpose are named in its tasks.

**Checks with almost no room**

| Check | Now | Limit |
|---|---|---|
| Home height at 1280 px (`tools/a11y/budgets.json`) | 2,987 px | 3,000 |
| Recruiters height at 1280 px | 2,790 px | 2,800 |
| Lab height at 390 px | 11,681 px | 12,000 |
| Bottom of `.fa-reveal` on a phone (`tools/a11y/play.js:100`) | 838 px at 390 wide, 841 at 320 | 844 |

Measured on the live site; the checks run on the offline build, so measure that first. Each addition needs an equal removal. Do not raise a limit.

**Markup the checks rely on:** the `.fa-*` classes used in `tools/a11y/play.js`; the five `NAV` addresses; `.st-note` as "N questions · D days"; `class="toc"`; `.fold-table`; `.duo`; the ids `spotlight`, `today`, `r-what`, `contribution`, `verify-forecast`, `all-forecasts`. Before editing a template, run `grep -rn "<class>" tests tools/a11y`.

## Setup

Neither Node folder is installed in a fresh clone. Run each once, then take "before" screenshots.

```bash
make setup
```
```bash
npm ci --prefix tools/a11y
```
```bash
npm ci --prefix tools/site-ts
```
```bash
make check && make a11y
```

## Tasks

First add these as Part 18 in `docs/project/TASKS.md` (highest id today: T640). Record the owner's three decisions in `DECISIONS.md`. Each task ends with `make check` and `make a11y` green and screenshots at 1280 and 390 px, light and dark.

### T641 · Foundations (deps: -)
Files: `static/style.css`, `templates/base.html`, `tests/unit/test_stylesheet.py`. Paths are under `src/arena/site/` unless they start at the repo root.

- **Type:** seven size tokens, about 12, 14, 16, 18, 22, 28 px and `clamp(32px, 4vw, 44px)`. Headline letter-spacing −.025em instead of −.042em.
- **Corners:** three tokens, 8 px, 14 px and pill.
- **Test:** `font-size` and `border-radius` may only use tokens, except text inside SVG.
- **Media queries:** use at most five widths.
- **Line length:** `.note` gets the 75ch limit that paragraphs already have.
- **Surfaces:** white cards only for things a reader opens or operates. Plain sections sit on the page with a heading and space. Tint one block per page, the answer.
- **Header:** one row from 48rem up, same width as the content column. Remove the wrap block at `max-width: 80rem`. Keep the phone menu.
- **Footer:** three groups (Results, How it works, Project). Disclaimer and attributions stay open below them.
- **Controls:** `input`, `select`, `button` and range sliders get `font: inherit`, `accent-color: var(--accent)`, a visible focus ring and 44 px height.
- **Spacing bug:** never put bare text next to a date in a flex box. Make `.fold-table > summary` a block with a positioned marker, and wrap button labels in one `<span>`.

Done when: the header is one row at 1024, 1280 and 1440 px and lines up with the content; "How 28 Dec turned out" has its spaces (T642 supplies the date format); the new token test passes.

### T642 · Shared parts (deps: T641)
Files: `build.py`, `templates/macros.html`, new `templates/_icons.html`, `charts.py`.

- **Dates:** a `day` filter that returns `<time datetime="2026-12-29" class="nw">Tue 29 Dec</time>`, with the year when it is not the build year. Use it in headings, cards, notes and buttons. Keep ISO in tables, evidence blocks, file names and ids. `nowrap_dates` in `typography.py` stays for the rest.
- **Icons:** one macro with five simple line drawings (power, weather, attention, markets, crypto), inline SVG, `aria-hidden`, always beside the topic name. Icon in `--c-<topic>` on a `color-mix` tint of it. Text on the tint uses the page ink: power and crypto colours reach only 4.4:1 there.
- **Forecaster colour:** use `series_class(fid)` everywhere and remove `bar_class`.
- **Verdict chip:** a macro for the wordings in `src/arena/analytics/readout.py` (`_label`): supported, no difference shown, too early to tell. The words carry the meaning, not the colour.
- **Names:** use the existing `plain_title`, `plain_ids`, `fname`, `dname` and `skip_text` wherever a raw id reaches a visitor. Keep the id in a `title` attribute or an evidence table.

Done when: a unit test covers the date filter; on the built home, leaderboard, lab and question pages no raw id appears outside `code`, `title` and evidence tables; `python scripts/colour_check.py --check` passes.

### T643 · Charts (deps: T642)
Files: `charts.py`, `qchart.py`, `tests/unit/test_race_chart.py`, `tests/unit/test_qchart.py`.

- **Size:** wide charts stop at about 47rem. Beside them (new `.chart-split`, stacked on small screens) go the takeaway in one sentence, the legend and "how to read this". Today chart text is stretched to 24 px on a laptop.
- **Ticks:** round steps (1, 2 or 5 times a power of ten). Never below zero when no value is below zero.
- **Threshold label:** a halo in the surface colour, placed on the side with more room.
- **Labels:** dates as "23 Nov"; no legend that repeats the end labels.
- **Score marks:** a dot with its interval replaces bars for Brier scores. Axis note: "further left is better".
- **Probability strip:** a new small 0 to 100% strip with a different marker shape per forecaster, and the numbers next to it as text.
- **Keep:** exactly two layouts per chart, `role="img"`, `<desc>`, `qobs`, `ref-line`, and "always 50% = 0.25".

Change on purpose: the day-label assertions at `tests/unit/test_race_chart.py:77` and any like it.
Done when: tests cover ticks for page views, negative temperatures and a flat series; no label overlaps another on the five topic charts and the calibration chart.

### T644 · Home (deps: T643)
Files: `pages/home.py`, `pages/data.py` (`HomeData`), `templates/index.html`, `templates/_forecast.html`, a new loader with its tests.

```
Can an AI agent beat a classical model?
[No difference shown]  After 30 official days and 420 shared questions, neither is ahead.
Brier difference +0.006 (95% interval −0.008 to 0.021).  Read the report
[See today's forecasts]  [Try a decision]  [Inspect the research]
---------------------------------------------------------------
Predict and reveal (existing demo)    |  Standings: dot and interval
---------------------------------------------------------------
What is predicted | When it is locked | How it is scored | Is it enough?    Built by Jashdeep Singh →
Questions for Tue 29 Dec: cards with icon, title, probability strip
How yesterday turned out
```

- **Verdict:** a loader reads `docs/report/readout.json` and takes the newest window with `status: "complete"`. Label, counts, difference and interval come from the entry `agent` against `ml`. Write one sentence per label, including "supported" either way; never hard-code this result. Only state comparisons that are in the file: it has `ml` against `base_rate` but not `agent` against `base_rate`.
- **Missing file:** show today's subtitle instead. The Docker image has no `docs/`.
- **Two records, two labels:** the verdict is the fixed read-out window; the standings are the running record. Say so next to each.
- **Actions:** `#today`, `value.html`, `lab.html`. When T604 is live, the second link changes there.
- **Phone:** order is headline, verdict, demo, actions, standings. Room above the button comes from the overline (23 px), the "Biggest disagreement" line (46 px), the chart caption (41 px, move it below) and the old subtitle (42 px). The verdict may use at most about 100 px; put the interval below the demo on phones.
- **Laptop height:** the smaller charts free space. If that is not enough, shorten the outcomes list, not the verdict.
- **Fact strip:** four short facts, and "Built by Jashdeep Singh" linking to `recruiters.html`. It replaces the "My contribution" link in the demo card.

Then edit T598 in `TASKS.md`: remove its home part; keep the menu labels, the merge of the About pages and the T604 link.
Done when: tests cover complete, pending and missing read-outs and all label types; the first screen at 1280 × 800 shows verdict, actions and the start of the demo; `play.js` and `budget.js` pass with unchanged limits.

### T645 · Results pages (deps: T643)
Files: `leaderboard.html`, `forecaster.html`, `calibration.html`, `pages/results.py`.

- **Leaderboard:** one sentence with the answer, one interval chart, one sortable table with the base rate marked as reference, then everything else in at most four named folds. Remove the podium. Keep the sample size, `details.lb-more` and the second sortable header.
- **Forecaster pages:** who it is in one sentence, score against the base rate, reliability chart, then best and worst calls by question title.
- **Calibration:** small charts in a grid with one shared explanation instead of one per chart.

Done when: no number appears twice above the first fold on the leaderboard; best and worst calls show titles.

### T646 · Question pages and archive (deps: T643)
Files: `question.html`, `questions_index.html`, `site_ts/archive.ts`.

- **Question:** title, state, chart with threshold, then the probability strip with a list. All AI runs go into one "How the AI answered" fold with one row per run. The rule appears once. Previous and next links use `plain_title`.
- **Archive:** only the newest day starts open. On phones a row is two lines: title, then topic icon, state and answer (about 72 px instead of 140).

Done when: a question page has at most four top-level folds; the archive on a phone is under half of today's 16,714 px; old archive links, search and paging still pass in `play.js`.

### T647 · Lab and tools (deps: T642)
Files: `lab.html`, `value.html`, `play.html`, `ask.html`, `site_ts/portfolio.ts`, `site_ts/charging.ts`, `site_ts/chat.ts`.

- **Lab:** counts per verdict at the top, filter buttons by verdict beside the existing search (`#lab-filter`), a verdict chip on each entry, readable names. Replace `<meter>` bars with the numbers, or a scale that shows the difference. Without JavaScript the full list shows and the filters are hidden (`needs-js`).
- **Value tool:** styled controls from T641; a loading state with a fixed height so the page does not jump; a real legend; chart text at least 12 px; plan marks clear of the axis labels.
- **Play:** the first question comes before the long note; the note moves into a fold.
- **Ask:** the conversation opens at its start, with three example questions as buttons.

Done when: `make site-ts` leaves no uncommitted change; all four pages work by keyboard and at 390 px; the value tool never shows an empty card.

### T648 · Long reading pages (deps: T642)
Files: `status.html`, `methods.html`, `guide.html`, `data.html`, `llm-engineering.html`, `findings.html`, `macros.html` (`page_head`), `toc.py`.

- **Contents:** from about 75rem, "On this page" sits in a sticky column on the right. CSS only, with `.wrap:has(> .toc)`. Below that width it stays as now. It fills the empty third.
- **Page head:** drop the small label when it repeats the title or breadcrumb. This saves about 100 px per page.
- **Status:** first line says whether today's run worked. Wide tables get the full width. Skip reasons in words.
- **Folds:** each table fold is named after its table, not "Show Table (N rows)".

Done when: no paragraph is wider than 75ch on these pages; no two folds on a page share a name; `layout.js` passes at 1366, 1024 and 390 px.

### T649 · Recruiter pages (deps: T642)
Files: `recruiters.html`, `recruiters-ml.html`, `recruiters-student.html`, `role.html`.

- One main button and two text links instead of four wrapping buttons.
- The verdict chip from T644 near the top.
- Merge "Five things worth 30 seconds" links and role cards where they point to the same page: each role card holds its three links.
- Experience as a simple timeline, from text already on the page. Do not invent or infer personal facts; H100 is still open.
- The breadcrumb says "About me", like the menu.

Keep exactly one `class="duo"`, 4 role cards per page (7 in total), "Five things worth 30 seconds" and the `guide.html#verify` link.
Done when: `test_recruiter_cards.py` and `test_home_hero.py` pass unchanged and the height is under 2,800 px.

### T650 · Images, records, final check (deps: T644 to T649)
- Regenerate the social image with `tools/og/render.js` (it must still be 1200 × 630) and `docs/img/home.png` with `scripts/screenshots.py`.
- Remove CSS that no template uses.
- Update `docs/project/DECISIONS.md`, `CHANGELOG.md` and `docs/project/PROGRESS.md`. List before and after heights of the ten main pages.

Done when: the full verification below passes on the final commit.

**Order:** T641, T642, T643, T644 first; that alone fixes what a hiring manager sees. T645 to T649 are then independent. All of them edit `style.css`, so do them one after another.

## Reuse, do not rebuild

| Need | Already there |
|---|---|
| Readable names and titles | `src/arena/naming.py`: `plain_title`, `forecaster_name`, `domain_name` |
| Ids to names in text | `plain_ids` filter in `src/arena/site/build.py` |
| Interval chart, race chart, colours | `forest_svg`, `race_svg`, `series_class` in `src/arena/site/charts.py` |
| Question charts | `series_svg`, `small_svg` in `src/arena/site/qchart.py` |
| Folds and contents | `add_toc`, `fold_tables` in `src/arena/site/toc.py` |
| Cards and outcomes for the home page | `pick_cards`, `split_outcomes` in `src/arena/site/shaping.py` |
| Verdict wording | `src/arena/analytics/readout.py`, written to `docs/report/readout.json` by `scripts/tech_report.py` |

## Verification

Offline, for every task:

```bash
make check
```
```bash
make a11y
```
```bash
make site-ts && git status --short src/arena/site/static
```

On real data, before T644 and T650 are called done. The offline build is small and hides long titles and long lists.

```bash
git clone --branch ledger --single-branch https://github.com/JASHD12/forecast-arena.git _ledger_report
```
```bash
.venv/bin/arena --ledger-dir _ledger_report site build --out site
```

Both folders are ignored by git. Never commit from the ledger checkout.

Then look at the result:
1. Home, leaderboard, one open and one answered question, archive, lab, value, status, recruiters: at 1280 and 390 px, light and dark. Header also at 1024 px.
2. JavaScript off: home, archive and lab still show everything.
3. Keyboard only: demo, archive filters, lab filters, value tool.
4. Build once with `docs/report/readout.json` moved away: the home page falls back and nothing breaks. Put it back.
5. After the owner merges and the site deploys: `make smoke-site`.

## Not part of this

New menu labels and merging the About pages (T598), the read-out page (T601), the decision page (T604), README changes beyond the screenshot and its caption, new forecasters or experiments, and any text about the owner that is not already on the site.

## Status

Approved by the owner in chat on 2026-12-29. Nothing on the website has been changed yet. The implementing agent starts with Setup, then T641.
