# 29 - Live use: a visitor can play, forge, watch and ask "what if"

Part 15 (T615 to T633, plan `docs/project/handoff/live-use.md`) made the site usable, not only readable: four features on existing pages, no running costs, nothing about the visitor stored or sent. This file says how each works, what was rejected, and which questions to expect. The reasons for single choices are in `docs/project/DECISIONS.md`, 2026-12-21 and 2026-12-22.

## 1. The rules all four features share
- **No tracking.** No cookies, no browser storage, no analytics, no third-party requests (SPEC 11). What a visitor types is kept after `#` in the address, because browsers send a query string to the server but never that part.
- **Works without JavaScript.** The page holds the full text or a worked example; scripts add the interaction. Controls that need a script have their space reserved, so the page does not jump, and are hidden without it.
- **Practice is not the record.** A visitor's numbers are labelled as practice and never reach the ledger (I4).
- **One small script per feature.** TypeScript in `site_ts/` compiles to committed JavaScript, without a bundler. The logic of each script is exported and tested from pytest through Node.

## 2. Fair game (`play.html`, `src/arena/site/rounds.py`, `site_ts/play.ts`)
Each batch day has one fixed round of five questions with a chart: one per topic, then filled up, always the lowest SHA-256 of `play-v1:` plus the question id. The rule never sees a forecast or an answer, and a test changes both and expects the same round. The visitor sees the data as it was known at forecast time and guesses before the forecasters' numbers appear. A personal link carries the five numbers; opened later, it scores the answered questions against the four headline forecasters, on the questions both answered.
What it cannot do: prove when the numbers were typed, or show skill. Five questions prove little, and the page says both.

## 3. Try to cheat the record (`guide.html#cheat`, `src/arena/site/record_check.py`, `site_ts/record.ts`)
On a click the browser loads one sealed day and the next two day seals as exact ledger bytes and recomputes four checks: file hashes, forecast before lock, the day's chain hash, and the link from the next day. The visitor can change a probability or a time, delete or add a forecast, and then re-seal the day and every later one.
A test applies 11 forgeries to a real ledger folder and requires the same verdict from `arena ledger verify`. The honest end: after a full rewrite all checks pass, because a hash chain alone proves order, not authorship. Earlier public copies would show the change; outside timestamps are planned (T607). A time after the lock still fails, however often the day is re-sealed.

## 4. Watch an agent work (`llm-engineering.html#l-run`, question pages, `src/arena/site/agent_run.py`)
Each recorded run becomes a timeline: a model call, the tools it asked for, the next call, with time, tokens and cost from the stored trace. Three limits are shown instead of hidden: tool calls have no time stamp, so the pause is called "between calls"; where the recorded tool calls do not match the ones asked for, their place is not guessed; and the featured run says that it was picked for its many tool calls and how many answers used a tool at all.

## 5. What-if tools (`src/arena/site/what_if.py`, `site_ts/what_if.ts`)
- **Move the threshold** (electricity questions). The ML model publishes a quantile distribution, so the probability at another threshold follows from it. The tool appears only if it gives the published probability at the real threshold within 0.001 and the pre-registered check of such estimates has not failed for the topic. It failed for weather, crypto and exchange rates (`docs/lab/estimates-r1.md`), so those pages say why there is no slider.
- **What breaks first** (`case-study.html`). Current use against each limit, read from the ledger, the workflow files, `config.py` and dated provider limits. The daily token cap breaks first, then the 90-minute limit of the morning job. It assumes growth in a straight line and is not a load test.

## 6. What the visit showed before any feature was built
Using the site as a visitor found more than reading the code did: Ask put the right source first for 5 of 30 typical questions, 137 question pages had a broken address in the sitemap, and pages jumped while loading. Phase A fixed these first (`docs/project/PROGRESS.md` has the table). The question set was committed before the code changed. A second set with other wordings gave the fairer number: 17 of 30 at once and 27 of 30 within one click.

## 7. The clean-up behind it (T628 to T632)
| What | Before | After | How it was shown to be safe |
|---|---|---|---|
| Site build, real ledger of 2026-12-21 | 24 to 25 s | 14 to 15 s | every file identical, byte for byte |
| Strict type checks | 8 core packages | whole package | golden hash of ledger and site identical |
| Stylesheets | 3 files, 87 KB | 1 file, 79 KB | same rules in the same order; same screenshots of 129 pages |
| Unit tests | one process | one process per core | same tests, same coverage |
| Workflow audits | about 34 files a day | 2 files a day | each day is still audited, twice |

## 8. What was rejected
- **Browser storage or accounts** for the visitor's forecasts: a consent question and a privacy page to rewrite, for something a link can do.
- **Live model calls:** cost, abuse, and text leaving the browser. Recorded runs show the same thing and can be checked.
- **A bundler or framework:** a handful of small scripts does not need one.
- **New pages:** the scope freeze (T594) stays, and more pages would hide the ones that matter.
- **A threshold slider for every topic:** the project's own check says those estimates are not good enough.

## Ten questions
1. **Why is the visitor's forecast in the link and not in the browser?** In Germany, storing something on a visitor's device needs consent unless it is strictly necessary (`docs/COMPLIANCE.md`). A link stores nothing, works on another device and can be sent to a colleague. The price: whoever has the link can read the numbers.
2. **How do you know nothing is sent?** A browser test plays a round, records every request and looks for the visitor's numbers. The content security policy allows connections to the site itself only.
3. **Could you have chosen questions the AI is good at?** The rule uses only the question id. Anyone can recompute the hash.
4. **If a full rewrite passes, what is the hash chain worth?** An edit cannot stay quiet: every later day must change too, and every earlier public copy then disagrees. It does not stop an owner who rewrites everything and controls all copies. That needs a timestamp from someone else.
5. **How do you keep the browser check and the Python check the same?** Not by sharing code. A test applies the same forgeries to both and compares the verdicts.
6. **Why never re-serialise a ledger line in the browser?** Python and JavaScript print some numbers differently, so an untouched line would get another hash. The visitor edits text.
7. **Why does the slider exist for electricity only?** A rule written before the result decides it, and the other topics failed. If electricity fails later, the section disappears without a code change. Calibration for electricity estimates is not measured yet, and the page says so.
8. **What does "What breaks first" not tell you?** Anything that does not grow in a straight line, such as retries or rate limits of a data source. Its use is to name the first two limits and their fixes.
9. **How did you make the build faster without a risk?** A profile first. Three places scanned every forecast once per question, so the time grew with the square of the record; grouping once fixed that. The output of the old and the new code was compared byte for byte.
10. **What would you do next?** Watch five people from the target group use the site without help. Every test here was written by the author of the site, which is its largest blind spot.
