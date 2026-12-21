# Handover plan: Part 15 "Live use" for Forecast Arena

## Context

**Goal.** Hiring managers for full-time AI, ML, data science and software roles at large tech companies should be able to *use* this project in their browser, not only read about it. The site must also be correct and quick when they arrive.

**Where it stands.** Pull request 138 (merged 2026-12-21) put an interactive forecast on the home page and added archive search. On 2026-12-21 I used the live site as a visitor and measured it. This plan fixes what I found, then adds the four features the owner chose, then cleans up the code.

| Problem a visitor meets today | Evidence (2026-12-21) | Fixed in |
|---|---|---|
| Ask the Arena says the record is still a rehearsal ("0 of 5 clean days"). The official record began on 2026-11-23. | `phase_line` in `src/arena/site/shaping.py` ignores `StartDecision.existing` | T616 |
| In the US afternoon, the home page lists questions that have no forecasts yet, and Ask cannot give an estimate. | Evening run 20:02 UTC, next forecasts about 01:00 UTC; the code always takes the newest batch | T616 |
| Ask answers ordinary questions with unrelated text. "How does the agent work?" returns a passage about GitHub schedules. | 16 typical questions run through the live `chat.js`; the existing evaluation checks only the kind of reply | T617 |
| 137 of 1,585 question pages have a broken address (404) in the sitemap and share tags. | File names contain `%` and `seo.canonical` does not quote it; 20 of 20 sampled fail | T618 |
| Pages jump while loading, and the chosen theme is lost on the next page. | Layout shift: home 0.148, game 0.154, archive on a phone 0.187 (good is 0.1 or less) | T619 |
| The archive and the game are almost at the 600 KB page limit, and CI cannot see it. | 579 KB and 585 KB live; the archive grows about 11 KB a day; CI measures a small test site | T620, T623 |
| The game asks for a forecast but shows no data, and its "see the data" link shows the answer first. | 0 of 300 live questions carry data | T623 |
| No page links to the running Hugging Face Space. The recruiter page shows no locations, notice period, work permit, LinkedIn or CV. | Owner items H104 and H100 are open | Owner |

**The owner's decisions (chat, 2026-12-21)**

| Question | Decision |
|---|---|
| New pages | None. The scope freeze (T594) stays; features go on existing pages. |
| Features | All four: fair game, cheat the record, watch an agent, what-if tools. |
| Visitors' own forecasts | Kept in a personal link. Nothing is stored in the browser or sent to a server, so the privacy page stays true. |
| Live AI | Recorded runs only, US$0. |

**For the owner: two things to know before approving**

1. **The threshold slider will work only on electricity questions.** The project's own pre-registered check failed for weather, crypto and exchange rates (`docs/lab/estimates-r1.md`), so the site must not offer estimates there. I had not checked this when I offered the slider.
2. **The archive list is split into one part per week** (T620). I count these as parts of the existing archive, not as new pages.

## Handing over

Attach this file and send the other agent this message:

```text
Implement the attached plan in JASHD12/forecast-arena. Read the plan, AGENTS.md and CLAUDE.md in full first.
Work on your own claude/... branch. Open one pull request per phase, A first; I merge them.
Do not ask me about choices the plan already makes. After each pull request, stop and report.
```

## Rules for the implementing agent

- **Start:** read `docs/project/PROGRESS.md` and Part 14 of `docs/project/TASKS.md`, and run `python scripts/status.py`.
- **Commits:** one per task (`T###: summary`), each with `make check` green (about 10 minutes; run it in the background with a log). `main` changes only through pull requests that the owner merges (H21). If `main` moves, merge it into your branch; never force-push.
- **Do not touch:** `src/arena/ops/jobs.py`, live forecasters, prompts, scoring, question templates.
- **Read-outs:** never compute or show read-out numbers early. Comparisons use the published label ("too early to tell").
- **Visitors' input:** always labelled "practice, not part of the record"; never written to the ledger (I4).
- **Numbers:** computed by code from the ledger or a committed result file (I5). No paid call anywhere.
- **Site rules (SPEC 11):** no cookies, no browser storage, no analytics, no third-party requests; every page works without JavaScript.
- **Text beside the owner's name:** neutral wording, no "I", until the owner has read it (H114).
- **Outside facts** (GitHub limits, runner size, action versions): read the current docs and date them in `docs/SOURCES.md`.

**Traps found while planning**

- Some page files have a literal `%26` in their name, so their address must be quoted once more. `shaping.question_href` does it right.
- **What a visitor types goes after `#` in an address, never after `?`.** Browsers send a query to GitHub's servers, but never the part after `#`, and the privacy page says that text typed into Ask is never sent anywhere. Listen for `hashchange`, because a changed `#…` does not reload the page. `site/linkcheck.py` reads every `#…` as an element id today: let it accept those that contain `=`.
- Never re-serialise a ledger line in the browser. Python and JavaScript print numbers differently, which changes the hash.
- `tools/a11y/check.js` and `play.js` open pages from `file://`, where ES modules and `fetch` do not work. Keep one plain script per page with `module.exports` for Node (see the end of `site_ts/chat.ts`), and serve pages over HTTP where a test needs `fetch`, as `budget.js` does.
- Answers do not all come "tomorrow". Use each question's `resolve_after`: electricity the same afternoon, exchange rates the next day, crypto, weather and Wikipedia two days after the batch.
- What-if tools already exist on `value.html` (price history) and `audit.html` (costs). Do not duplicate them; T604 will merge those pages.

## Phase A · Fix what visitors meet today (pull request 1)

### T615 · Record the decisions
- Copy this file to `docs/project/handoff/live-use.md`. Add Part 15 to `TASKS.md` and H114 to `HUMAN_TODO.md`.
- `DECISIONS.md`, dated 2026-12-21 (owner decided, agent recorded): the table above and the two notes.
- SPEC 11, new amendment: "(owner approved 2026-12-21) a page may load its own self-hosted scripts (game, record check, what-if). Still no cookies, no storage, no third-party requests; every page stays usable without JavaScript."
- **Ids:** the highest on `main` are T608 and H112; the agent-memory plan reserves T609–T614 and H113. Check again and shift if needed.
- **Done when:** `status.py` lists T616–T633 and `make check` is green.

### T616 · Correct at every hour
- **Status:** `phase_line` returns "Official record since 2026-11-23 …" when `dec.existing` is set. Extend its test in `tests/unit/test_site_nav.py`.
- **Home:** the question list uses the newest batch that has forecasts (`site/pages/home.py`, `context.py`). One line says how many questions are already published for the next batch and that their forecasts follow after the morning run.
- **Ask:** `chatpack._estimates` uses the newest batch whose `ml` forecasts carry `meta["dist"]`, not the newest batch.
- **Done when:** a test with the clock at 21:00 UTC and a newest batch without forecasts shows probabilities on the home page and an electricity estimate in the pack, and no page or reply says "rehearsal" about the current record.

### T617 · Ask answers what visitors ask
- **Measure first.** Commit `evals/golden/ask-visitor-v1.jsonl` before any code change: 30 questions a hiring manager would type, each with the expected answer or page. Include: Who built this? How does the agent work? What is the tech stack? What does it cost to run? How is data leakage prevented? Does the AI agent beat the ML model? What went wrong so far? Show a question the AI got wrong. What did the agent predict for Berlin tomorrow? When is the first read-out?
- **Short answers before the document search.** One list of question, other wordings, answer and link, built in Python and used by both Ask and the FAQ on `guide.html`. Numbers come from `pages/roles.py::numbers`. Match with the existing `BM25` class in `chat.ts`.
- **Better document answers.** `docsReply` shows one passage with its heading and link, not three fragments from different files. Strip HTML comments and tags when the pack is built.
- **Place and day are enough.** When topic, place and day match published questions, list them with their probabilities.
- `tools/chat-eval/run.js` also checks the expected source.
- **Done when:** at least 27 of the 30 are right (report before and after), the results on `chat-v1.jsonl` are no worse, and no number is invented.

### T618 · Working addresses
- `seo.canonical` quotes the path (`urllib.parse.quote(path, safe="/")`). It feeds the sitemap, the canonical tag and `og:url`. File names stay, so old links keep working.
- `site/linkcheck.py` also resolves every sitemap and canonical address. `scripts/smoke_site.py` fetches 20 sitemap addresses, some with `%`.
- **Done when:** a unit test covers a title with `&`, and after the deploy all 20 sampled addresses answer 200.

### T619 · Pages that stay still
- **Theme:** remove the theme button, `initTheme` and the `[data-theme]` rules; the site follows the visitor's system setting, which already works. A button that cannot remember its state looks broken. Drop its checks in `play.js`; `check.js` still tests dark mode.
- **Layout:** controls that need a script (`.finder-open`, `.fa-switch`, `.fa-pick`, `.fa-search`, `.fa-pages`, `#game`) are in the HTML with their space reserved. A `<noscript><style>` block hides them without JavaScript.
- **Gate:** `budget.js` also measures layout shift, limit 0.1 for every page (`max_shift` in `budgets.json`).
- **Done when:** home, game and archive are below 0.1 at both widths on the live site, and the no-JavaScript checks pass.

### T620 · An archive that can grow
- `questions/index.html` and the topic lists show the newest 14 days and link to one part per week (`questions/week-2026-W51.html`), with the same template and rows.
- Search, filters and the share links from PR 138 still cover every question: the script loads `data/questions-index.json` on first use, or at once when the address carries a search. New share links use `#…`; the old `?…` links still work.
- **Checks at real size:** `tests/unit/test_site_scale.py` builds the archive from a synthetic year (365 days of 50 questions); `smoke_site.py` adds up each page's bytes, warns above 500 KB and fails above 600 KB. The game page joins the failing check in T623.
- **Done when:** the archive is under 400 KB before a click, old share links give the same results, and without JavaScript every question is two clicks away.

## Phase B · Live features (pull request 2)

### T621 · Script groundwork
- Move the game from `app.ts` to `site_ts/play.ts`, loaded only by `play.html`.
- Move the distribution maths (`lnGamma` to `probBelow`) from `chat.ts` to `site_ts/dist.ts`, shared with T626. In Node, `chat.js` must load it by itself, because existing tests start `chat.js` alone.
- Every new script exports its logic and is tested from pytest through Node, as `tests/unit/test_chat_estimates.py` does. `app.ts` and `portfolio.ts` have no such tests today; add them for sorting, search and the page finder.
- `tests/unit/test_site_ts.py` applies its "no `any`, no `@ts-ignore`" rule to every file in `site_ts/`.
- **Done when:** the output of `tools/chat-eval/run.js` is identical before and after the move, apart from latencies.

### T622 · Shorter question page
- Order: question, answer or lock time, the four headline forecasters (`COMMON_GROUP` in `scoring/boards.py`), chart, T626, T625, "Verify this forecast". All other forecasters sit in one disclosure.
- Each probability appears once in the open part. Today it can appear three times for up to 16 forecasters.
- **Done when:** a test finds every forecast, version, time, skip reason and hash still on the page.

### T623 · Fair game (`play.html`)
- **Rounds of five.** Each batch day has one fixed round, taken from the questions that have a chart: one per topic, then filled to five, always the lowest SHA-256 of `"play-v1:" + question_id`. The rule never sees forecasts or answers.
- **Data.** The build writes `data/play/<day>.json` per day: question, rule, chart and its points as known at forecast time, forecasts, `resolve_after`, state, answer. Reuse `shaping._question_chart` and `qchart.series_svg`, without the observed value.
- **Play.** Chart first, then the guess. An answered question is revealed at once; an open one shows the forecasters' numbers only after the visitor's guess, and when the answer is due.
- **Links.** `play.html#day=2026-12-20` starts the same round for a colleague. Adding `&p=60-35-80-50-20` is the visitor's personal link: opened later, it scores the answered questions against the four headline forecasters. A wrong value falls back to a normal round.
- **Honest labels.** "Practice. The page cannot check when these numbers were typed." "The forecasters locked at 09:30 UTC; you may know more." "Five questions prove little."
- Buttons: today's round, a past day, copy my link, copy the result as text. The home card gets the same small chart.
- The page no longer embeds 300 questions. Without JavaScript, or if a file does not load, it shows the latest answered round as a plain list. The note about the players' form, which was never set up, stays only on `status.html`. `data/game.json` stays for existing users.
- **Done when:** a test changes forecasts and answers and the round stays the same; no chart point is later than the forecast; link parsing is unit-tested; `play.js` plays a full round, opens a personal link and finds the visitor's numbers in no request; the page is under 300 KB.

### T624 · Try to cheat the record (`guide.html`, below "Check it yourself")
- **Data.** The build copies one sealed day, the newest with at least two later day seals: its questions and forecasts files byte for byte, its seal and the later seals. They load only on click.
- **Four checks in the browser** (WebCrypto, same rules as `ledger/seal.py` and `verify.py`): files match their sealed hash; every forecast is earlier than its lock; the day's chain hash fits; the next day links to it.
- **What the visitor can do:** change a probability or a time, delete or add a forecast, then "fix this day's seal too", then "rewrite every later day too".
- **Honest end.** After the last step every check passes, and the page says so: the chain alone cannot stop someone who rewrites everything. Earlier public copies would show it, and later the outside timestamps of T607. One exception to show: a time after the lock still fails, however often the day is re-sealed.
- State that two of the day's files are re-checked here and that the five commands above check all of them. Without JavaScript, show one worked example.
- **Done when:** in the browser test the untouched day passes all four checks, each change fails exactly the expected checks, and the full rewrite of a changed probability passes with the explanation.

### T625 · Watch an agent work (question pages, `llm-engineering.html`)
- **Timeline of each recorded run:** model call, the tools it asked for, next call, with time, tokens and cost. Failed tool calls are shown as failed.
- **Reuse:** `llm_obs.traces_by_question`, the price formula in `llm_obs.usage_rows` (move it to a function), `shaping.agent_trace_of_day` for one featured run on `llm-engineering.html`.
- Tool calls have no time stamp. Show the gap between two model calls as "between calls", not as tool time.
- **No cherry-picking.** Beside the featured run, say that it was picked for the most tool calls and how many answers used a tool (`llm_obs.tool_use_rows`). On 2026-12-20 only 1 of 12 `agent` answers did.
- The script adds play, pause and next, and respects "reduce motion". Without it every step is visible.
- **Done when:** tests cover a run with a failed tool, one without tools and one with `a2a_calls`, and the step totals equal the recorded totals.

### T626 · What-if tools
**a) Move the threshold (question pages)**
- Shown only if the `ml` forecast has `meta.dist` and `chatpack._estimate_gate` is not "not met" for the topic. That is electricity today; if its check fails later, the section disappears. Other topics get one line with the reason and a link to the card.
- A table of five thresholds from `arena.lab.estimates.prob_above` and `prob_below`; the script adds a slider that uses `dist.ts`. Label: `ESTIMATE_LABEL`, plus "calibration for electricity is not measured yet".
- **Done when:** at the real threshold the value equals the published ML probability within 0.001. I checked 30 of 30 electricity forecasts; the largest gap was 0.0000002.

**b) What breaks first as the load grows? (`case-study.html`)**
- `docs/DESIGN.md` section 7 names the limits in words; compute them. A table for 1, 10 and 100 times, and a slider up to 1,000.
- Rows: daily token cap, the 09:30 UTC lock, GitHub Pages size limit, site build, ledger check, prediction API. Each shows the value now, the limit, the factor at which it breaks and the fix. Sources: the ledger's run records and traces, `config.py` and the result files named in section 6.
- Say that it assumes straight-line growth and is not a load test. Example from 2026-12-20: 814,465 of 1,500,000 tokens used, so the token cap breaks first, at about 1.8 times.
- **Done when:** a test recomputes every factor from its sources.

### T627 · Ways in for hiring managers
- "Try it in 90 seconds": three links per role on the role pages and `recruiters.html`. The data sits in `pages/roles.py` (replacing the `paths` list inside `role.html`), so that T598 can move it.

| Role | First link | Then |
|---|---|---|
| AI engineer | Watch an agent work | Ask a question; connect an AI client |
| ML engineer | Move the threshold | Play today's round; model cards |
| Data scientist | Play today's round | Calibration; "How long until we know?" |
| Software engineer | Try to cheat the record | What breaks first; system status |

- `ask.html#q=…` fills in and asks a question (inserted as text, at most 200 characters; answered in the browser only).
- `api.html`: "Connect your AI client" with the Space's MCP address, shown only when `ARENA_HF_LINKS=1`.
- README: one line with links to the four features.
- **Done when:** every link is covered by the link check and no page exceeds its height budget.

## Phase C · Code quality (pull request 3)

- **T628 · One stylesheet.** Merge `portfolio.css` and `forecast.css` into `style.css`. Remove dead rules: 134 of 598 selectors in `style.css` matched nothing on 43 pages. Check hover, focus and print states by hand first. A test fails if a class in the CSS is used nowhere. **Done when:** screenshots of 10 pages (two widths, light and dark) are identical before and after.
- **T629 · Faster site build.** It went from 7 s on 25 November to 34 s on 20 December. Profile it with the real ledger first. Group forecasts and skips by question once (`ctx.memo`) instead of scanning them per question in `_question_pages` and `api._question`: 0.4 s today, but about 44 s at a year's size. T482 closed this as not worth it, so record the new numbers in `DECISIONS.md`. **Done when:** `golden_hash.py` is unchanged and the profile is recorded.
- **T630 · Strict types everywhere.** 73 strict-mode errors remain outside the strict packages (lab 30, cli 15, site 14). Fix them and make the whole package strict in `pyproject.toml`. **Done when:** mypy passes and every remaining ignore names its error code and reason.
- **T631 · Faster CI.** The `check` job takes 839 s, 608 s of it unit tests. Add `pytest-xdist` (dev only, one line in `DECISIONS.md`) and shrink the slowest tests: `test_tier_d` (102 s), `test_aws_retrain`, `test_weekly`. **Done when:** the job takes at most half the time in two runs, with no test removed and the coverage gate unchanged.
- **T632 · One workflow audit a day.** `workflow-evidence.yml` writes about 34 near-identical files a day: 61 MB of about 80 MB raw ledger data. Only the official-start check reads them, and that date is fixed. Remove the `workflow_run` trigger and run once a day with `--days 2`, so every run is still recorded. Old files stay (I2). **Done when:** two days later each day has its audit and `arena ledger verify` passes.
- **T633 · Explainer and report.** `docs/explainers/NN-live-use.md` (next free number): how each feature works, what was rejected (browser storage, live AI calls, a bundler, new pages) and ten interview questions with honest answers. Session report in `PROGRESS.md`.

## Owner items

1. **H104, ready now:** read the draft Hugging Face text in `src/arena/site/templates/privacy.html`, name Hugging Face, Inc. in your own notice too (`site_content/privacy.md`; it is not there yet), then set the repository variable `ARENA_HF_LINKS` to `1`. The tech stack, data and privacy pages then link to the live Space.
2. **H100, most important for hiring:** fill `site_content/recruiter_facts.json`. It accepts these names: `locations`, `notice_period`, `work_authorisation`, `linkedin`, `cv_url`, `target_role` (without it the page says "ML / AI engineer"), `city`, `availability`. Every value is text; the two links must start with `https://`. No feature replaces these.
3. **H102:** GitHub "About" text, topics and social preview.
4. **H114 (new), after pull request 2:** try the four features on a phone and read the new texts of T617, T626 and T627, because they appear beside the owner's name. Tell the agent what is unclear.

## How this fits other work

- **T545a** (first read-out, possible from 2026-12-24) belongs to the session that runs the daily check. Do not start it.
- **The agent-memory plan** (T609–T614) may run at the same time. Expect merge conflicts only in the project documents.
- **T598** (one front door) will change the navigation, the home page's first screen and the recruiter pages. This plan leaves those alone, apart from the small chart in the home card (T623) and the link lists (T627).
- **T604** replaces `audit.html` and `value.html`. Do not polish them.
- **T607** adds outside timestamps. T624 links to them once they exist.
- **T601** publishes the read-out. Nothing here may show it earlier.

## Not in this plan

Browser storage, visitor accounts or rankings, analytics, live or paid model calls, new forecasters or experiments, and splitting the Hugging Face Space app (it works, and its GPU part cannot be tested in CI).

## Verification

1. **Per task:** its tests, `make check` and `make a11y`; after a change in `site_ts/`, also `make site-ts` with no difference left in the committed scripts.
2. **Nothing changed by accident:** same chat evaluation (T621), same screenshots (T628), same `golden_hash.py` (T629, T630).
3. **After each deploy:** `python scripts/smoke_site.py https://jashd12.github.io/forecast-arena/`.
4. **As a visitor,** at 1366 px and 390 px, light and dark, with and without JavaScript:
   - open the home page between 21:00 and 24:00 UTC: probabilities are visible;
   - ask "What is the official status?": the answer names 2026-11-23;
   - open a Wikipedia question with `&` in its title from the sitemap;
   - play today's round, open the personal link in a private window, and open it again after the answers;
   - change one digit in the sealed day and watch the check fail;
   - step through an agent run, move an electricity threshold, set the load to 100 times.
5. **Before and after:** measure layout shift, page weight, build time and CI time again, and put them in `PROGRESS.md` beside the numbers in this file.
