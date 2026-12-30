# Make the site simple: less on every page

## Context

On 2026-12-30, while Part 19 (website, second round) was being built, the owner said the pages look **cluttered** and should be **simple and user friendly**. This plan changes the rest of Part 19 so that every task removes or folds things first.

What makes the pages crowded today (real-data build, 1280 px):

| Page | What a visitor meets |
|---|---|
| Home | Nine blocks, about 790 words, three buttons, two tabs, the same standings in two places |
| Row under the header | Up to ten links on every page, under a menu of five |
| Findings | 4,320 px, about 20 comparisons printed as text under one hypothesis |
| Experiments lab | 5,603 px, all 51 experiments listed one below the other, each with a line of statistics |
| Status, Methods, Evals, Guide | 5,600 to 7,000 px each, 1,100 to 1,500 words on most of them |

**Owner's choices (2026-12-30)**

| Topic | Choice |
|---|---|
| Home | Four blocks: the answer, one question to try, the standings, three of today's questions |
| Row under the header | Four or five main pages, the rest under "More" |
| Technical detail | One sentence, one chart and a short list or table per page. The rest sits in closed folds at the bottom. Nothing is deleted. |

**Still valid from before:** charts first, same palette and fonts, About merges into the Case study. Not wanted: warm paper and teal, purple, dark hero, sidebar menu, theme toggle, motion, a colour per section.

## Five rules for every page

1. **One message on top:** title, one sentence, then the chart or list the page is for.
2. **At most four open sections.** Everything else goes into closed folds under one last heading, "Details". No fold inside a fold.
3. **Say it once.** A number or explanation that has its own page becomes a link.
4. **Short lists:** at most 10 rows open, then "Show all". Tables show at most five columns; the others are in the fold.
5. **Fewer boxes:** a card only for something you can click or use. Plain text gets space, not a border. One solid button per page.

These always stay open: evaluation and backtest labels (I4), the base rate on every board (I7), the limits of an experiment, "research, not advice" and the data attributions (S12).

## Tasks

Paths are under `src/arena/site/` unless they start at the repo root. One commit per task, one after another, because all edit `static/style.css`.

### T653 · Finish the experiment pages (in the working tree, not committed)
The pages already open with a verdict and a chart. Left to do:
- My last edit script stopped at its first change, so none of it was applied: wrap chart labels instead of cutting them with "…" (`diffchart.py`), draw the cost charts larger, shorten five long lines in `lab_view.py` and `tests/unit/test_lab_view.py`.
- Apply the rules: scores beyond the first table, notes and other test sets go under "Details".
- Re-run every check, because the last full run was on the version without these edits.

### T659 · Simple frame and home page (new, next)
Files: `templates/base.html`, `index.html`, `_forecast.html`, `content.py`, `seo.py`, `static/style.css`.

**Section row.** Mark the main pages in `content.py`; `section_rows` in `seo.py` returns main and other pages. "More" is a `<details>`, so it works without JavaScript. If the open page is under "More", its name is shown in the row.

| Section | Always visible | Under "More" |
|---|---|---|
| Results | Leaderboard, Findings, Topics, Forecasters | Calibration, Euro value, Backtests, Retraining, Audit |
| How it works | Guide, Methods, Lab, Stack | Notes, Evals, LLM results, LLM usage, Cloud, Status |

Sections with five pages or fewer show all of them.

**Home**

```
Can an AI agent beat a classical model?
[No difference shown] After 30 official days …          [Try today's question]
---------------------------------------------------------------
One question to try              |  Standings (official)
chart, slider, reveal            |  4 forecasters, score and interval
---------------------------------------------------------------
Three of today's questions                 See all 47 questions →
---------------------------------------------------------------
Ledger verified · official since … · Built by Jashdeep Singh
```

| Leaves the home page | Where it is instead |
|---|---|
| Score-over-time chart and its table | Leaderboard, below the standings |
| One-year electricity backtest | Backtests, at the top |
| Evidence block, agent example | Guide ("Verify the record") and the question pages |
| Four facts (what, when, how, enough) | One short line plus a link to the Guide |
| Yesterday's results | Questions archive |
| Second and third button, long read-out line | The menu; Findings |

The resolved replay stays as a small text link in the question card. The author link and the notes for "no batch today" and "no forecasts yet" stay.

**Footer:** three link columns stay. The two notices and the attributions stay visible in smaller, calmer text.

**Tests that change on purpose** (same assertion, new page): the backtest figures in `test_home_hero.py:37` move to `backtests.html`; the "Play a round" link in `test_site_layout_markup.py:25` and the yesterday line in `test_site_evening.py:56` follow their content; `test_site_frame.py` learns about "More". `tools/a11y/play.js` keeps testing the question card.

Done when: home is under 2,000 px at 1280 and 4,200 px at 390 (now 2,952 and 6,529) and under 400 words (now 791). Then lower the limits in `tools/a11y/budgets.json` to match, so it cannot grow back.

### T654 · Findings, lab list, evals, retraining, backtests, audit
- **Findings:** four hypotheses, each with status, one sentence and a chart of at most five comparisons with the number of questions. The rest goes into one fold each. Comparisons under 30 questions are grouped as "Too few questions to read"; if a status rests only on them, the page says so. The status itself is not changed. The power analysis goes under "Details". The first box reads "36 official days. Statements start at 30."
- **Lab:** the featured experiment, search and filters, then the seven areas as closed groups with their counts. One line per experiment: title and result. Search opens the matching groups.
- **Evals:** one table of all runs with readable titles; each run in a fold.
- **Retraining:** a grid, one row per topic and one column per week; only the newest run open.
- **Backtests:** one chart per topic, then the model cards in folds.
- **Audit:** dates and skip reasons in words.

### T655 · Topics and forecasters
- **Topics list:** icon, one line, best forecaster. **Topic page:** best forecaster and chart, the kinds of question, the newest questions; exact rules in one fold.
- **Forecaster list:** four groups in rows instead of 21 cards. Only the headline group is open. Each row shows the base rate on the same questions. The page says it is not a ranking.

### T656 · Guide, Methods, Status, Stack, LLM pages, Cloud, Notes
- **Status:** "Is it working today?" in one line, then the last seven days. The other sections go under "Details".
- **Guide and Methods:** short answers first; Methods shows its four main steps, the rest in folds.
- **Stack:** the skills table first, ten rows; 15 sections become four plus "Details". The architecture picture has six larger steps with an icon and one line.
- **LLM results, LLM usage, Cloud:** one sentence, one chart, one short list.
- **Notes:** cards with their small diagram.

### T657 · Merge About into the Case study
As approved before: `about.html` forwards through `templates/moved.html`; the case study gains the research question, the architecture picture and "How it was built". The eight "What this project demonstrates" cards go because the role pages and skills table cover them. Role pages keep four parts: decision, three things to try, proof table, contact. The `about.html` assertions in `test_site.py:120`, `test_site_pages.py:267` and `test_home_hero.py:53` move to `case-study.html`.

### T658 · Records and final check
Remove unused CSS. Update `DECISIONS.md` (including these choices), `CHANGELOG.md`, `PROGRESS.md`, `docs/project/handoff/website-round-two.md` and the page sizes before and after. Add H116 to `HUMAN_TODO.md`: hypothesis H3 is "contradicted" only because of comparisons with 1 to 5 questions; the owner decides whether the rule should get a minimum.

**Size targets at 1280 px, with folds closed**

| Page | Now | Target |
|---|---|---|
| Home | 2,952 | 2,000 |
| Findings | 4,320 | 2,800 |
| Lab | 5,603 | 2,500 |
| Status | 7,026 | 2,500 |
| Methods, Evals, Guide | 5,600 to 5,800 | 3,500 |
| Stack | 8,479 | 3,500 |

If a page misses its target because something must stay open, I report that instead of hiding it.

## Limits

- Presentation only: no change to scoring, hypothesis rules, forecasters, question templates, the ledger or `src/arena/ops/jobs.py`.
- Page addresses stay. No new dependency, cookie, storage or outside request. Pages work without JavaScript, and links into a fold open it.
- Every number still comes from code. No invented text about results, no new German text.
- No check is weakened and no limit is raised.
- Work stays on `claude/intelligent-einstein-ovn04i`. No pull request unless the owner asks.

## Reuse

| Need | Already there |
|---|---|
| Sentence with a verdict chip, previous and next | `answer`, `pager`, `verdict_chip`, `interval_mark` in `templates/macros.html` |
| Charts | `diff_svg`, `bars_svg` in `diffchart.py`; `forest_svg`, `race_svg` in `charts.py` |
| Plain names | `plain_note`, `arm_name`, `set_name` in `plain.py` |
| Folding long tables | `fold_tables`, `mark_fold` in `toc.py` |
| Three question cards | `pick_cards` in `shaping.py` |

## Verification

For each task: lint, types, unit tests and the offline end-to-end run (`make check`), `make a11y`, `make site-ts` with no leftover difference. Then on a build from the real ledger:

1. `node tools/a11y/layout.js site`: nothing cut or overlapping at three widths.
2. Measure height, words and open sections against the targets.
3. Look at the changed pages at 1280 and 390 px, light and dark.
4. JavaScript off and keyboard only: "More", the folds, the question card and links into folds.
5. Check that everything taken off the home page can be found on its new page.

`test_cli_tree.py` fails here only because this machine has Python 3.13; CI uses 3.12.
