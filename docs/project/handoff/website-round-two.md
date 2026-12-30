# Handover 2026-12-30: website, second round (the pages the first round did not reach)

> Status 2026-12-30: done as T651 to T659. From T653 on the plan was replaced by `website-simple.md`, after the owner asked for simpler pages.

Another agent implements this. Read `AGENTS.md`, `CLAUDE.md`, `docs/project/PROGRESS.md` and this file first.

## Context

The first round (Part 18, T641 to T650, PR 147) is merged and live. It improved the home page, leaderboard, question pages, lab index, tools and recruiter page. The owner now wants **more pages** to look better and be easier to use.

On 2026-12-30 I opened 45 page types of a real-data build at 1280 and 390 px, scanned all 127 pages that are not single questions, checked the live site, and looked at eight comparable sites. The weak part is now everything behind the first click: **51 experiment pages open with a raw table**, engineering pages are walls of text, and two pages show broken sentences.

**Decisions by the owner (2026-12-30, in chat)**

| Topic | Decision |
|---|---|
| Look | Charts first. Each results, experiment and engineering page opens with one plain sentence and one chart or diagram. Raw tables move below. Same palette and fonts. No motion, no colour per section. |
| About pages | Merge now. "About this project" joins the Case study and its old address forwards. The four role pages stay but lose repeated parts. |
| Moving inside a section | A slim row under the header with the pages of the current section. On phones it scrolls sideways. |

**Outcome:** on any page a visitor reads the answer first, sees it in a picture, and can reach the neighbouring pages in one click.

**Rejected earlier, do not bring back:** warm paper and teal, purple (hues 225 to 335), a dark hero, a sidebar menu, a theme toggle.

## How the site is built

1. `arena site build` (`src/arena/site/build.py`) loads the ledger once into a `SiteContext`.
2. Each module in `src/arena/site/pages/` returns its pages as name, title and values.
3. Jinja templates in `src/arena/site/templates/` render them. `toc.py` adds "On this page" and folds long tables. `content.py` holds the menu and `SITE_PAGES`, the list of every page with its section.
4. One stylesheet, `static/style.css`. Scripts are TypeScript in `site_ts/`, compiled by `make site-ts` into committed `static/*.js`.
5. The evening, morning and resolve workflows build and deploy to GitHub Pages. A merge shows up after the next of them.

**Why bugs reached the live site:** `make a11y` runs on a small offline build. Long names, 40 days of dates and five-digit numbers only occur in the real record.

## What comparable sites do

| Pattern | Seen at | Use here |
|---|---|---|
| Second row with the pages of the section | [Epoch AI](https://epoch.ai/benchmarks), [Our World in Data](https://ourworldindata.org/energy) | T652 |
| Chart before table, one takeaway per chart | Epoch AI, [ForecastBench](https://www.forecastbench.org) | T653, T654 |
| Few table columns, "Show all 47 entries" | [SWE-bench](https://www.swebench.com) | T653, T654 |
| Text on the left, chart on the right | Our World in Data | `.chart-split` exists; use it more |
| Contents list marks the current section; many users miss a sticky list otherwise | [NN/g](https://www.nngroup.com/articles/table-of-contents/) | T652 |
| At most two levels of folding | [NN/g](https://www.nngroup.com/articles/progressive-disclosure/) | All tasks |
| Do not fold what most readers need | [GOV.UK](https://design-system.service.gov.uk/components/details/) | Limits and verdicts stay open |
| Wordy tables fit about two columns on a phone | [NN/g](https://www.nngroup.com/articles/mobile-tables/) | T652 |
| Interval charts are often misread | [Padilla et al. 2021](https://pmc.ncbi.nlm.nih.gov/articles/PMC7868089) | Every interval chart has its verdict in words beside it |

## What is wrong today

**Broken, on the live site**
1. `de.html` prints sentences with the numbers missing ("Brier  gegenüber  für …"). In the template `c.values` is the dictionary's own `values` method, not the key. Three of its seven role cards are all titled "Data Science".
2. `lab/anomaly.html` prints program code (`{k: round(v, 3) for …}`). Cause: doubled braces in `src/arena/cli/lab_study.py:95`.
3. **Date labels touch on all five topic charts** ("25 Nov29 Nov"), on most forecaster pages and on the home page on phones. T643 was ticked for this, but the check did not hold on real data.
4. On phones the vertical axis cuts off the first digit of numbers from 10,000 up: 21 of 24 Wikipedia question pages checked, and the game.
5. Experiment pages repeat the same comparison without saying which test set it belongs to (QLoRA lists "qlora minus base" three times). `split` is in the data but not printed.
6. On `evals.html` the result tables are cut at 1280 px (1,224 px of table in 846 px).

**Misleading**

7. Findings calls H3 ("Nobody beats the base rate on exchange-rate direction") **contradicted**. The only comparisons that beat the base rate cover **1 to 5 questions**, all by retired forecasters. The rule in `src/arena/scoring/findings.py` has no minimum. See "For the owner".
8. Findings says "36 of 30 official days needed".
9. The forecaster list shows scores from different question sets side by side, as if they could be compared.
10. Two pages are called Experiments: weekly retraining (`experiments.html`) and the lab. The footer's "Experiments" opens the lab.

**Hard to read**

11. Raw ids: 76 on the QLoRA page, 100 on the vision page, 31 on LLM engineering, 8 in the forecaster list. Evals and backtests use run ids as headings.
12. `stack.html`: 2,190 words, 15 sections, card heights from 5 to 60 lines. Its best part, the table of 35 skills with proof, is folded away.
13. LLM engineering repeats one long sentence in six table rows. AWS lists nine costs of US$0.0000.
14. The architecture diagram is six narrow boxes of small text, shown on two pages.
15. Two breadcrumb styles ("/" and "›"), and none on five pages below the menu. `stack.html` and `data.html` have a different page head from the rest.

## Rules that limit the work

- **Presentation only.** Do not touch `src/arena/ops/jobs.py`, scoring, `findings()` logic, question templates, the forecaster set or the ledger. No new page addresses (freeze T594).
- **Integrity.** Every number comes from code (I5). Backtest and evaluation labels stay on every such page (I4). The base rate is on every board (I7). "Research, not advice" and the attributions stay visible (S12).
- **Text.** Do not write new decisions, results or personal facts. Reuse committed text. Do not write new German prose; a native review is still open.
- **Technical.** No new dependency, cookie, storage or third-party request. Pages work without JavaScript. Sizes and corners only through the tokens in `style.css`; media queries only at 26, 40, 48, 56 and 72 rem.
- **Protected paths:** `.claude/`, `.devcontainer/`, `.vscode/`, `.husky/`, `.pre-commit-config.yaml`, `.mcp.json`.
- **Git.** Work on a branch. Open a pull request only when the owner asks. The owner merges.
- **Never weaken a check or raise a limit.** Tests that change on purpose are named below.

**Limits with little room** (`tools/a11y/budgets.json`, measured on real data)

| Page | Now | Limit |
|---|---|---|
| Home at 1280 px | 2,952 | 3,000 |
| Recruiters at 1280 px | 2,709 | 2,800 |
| Lab at 390 px | 11,569 | 12,000 |

## Tasks

Add these as Part 19 in `docs/project/TASKS.md` and the owner's decisions to `DECISIONS.md`. Paths are under `src/arena/site/` unless they start at the repo root. Each task ends with `make check`, `make a11y` and a look at the real-data build at 1280 and 390 px, light and dark.

### T651 · Fix what is broken, and catch it next time (deps: -)

- **German page:** use `c["values"]`. Only the role "Data science" may use the last branch; skip cards that have no German text ("Evaluation engineering", "Models from scratch").
- **Anomaly page:** repair the string in `lab_study.py`. Re-run the study only if it reproduces the committed metrics exactly. Otherwise remove just the broken clause from the result file and its card, and record that in `DECISIONS.md`. Never type in thresholds.
- **Date labels:** `_day_ticks` in `charts.py` picks days by the space a label needs, keeps the first and last, and drops neighbours that would touch. One zero instead of two at the corner of the calibration chart.
- **Number labels:** in `qchart.py` the left margin follows the longest label instead of the fixed 40 units.
- **Experiment pages:** print the test set (`split`) with each comparison.
- **New checks:**
  - `tools/a11y/layout.js` fails when chart labels overlap or leave their chart.
  - A Python test builds the site with a Jinja `Undefined` that raises when printed, so a missing value can never reach a page as a blank.
  - A chart test uses 40 days of dates and values above 10,000.

Done when: all six are gone on the real-data build; each new check fails on the old code and passes on the new.

### T652 · Shared frame (deps: T651)
Files: `templates/base.html`, `macros.html`, `content.py`, `toc.py`, `static/style.css`, `site_ts/portfolio.ts`.

- **Section row:** built from `SITE_PAGES`, `aria-current` on the open page, not sticky, about 44 px high. Add a small table of short labels so ten fit in one line at 1280 px: Guide, Methods, Notes, Stack, Lab, Evals, LLM results, LLM usage, Cloud, Status. Not on the home page (height). On phones it scrolls sideways with the current page in view and a fade at the edge.
- **Breadcrumbs:** one style (`›`), only on pages below the row (forecaster, topic, experiment, note, question). The row replaces the `.trail`. `test_site_nav.py` expects `class="crumbs"` on deep pages; keep it.
- **Page opener:** a macro `answer(sentence, chip, chart)` on top of `page_head`. `stack.html` and `data.html` use the normal page head too.
- **Contents list:** marks the section in view (small observer in `portfolio.ts`; without JavaScript it stays as now).
- **Wordy tables on phones:** a class that turns each row into a small card with its column names. Number tables keep scrolling, with the first column fixed.
- **Page ends:** previous and next as two cards on experiments, notes and forecasters.
- **Names:** `experiments.html` becomes "Weekly retraining"; the address stays. The footer link says "Experiments lab".

Done when: every page in a section with three or more pages shows the row; no page has two trails; `layout.js` passes at 390, 1024 and 1366 px; the three limits above hold.

### T653 · Experiment pages (deps: T652)
Files: `templates/lab_experiment.html`, `pages/lab.py`, `charts.py`. This reaches the most pages (51).

```
Experiments lab › Fine-tuning and models built here
QLoRA fine-tune of Qwen2.5-1.5B on replayed power questions
[EVALUATION, not the live record]
[better]  QLoRA 1.5B beat the untuned model: Brier −0.009 (−0.015 to −0.003), 186 questions.
Decision: Kept as an experiment only …
------------------------------------------------------------
Differences, dot and interval around 0       | How to read this
  against untuned    ●—                      | Left of 0 is better.
  against base rate        —●                | If the line crosses 0,
  against ML                      —●—        | nothing is shown.
------------------------------------------------------------
Scores (one row per variant)  ·  What this does not show  ·  How it was run
```

- **Verdict:** from `first_comparison`, with its chip. 22 experiments have named comparisons. The others say "Descriptive: no comparison was registered" and open with their main numbers.
- **New `diff_svg`** beside `forest_svg`: differences around 0, wide and phone layout, `role="img"` and `<desc>`. First comparison on top. With several test sets show the one of the first comparison and fold the others, each named.
- **Scores:** split `arm / test set` into two columns; hide empty columns; fold beyond 10 rows. Bold the best value only where the direction is known (`brier`, `log_score`, `ece`, pinball).
- **Names:** through `plain_arms`; the raw id goes into `title`.
- **Decision line:** reuse the rows of `llm_engineering.py` where the experiment has one. Write none.
- **Limits** stay open. Hashes, versions, result file and cost go under "How it was run".
- **Pareto page:** place labels so they do not overlap, and regenerate the committed charts with `arena lab pareto`.

Done when: no raw id is visible outside `code` and `title` on any of the 51 pages; no table is cut at 1280 px; `test_lab_results.py` passes unchanged.

### T654 · Evidence pages (deps: T653)

- **Findings:** each hypothesis shows its status, one sentence, and its comparisons in `diff_svg` with the number of questions. Comparisons with fewer questions than `MIN_DAYS` (30) go into a group "Too few questions to read". If a status rests only on that group, say so next to the status. The status itself stays as computed. The first box reads "36 official days. Statements start at 30."
- **LLM evals:** first one table of all runs (date, topic, questions, best variant, difference to the base rate), then each run with a readable title such as "Electricity, 90 questions, 30 Nov". Five columns stay; versions, hashes, tokens and caps go into the fold.
- **Weekly retraining:** the 14-line timeline becomes a grid, one row per topic and one column per week, marked kept or promoted. Only the newest run is open. Reasons use both scores in words.
- **Backtests:** one chart per topic at the top (each model, the base rate, "same as last time"), then the cards. Readable titles; ids inside the card.
- **Forecast audit:** dates and skip reasons in words. The rest already works.

Done when: no heading is a run id; the backtest and evaluation labels are still at the top of their pages.

### T655 · Topics and forecasters (deps: T652)

- **Topics list:** the topic icon, one line about the source, the best forecaster with its interval, the newest question.
- **Topic page:** best forecaster and score chart first, then the kinds of question as one table (example, count) with one fold for all exact rules, then sources and newest questions.
- **Forecaster list:** four groups (headline, other live, experimental, retired) from the flags in `src/arena/forecasters/catalog.py`. Rows instead of 21 equal cards: name, one sentence, score, and the base rate **on the same questions**. State that rows are not a ranking and link to the leaderboard.
- Ids in the descriptions become names (`plain_ids`).

Done when: the base rate is visible in the list; `test_topics.py` and `test_profiles.py` pass.

### T656 · Engineering pages (deps: T652)

- **Architecture diagram:** redraw `_arch.html` as three by two larger steps with an icon, a title and one line. Keep `.arch-step` and `.stage-explanation`; `portfolio.ts` uses them.
- **Tech stack:** the skills table comes first and open, grouped by area, first ten rows shown. The 15 sections become six. Long card text becomes one sentence plus a fold.
- **LLM engineering:** a list instead of the wide table: experiment (linked to its page), result, cost, short decision. The repeated sentence appears once above. Chart text at normal size.
- **LLM usage** (`llm.html`): a chart of calls or tokens per day from the data already in the folded table. Only the newest trace file is shown; older ones fold.
- **Cloud (AWS):** opens with what is switched on and what it cost this month. The zero lines become one sentence with the table in a fold.
- **Notes:** the list becomes cards with the note's small diagram. In a note, diagram and text sit side by side from 56 rem.
- **API:** same page head and code style as Open data.

Done when: `stack.html` is under 6,000 px at 1280 (8,577 today) and `llm-engineering.html` under 6,000 (7,998 today); no fold sits inside a fold.

### T657 · Merge the About pages (deps: T656)
Files: `case-study.html`, `about.html`, `role.html`, `pages/legal.py`, `pages/hiring.py`, `content.py`, `faq.py`, `seo.py`.

- **Case study** gains from About: the research question with a link to the four hypotheses, the architecture diagram, and "How it was built". It opens with the verdict chip and shows its results as a chart. It also renders an owner-written `about.md` if one exists.
- **`about.html`** becomes a forward through the existing `moved.html`, as `recruiters-ml.html` already does. Take it out of `SITE_PAGES` and `TOC_PAGES`, and point `faq.py:355` to the case study.
- **"What this project demonstrates"** (eight cards) goes; the role pages and the skills table cover it.
- **Role pages:** decision, three things to try, proof table, contact. Remove links that repeat the proof table. Keep the seven role cards the tests expect.
- **T598** in `TASKS.md`: remove the part that is now done.

Change on purpose: the `about.html` assertions in `test_site.py:120`, `test_site_pages.py:267` and `test_home_hero.py:53` move to `case-study.html`, with the same wording and the same escaping check.
Done when: `test_recruiter_cards.py` and `test_try_links.py` pass unchanged; the old address forwards; no visitor page links to it.

### T658 · Records and final check (deps: T651 to T657)

- Remove unused CSS. Update `DECISIONS.md`, `CHANGELOG.md`, `PROGRESS.md` and page heights before and after.
- Add H116 (below) to `docs/project/HUMAN_TODO.md`.

Done when: the verification below passes on the final commit.

**Order:** T651 alone can go live first. Then T652, T653, T654. T655 and T656 are independent, but all tasks edit `style.css`, so work one after another. T657 last.

## Reuse, do not rebuild

| Need | Already there |
|---|---|
| Names for ids and lab variants | `plain_ids`, `plain_arms` in `build.py`; `src/arena/naming.py` |
| Verdict of an experiment | `first_comparison`, `verdict_counts` in `pages/lab.py` |
| Interval charts and marks | `forest_svg`, `series_class` in `charts.py`; `interval_mark`, `verdict_chip` in `macros.html` |
| Chart beside text, icons, dates | `.chart-split`; `_icons.html`; the `day` filter |
| Section and description of each page | `SITE_PAGES`, `PAGE_GROUP` in `content.py` |
| Forwarding page | `templates/moved.html` |

## Verification

Set up once: `make setup`, then `npm ci --prefix tools/a11y` and `npm ci --prefix tools/site-ts`. For every task:

```bash
make check
```
```bash
make a11y
```
```bash
make site-ts && git status --short src/arena/site/static
```

**Then on real data. This is the step that would have caught today's bugs:**

```bash
git clone --branch ledger --single-branch https://github.com/JASHD12/forecast-arena.git _ledger_report
```
```bash
.venv/bin/arena --ledger-dir _ledger_report site build --out site
```
```bash
node tools/a11y/layout.js site
```

Both folders are ignored by git. Never commit from the ledger checkout. Look at:
1. One page of each kind at 1280 and 390 px, light and dark; the section row also at 1024 px.
2. Experiments: `qlora-r1` (33 comparisons), `agent-skills` (one), `tsfm-own-r1` (none, wide table), `pareto`, `anomaly`.
3. JavaScript off: section row, contents list and experiment pages still work.
4. Keyboard only: section row, folds, phone tables.
5. After the owner merges and the site deploys: `make smoke-site`.

`test_cli_tree.py` fails on Python 3.13, which strips help-text indentation. CI uses 3.12 and passes.

## For the owner (H116)

H3 is shown as "contradicted" because of comparisons with 1 to 5 questions. The hypotheses were written down before the data, so changing the rule now needs your decision. This plan only makes the small numbers visible. Options: keep the rule and the note, or add a minimum number of questions as a dated, public change.

## Not part of this

Changes to scoring or hypothesis rules, the read-out page (T601), the decision page (T604), new menu labels (rest of T598), README changes, new forecasters or experiments, new German text.
