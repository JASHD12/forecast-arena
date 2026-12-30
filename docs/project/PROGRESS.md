# docs/project/PROGRESS.md - state between sessions

The agent keeps this file current. Newest information first. Keep it under 120 lines;
move older "Done log" lines to `docs/progress-archive.md`.

## Now

**Part 19, website second round (2026-12-30, branch `claude/intelligent-einstein-ovn04i`).** The owner approved `docs/project/handoff/website-round-two.md` and asked this session to build it. The live site changes only after the owner merges. Done so far:

- T651: Broken sentences, touching chart labels and cut numbers fixed, with checks that catch them
- T652: Row of section pages under the header, one breadcrumb style, previous and next, phone tables, contents list marks the section
- T653: every experiment page opens with its verdict and a chart, uses plain names, and keeps detail in one closed part
- T659: the home page has four blocks instead of nine, the section row shows the main pages and More, and the leaderboard has five columns and one Details part
- T654: simple evidence pages: findings, lab, evals, retraining, backtests, calibration, audit
- T655: topics and forecasters as short rows; forecaster pages lead with score against the base rate
<!-- part19 -->

**Part 18, website evolved (2026-12-29, branch `claude/intelligent-einstein-ovn04i`).** The owner approved `docs/project/handoff/website-evolve.md` and asked this session to build it. The live site changes only after the owner merges.
- T641: One-row header, grouped footer, size and corner tokens, open sections
- T643: Round axis values, threshold label clear of the line, readable chart dates, dots with intervals
- T644: Home shows the published verdict, three actions, a fact strip and probability strips
- T642: Readable dates and names, topic icons, one colour per forecaster, verdict chip
- T645: Leaderboard is one answer, one chart and one table with four folds; forecaster and calibration pages shortened
- T646: Question pages have at most four folds; the archive on a phone is under half its old height (7,907 of 16,714 px)
- T647: Lab filter by verdict; value tool with loading state and legend; play and ask pages start with the task
- T648: Contents list beside long pages, run result first on Status, unique fold names, lines of at most 75 characters
- T649: Recruiter page: one button, role cards with their links, timeline, verdict; 2,709 px
- T650: New social card and README screenshot, changelog, decisions with page heights

Session summary: all of Part 18 is done on the branch; no pull request is open. `make lint`, `make e2e` and `make a11y` pass. One unit test fails in this container only: `test_cli_tree.py` compares help texts, and Python 3.13 strips their indentation (equal after ignoring white space; the same failure on the code before this work). After the owner merges and the site deploys: `make smoke-site`.


**Part 17, retirement after the live test (2026-12-28, branch `claude/amazing-franklin-l0ddou`).** The owner approved six forecasters to retire (H112): `llm_local_ft`, `agent_skills`, `agent_committee`, `agent_hybrid`, `agent_graph_skills`, `agent_hybrid_skills`. Each first finishes its 30 own official days; the rules were pushed before any score (`4cd1358`, DECISIONS 2026-12-28). Day counts: `python scripts/live_agents.py LEDGER_DIR`. Expected last days: 2026-12-31 (`agent_skills`), 2027-01-01 (hybrid and graph variants), 2027-01-05 (`agent_committee`, because `skeptic-r4` restarted its window). T545a is published: `agent` against `ml` +0.0063 [-0.0079, +0.0208] on 420 questions, no difference shown. The session of Part 14 is paused by the owner; its daily check also names T545a and T596, so read this section first. T601 (read-out page) is still open.

**Part 16, AI provider outage (2026-12-27, branch `claude/amazing-franklin-l0ddou`).** The prepaid Anthropic credit ran out in the morning run of 2026-12-24: 70 AI forecasts failed that day and 92 on each of 25, 26 and 27 December, while every health check passed. The owner added credit on 2026-12-27; `llm-smoke` worked at 23:00 UTC (run 52184803485). T634: health check `llm_available`. T635: the site names the recorded cause. Both go live when the owner merges; the forecasts come back without the merge. The first read-out is not affected (its 30 days end with 2026-12-23 and all its common questions are answered); the second is (DECISIONS 2026-12-27). Confirmed on 2026-12-28: the batch sealed at 03:32 UTC has 15 forecasts each from `llm_context`, `agent` and `ensemble` and no credit error. Open: H115 (auto-reload).

**Part 15, Live use (2026-12-21, branch `claude/sweet-bohr-rwx8aq`).** The owner approved `docs/project/handoff/live-use.md` and asked this session to build it: phase A (T615 to T620), then B, then C, one pull request each. The daily Part 14 check (T545a from 2026-12-24) keeps running in the same session. T609 to T614 and H113 belong to the agent-memory plan of another agent.

**Session report (2026-12-22, Part 15 phase C, T628 to T633).** Code quality only; no page changes its content apart from the counts and one sentence on types.

| What | Before | After |
|---|---|---|
| Site build, real ledger of 2026-12-21 (1,585 questions) | 24.1 and 25.4 s | 14.1 and 15.2 s, same bytes |
| CI job `check` | 839 s when planned, 622 s on pull request 140 | 533 s on pull request 141, 332 s on pull request 142 (first run) |
| Strict mypy | 8 core packages, 73 errors elsewhere | whole package, 0 errors; 27 ignores, each with its reason |
| Stylesheets | 3 files, 87 KB | 1 file, 79 KB, same rules and screenshots |
| Workflow audit files | about 34 a day | 2 a day |

T632 waits for two days after the merge (`WAIT(until=2026-12-25)`): then check that each day has its audit and that `arena ledger verify` passes. Running costs: none.

**Session report (2026-12-22, Part 15 phase B, T621 to T627).** Four features on existing pages, US$0, nothing stored or sent:

- **Fair game** (`play.html`): five fixed questions per day, data before the guess, a personal link after `#`. The page went from 648 KB to about 263 KB, files, fonts and data included.
- **Try to cheat the record** (`guide.html#cheat`): forge a copy of a sealed day. For 11 forgeries in the tests, the browser and `arena ledger verify` give the same verdict.
- **Watch an agent work** (`llm-engineering.html#l-run` and question pages): 2,314 of 2,357 recorded runs with a counter add up exactly; the other 43 broke off, and their pages show both counts.
- **What-if tools**: a threshold slider on electricity questions, and "What breaks first" on the case study. The token cap breaks first (1.5 times the load of 2026-12-21), then the 90-minute limit of the morning job (2.4 times), not the 09:30 lock as `docs/DESIGN.md` said.

Question pages open with the four headline forecasters; every forecast and skip is still on the page. Two-line charts now name their lines. Known limits: with DejaVu Sans as the only font, some pages still shift by more than 0.1 while loading (up to 0.17); three to six of them did so before this phase. The commits of T621 and T626 alone fail the line-length lint; the next commit fixes it. Running costs: none. Phase A went live on 2026-12-22 at 00:21 UTC: layout shift on the live home, game and archive pages is 0.012 or less at both widths, and the sampled sitemap addresses answer 200. The smoke test has one problem left, the old game page above 600 KB, which this phase replaces. Open owner items: H21 (merge), H114 (try the features and read the texts), H100, H102, H104, H108, H109, H110, H112.

**Session report (2026-12-21, Part 15 phase A, T615 to T620).** Live: unchanged until the owner merges the pull request and Pages deploys. Before and after, measured on a build from the real ledger:

| What | Before | After |
|---|---|---|
| Ask: 30 questions a hiring manager would type (`ask-visitor-v1`) | 5 right | 30 right |
| Ask: 30 other wordings, not used while building | 2 right | 17 right at once, 27 within one click |
| Ask: old golden set `chat-v1` | method 91.7%, lookup 88.8% | both 100%, no category worse, 0 invented numbers |
| Question pages with a broken address in the sitemap | 137 | 0 |
| Layout shift, archive on a phone (limit 0.1) | 0.187 | 0.000 |
| Layout shift, game | 0.154 | 0.012 or less |
| Archive page before a click | 579 KB | 347 KB |

Also fixed: the site names the official start (2026-11-23) instead of "rehearsal", and the home page shows the newest batch that has forecasts. Known limits: `play.html` is still 578 KB (T623 rebuilds it); the unseen batch was scored once and its misses were not tuned away. Running costs: none. After the deploy: run `python scripts/smoke_site.py https://jashd12.github.io/forecast-arena/`. Open owner items: H21 (merge), H100, H102, H104, H108, H109, H110, H112; H114 after pull request 2.

**T608 release (2026-12-21).** The redesign is in PR #138. After CI and promotion to `stable`, verify the scheduled Pages deployment and publish the Space through `hf-publish.yml`.

**Part 14, Focus (2026-12-17; PRs 132, 134 and 135 merged).** Plan: `docs/project/handoff/focus-2026-12-17.md` (second issue) and `focus-2026-12-17-r4.md` (revision 4): T594 to T605 and T607 (T606 is the README refresh of PR 133). Ledger read 2026-12-17 (ledger commit `9e91372`, 12:24 UTC): r1 `pending`, 23 of 30 official days resolved, so T545a stays `WAIT(until=2026-12-24)`. A daily scheduled check (12:47 UTC) resumes this session to start T545a once the window is complete and every answer in it has arrived. T563 done 2026-12-18: both parity verdicts met, and the Space shows them beside the replay after the redeploy (run 50194953533). T594 done (freeze). Next after T545a: T601, then T607, the table of T595, T603, T604; then T597 (H108), T598, T599; T596 with H112; T600 with H109; T605 after T545b with H110. `src/arena/ops/jobs.py` is not changed before T545b is published, and the forecaster set not before T545a.

**Session report (2026-12-18, Part 14 session, T563 and T594).** Live: unchanged (no deploy yet; the Space still shows "not yet checked" until the redeploy after the merge). Commits: `T563` (the owner's raw file, `finalize` result, lab record `lab-hub-space-r1.json`, card `docs/lab/hf-space-r1.md`, serving row, README and interview numbers regenerated) and `T594` (freeze, three tasks dropped, H112). Checks: `make check` green locally (2,059 passed, 9 skipped; e2e 12 passed); docs lint 0 findings; `status.py` OPEN_AGENT_TASKS=0. Result: adapter met (Brier loss 0.0007, limit 0.005), base met (0.0); warm p50 0.441 s, p95 0.599 s; SQL p50 0.758 s, p95 0.952 s. Surprise, recorded as found: `gpu_calls_before` = 25, so the run was not the first GPU use after the deployment and no cold start was measured (`finalize` now follows the pre-registration's definition; DECISIONS 2026-12-17). 25 is exactly one earlier full run of the check; the owner is asked whether one happened (if so, its file counts). Running costs: none added (the GPU run used the owner's ZeroGPU quota, no money). Open owner items: H21 (merge this PR), H108, H109, H110, H112, H111 (optional), and the earlier H102, H104, H88, H98.

**Session report (2026-12-17, Part 14 session).** Live: site https://jashd12.github.io/forecast-arena/, dataset and Space under `Jash700` on Hugging Face (unchanged by this session). Commits: PR 132 (merged 03:46 UTC: plan, T482 and T485 closed, T602, T563 takeover with the first SQL timing) and this branch (revision 4). Checks: `make check` green locally on PR 132 (2,057 passed, 9 skipped; e2e 12 passed), CI green on PR 132, golden hashes equal before and after. Result files: `evals/results/hf-space-r1.sql.json` (first run, 01:01 UTC). Known limits: the read-out cannot start before its window is complete; `make a11y` not run (no page changed). Running costs: none added (no model call, no paid service). Open owner approvals: H106 (GPU check), H107 (freeze and retirement list), H108 (exercise and three sentences), H109 (private notes repository), H110 (report argument), H111 (optional DOI), and the earlier H102, H104, H88, H98.

**Hugging Face, Part 11 (2026-12-16, branch `claude/gracious-faraday-ldie1o`).** Live: the record dataset, the fine-tuning set and three models on the Hub (keyless publishing from `main`), and the Space on ZeroGPU with five MCP tools and a working GPU replay for signed-in visitors (T562, T567 done). Lesson of the day: a `@spaces.GPU` function must not receive the model as an argument (ZeroGPU pickles arguments into its worker as zero-filled copies); four failures came from that one bug (DECISIONS, T562 addenda 1 to 6). Next: T563 (pre-register `lab/prereg/hf-space-r1.md` first; it must name the one row the owner replayed), T568; T565 and T566 wait on H97; H104 switches on the site links.

## In progress

- Part 15: phase C merged (pull request 141, 2026-12-22 15:45 UTC). Open: T632 (two days after the merge) and a smoke test once phase C is live. T631 is ticked on pull request 142; its second CI run must also stay within 420 s, else untick it. Phase B checked live on 2026-12-22: smoke test clean, all four features work.

## Open risks and surprises

- **2026-11-13 live agent failed on its 3 sampled questions** (HTTP 400: replayed
  thinking blocks "cannot be modified"; the adapter dropped null fields). Fixed with a
  regression test (docs/project/DECISIONS.md); the skips stay recorded. Verify on 2026-11-14. Scheduled
  resolve runs start hours late; a real resolve was dispatched at about 16:40 UTC.
- Shared sandbox IPs are rate-limited: Open-Meteo (daily quota exhausted, hence Bright
  Sky), GDELT (HTTP 429), Wikimedia (429 with short Retry-After). GitHub runners also
  share IPs; the live jobs record failures as skips or tool errors, never guesses.
- SMARD says the licensing of wholesale prices is under review (HEDWIG procedure): re-check
  https://www.smard.de/home/datennutzung monthly.
- Wikimedia pageview licence not verified (docs page is JavaScript-only); the site names
  the source without claiming a licence.
- The batch seal timing excludes a same-day human panel (proposal in docs/project/DECISIONS.md);
  public players now have their own pre-lock file (T161).
- This session's network environment is the personal environment `forecast-arena`
  (created in this session with the data-source hosts); Default was not changed.
- MLflow printed a hint telling the reader to load a bundled "skill"; treated as tool
  output, not acted on (S11).

## Done log

- 2026-12-28 · T638: the registered live comparison as code; day counts only until all eight windows are complete.
- 2026-12-28 · T545a: first read-out published as found (30 days, 420 common questions, ledger `922926df`).
- 2026-12-27 · T635: home, question and Status pages say why a forecaster did not answer, from the recorded detail.
- 2026-12-27 · T634: health check `llm_available`; replayed over 44 batches it fires on 2026-11-13 and 2026-12-24 to 27 only.
- 2026-12-22 · T631: unit tests run on every core, mypy cache kept in CI; the `check` job went from 839 s to 332 s.
- 2026-12-22 · T633: explainer `docs/explainers/29-live-use.md` and the report of phase C.
- 2026-12-22 · T632: the workflow audit runs once a day for two days (waits for its live check).
- 2026-12-22 · T628: one stylesheet; rules for classes nothing writes are gone, and a test keeps it so.
- 2026-12-22 · T630: strict types for the whole package.
- 2026-12-22 · T629: the build groups the record by question once.
- 2026-12-22 · T627: three links to try per role, `ask.html#q=`, MCP address on `api.html` when the Hugging Face links are on, README line.
- 2026-12-22 · T626: threshold slider for electricity questions; the case study computes which limit breaks first.
- 2026-12-22 · T625: recorded agent runs as a timeline, with play, next and reduced motion.
- 2026-12-22 · T624: visitors forge a copy of a sealed day and see which check notices.
- 2026-12-22 · T623: fixed daily rounds with data, personal link, result text; chart on the home card.
- 2026-12-21 · T622: question pages open with four forecasters; the rest folds.
- 2026-12-21 · T621: game and distribution maths in their own scripts; script logic tested in Node.
- 2026-12-21 · T620: archive shows 14 days and links one part per week; search loads its index on first use; page weight checked by `smoke_site.py`; tested with a synthetic year.
- 2026-12-21 · T619: space reserved for scripted controls, layout-shift gate in `budget.js`, theme button removed (the system setting decides).
- 2026-12-21 · T618: page addresses quoted in the sitemap, canonical links and share tags; the link check resolves them.
- 2026-12-21 · T617: one list of short answers (`site/faq.py`) serves Ask and the guide's FAQ; topic, place and day list the published questions; 5 to 30 of 30.
- 2026-12-21 · T616: official record named at every hour; home and Ask use the newest batch that has forecasts.
- 2026-12-21 · T615: Part 15 decisions, plan, SPEC 11 amendment and H114 recorded.
- 2026-12-21 T608 placed interactive forecasts and verification first, and added archive filters, research navigation and a guided Space. Local checks passed with 2,025 unit tests and 12 end-to-end tests. Production-like build passed 1,618 link checks and the question archive stayed within 600 KiB.
- 2026-12-17 · T606 (owner request): README refreshed (new home screenshot, badge colour, diagram and code map, a line on the site, regenerated counts; German README follows).
- 2026-12-17 · T602: `arena hub audit-input` turns the Hub dataset into the forecast-audit tool's input; dataset and Space cards gain the audit command and a citation; tests run adapter and tool together.
- 2026-12-17 · T485 closed (Part 14): HTTP-date Retry-After and optional jitter kept; keep-alive, partial clone, incremental build, hashed assets not built by decision (DECISIONS 2026-12-17).
- 2026-12-17 · T482 closed (Part 14): id index and one-listing verify kept; the rest not built by decision (no measurable share of the job; vectorised scoring is SPEC 10 territory), DECISIONS 2026-12-17.
- 2026-12-16 · T562 (Space live): ZeroGPU Space deployed; the GPU replay works for signed-in visitors after the root cause was found (the model was passed into `@spaces.GPU` calls, which pickle arguments into the worker as zero-filled copies); back on the recorded 4-bit runtime; owner replay: base exact, adapter within 0.0051.
- 2026-12-16 · T567 (Hugging Face on site and README): stack section, PROOFS row, README "try it live" line, links behind `ARENA_HF_LINKS` (H104), draft privacy section, COMPLIANCE row, RUNBOOK section.
- 2026-12-16 · T593 (owner follow-up): no purple anywhere (sky, slate, teal; agent line navy), the student and relocation phrases removed at their sources; `make a11y` green.
- 2026-12-16 · T592 (site look): light blue look after the owner's DataPilot site, Plus Jakarta Sans and DM Sans self-hosted, new mark and og.png; `make a11y` green in both themes.
- 2026-12-16 · T557, T559 (Hugging Face, live): the record, the fine-tuning set and three models published keylessly from `main` (Custom OIDC publisher rows; DECISIONS); T562 waits on a 60-character Space description fix.
