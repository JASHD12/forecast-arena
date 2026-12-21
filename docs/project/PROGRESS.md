# docs/project/PROGRESS.md - state between sessions

The agent keeps this file current. Newest information first. Keep it under 120 lines;
move older "Done log" lines to `docs/progress-archive.md`.

## Now

**Part 15, Live use (2026-12-21, branch `claude/sweet-bohr-rwx8aq`).** The owner approved `docs/project/handoff/live-use.md` and asked this session to build it: phase A (T615 to T620), then B, then C, one pull request each. The daily Part 14 check (T545a from 2026-12-24) keeps running in the same session. T609 to T614 and H113 belong to the agent-memory plan of another agent.

**T608 release (2026-12-21).** The redesign is in PR #138. After CI and promotion to `stable`, verify the scheduled Pages deployment and publish the Space through `hf-publish.yml`.

**Part 14, Focus (2026-12-17; PRs 132, 134 and 135 merged).** Plan: `docs/project/handoff/focus-2026-12-17.md` (second issue) and `focus-2026-12-17-r4.md` (revision 4): T594 to T605 and T607 (T606 is the README refresh of PR 133). Ledger read 2026-12-17 (ledger commit `9e91372`, 12:24 UTC): r1 `pending`, 23 of 30 official days resolved, so T545a stays `WAIT(until=2026-12-24)`. A daily scheduled check (12:47 UTC) resumes this session to start T545a once the window is complete and every answer in it has arrived. T563 done 2026-12-18: both parity verdicts met, and the Space shows them beside the replay after the redeploy (run 50194953533). T594 done (freeze). Next after T545a: T601, then T607, the table of T595, T603, T604; then T597 (H108), T598, T599; T596 with H112; T600 with H109; T605 after T545b with H110. `src/arena/ops/jobs.py` is not changed before T545b is published, and the forecaster set not before T545a.

**Session report (2026-12-18, Part 14 session, T563 and T594).** Live: unchanged (no deploy yet; the Space still shows "not yet checked" until the redeploy after the merge). Commits: `T563` (the owner's raw file, `finalize` result, lab record `lab-hub-space-r1.json`, card `docs/lab/hf-space-r1.md`, serving row, README and interview numbers regenerated) and `T594` (freeze, three tasks dropped, H112). Checks: `make check` green locally (2,059 passed, 9 skipped; e2e 12 passed); docs lint 0 findings; `status.py` OPEN_AGENT_TASKS=0. Result: adapter met (Brier loss 0.0007, limit 0.005), base met (0.0); warm p50 0.441 s, p95 0.599 s; SQL p50 0.758 s, p95 0.952 s. Surprise, recorded as found: `gpu_calls_before` = 25, so the run was not the first GPU use after the deployment and no cold start was measured (`finalize` now follows the pre-registration's definition; DECISIONS 2026-12-17). 25 is exactly one earlier full run of the check; the owner is asked whether one happened (if so, its file counts). Running costs: none added (the GPU run used the owner's ZeroGPU quota, no money). Open owner items: H21 (merge this PR), H108, H109, H110, H112, H111 (optional), and the earlier H102, H104, H88, H98.

**Session report (2026-12-17, Part 14 session).** Live: site https://jashd12.github.io/forecast-arena/, dataset and Space under `Jash700` on Hugging Face (unchanged by this session). Commits: PR 132 (merged 03:46 UTC: plan, T482 and T485 closed, T602, T563 takeover with the first SQL timing) and this branch (revision 4). Checks: `make check` green locally on PR 132 (2,057 passed, 9 skipped; e2e 12 passed), CI green on PR 132, golden hashes equal before and after. Result files: `evals/results/hf-space-r1.sql.json` (first run, 01:01 UTC). Known limits: the read-out cannot start before its window is complete; `make a11y` not run (no page changed). Running costs: none added (no model call, no paid service). Open owner approvals: H106 (GPU check), H107 (freeze and retirement list), H108 (exercise and three sentences), H109 (private notes repository), H110 (report argument), H111 (optional DOI), and the earlier H102, H104, H88, H98.

**New site look (2026-12-16, branch `claude/gifted-bardeen-keigoh`).** T592 built from `docs/project/handoff/website-datapilot-look.md`: light blue look after the owner's DataPilot site, two self-hosted fonts, new mark and social card. `make a11y` green. Open: the owner reviews the PR screenshots.

**README, site and code polish (2026-12-16, branch `claude/site-code-polish-1797375970`, PR 115, ready for review).** T569 to T591 built in one PR, one commit per task (commit messages carry the old ids T554 to T576: old + 15; owner items H100 to H103 were H95 to H98); explainer `docs/explainers/28-site-and-code-polish.md`. No change to the live record: the ledger hash from `scripts/golden_hash.py` is the same at the first and last commit. T589 took the plan's fallback (unit tests stay flat). The `morning.yml` dry run from the branch is green (run 49793504753). `main` with the Hugging Face part is merged in: `arena.hub` is in layer 6 and imports the moved modules, its lint findings carry inline `noqa`, its workflows are pinned. Next: the owner merges; then check that `promote` moves `stable` and the next morning run seals before the lock.

**Hugging Face, Part 11 (2026-12-16, branch `claude/gracious-faraday-ldie1o`).** Live: the record dataset, the fine-tuning set and three models on the Hub (keyless publishing from `main`), and the Space on ZeroGPU with five MCP tools and a working GPU replay for signed-in visitors (T562, T567 done). Lesson of the day: a `@spaces.GPU` function must not receive the model as an argument (ZeroGPU pickles arguments into its worker as zero-filled copies); four failures came from that one bug (DECISIONS, T562 addenda 1 to 6). Next: T563 (pre-register `lab/prereg/hf-space-r1.md` first; it must name the one row the owner replayed), T568; T565 and T566 wait on H97; H104 switches on the site links.

**PR 108 CI fix (2026-12-07).** `docker`, `a11y` and `dbt` failed because `export_sqlite` fetched timestamps as Python datetimes and DuckDB then imports `pytz`, which only my local venv had. Timestamps are now cast to text inside DuckDB; a subprocess test with `pytz` blocked fails on the old code. Lesson: run new data paths with a `pytz`-less shim (`PYTHONPATH` dir with a `pytz.py` that raises) before pushing.

**Six left-overs (2026-12-07, branch `claude/six-left-overs-1796710000`).** T524 to T528 and T518 built: model-health panel, industry-mirror table, what-if sliders, tiny forecasting GPT (worse than the base rate), residual transformer (no gain over LightGBM), SQL explorer (sql.js, in the browser). Explainer 27. Lesson: the `lab residual-tx` and `lab nanoforecaster` real runs each take about 5 to 15 minutes on 4 CPUs; run them one at a time.

**T093 (2026-12-07).** The ensemble registered in the 2026-12-07 batch (47 forecasts); its leaderboard row appears after the first answers on 2026-12-08.
**Committee skeptic cap (2026-12-07, branch `claude/committee-skeptic-cap-1796720000`).** T529: the T429 skeptic limit of 2,048 tokens was clamped to 1,024 by the guard; fixed with `Caps.output_ceiling`. Read the next real morning run: `agent_committee` errors (was 7 of 15) and the skeptic `stop_reason`. The home spotlight card now says why a forecaster has no bar.

**GitHub profile (2026-12-07, branch `claude/profile-1796680000`).** T523: generated banner and project cards (light and dark SVG), profile README rebuilt, site build serves `/profile/*.svg`, owner steps in `docs/profile/OWNER_STEPS.md`. Paste only after the site is rebuilt.

**Karpathy and left-overs PR (2026-12-06, branch `claude/karpathy-and-left-overs-1796595875`, PR 107).** T513 to T517, T519 to T522 built: sanitiser, own transformer (pinball 7.262 against 8.299 for LightGBM, a tie in euros, worse coverage), capped search (validation gain, no test gain), browser forward pass, tokenizer study, learning path, Lab "Start here", off-policy evaluation (all three hypotheses met). T518 (tiny GPT) and the other left-overs are not built; reasons in DECISIONS 2026-12-06. Lesson: run `scripts/readme_sections.py --check` and `make a11y` after adding a page script; the layout check cannot fetch data files from `file://`.

**Hiring-impact PR (2026-12-06, branch `claude/hiring-impact-1796600500`).** T506 to T510 and T512 built: the euro value of the hourly day-ahead forecast (pre-registered, backtest on 348 test days; battery 481 EUR a year [444.3, 514.8], EV 60 EUR; H-DV1 met for EV and battery), page `value.html`, recruiter cards with measured numbers, README and hero lead with the euro result, owner pack `docs/owner/`, docs lint. T511 (daily shadow plan) not built, waits for H85. Handover Parts A to E unchanged, in `docs/project/handoff/industry-ml-patterns.md`.

**Cookbook items (2026-12-05, same branch).** T499 to T505 built offline: Pareto frontier, behaviour clusters, tool audit, claim checks (first live run: `agent` 31 supported, 3 contradicted, 2 unverifiable), read-only SQL analyst (harness 40/40, no model arm), USD spend controller wired into eval runs and the improvement loop, role card, stack rows, README bullet, explainer 22. Waiting on the owner: H82 (paid improvement round), H83 (30 claim labels), H84 (SQL model arm). T482 profile and fix (verify 2.13 s to 0.84 s, site output byte-identical), Pareto charts on the Lab page. Remaining code items (T481, T483, T484, T485, T281b/c) were measured or reasoned not worth building now: see DECISIONS 2026-12-05 "Profile first". PR opened from this branch.

**Agent improvement loop (2026-12-05, branch `claude/agent-improve-loop-1796600000`).** T497 built offline: pre-registration `lab/prereg/agent-improve-r1.md`, `arena.lab.improve_loop`, `arena lab improve-loop` (dry run verified: no network, nothing kept), `--agent-prompt` and `agent_prompts`/`trace_sink` in the eval harness, workflow `agent-improve.yml` (dry run by default), explainer 21. No model call has been made. T498 (the paid round, about US$0.76 worst case of about US$1.07 left) waits for the owner's OK (H82). Handover for other agents: `docs/project/handoff/agent-improvement-loop.md` (now implemented; only the paid round and the free arm B are open).

**Handover (2026-12-04).** Start with `docs/project/handoff/HANDOVER-2026-12-04.md`: state, the approved but unbuilt T092, T435 and T470, the paid Ergo run order, the review backlog T480-T486 and the inference-engine brief T477-T479b.
**LiteRT-LM hand-off (2026-12-04).** Qwen4-35B-A3B on LiteRT-LM as a lab arm on Google Colab: brief `docs/project/handoff/litertlm-qwen4.md`, T487 (after T478, T479), owner item H75. Not built. First do T488: `aws-plan.yml` is invalid (bare `env:`) and fails on every push (section 7 of that brief).

**LangSmith export (2026-12-04, branch `claude/langsmith-export`).** T476 built offline: `arena.llm.langsmith_export` (hand-written OTLP protobuf, metadata whitelist, EU API URL, https only), `arena lab langsmith-export`, `langsmith-export.yml` (manual, dry run by default). Blocked by H72 (the owner's LangSmith account, secret and approval); not run. LangGraph surfaced in the recruiter rows, README and explainer 05; no LangChain chains added (DECISIONS).

**Remaining AWS work (2026-12-04, branch `claude/aws-remaining-2`).** T466b built offline (`bedrock_batch_run`, `arena lab ergo-batch`, `batch_smoke` in `ergo-eval.yml`); run it after the apply. T470, T444c, T435 are written up as proposals in DECISIONS (need design or owner decisions). Third `aws-apply` (run 47351226631) waits for the owner's approval of the `aws` environment.
**AWS apply done (2026-12-04, run 47351226631, third attempt):** `site_bucket` forecast-arena-site-555241810988, `distribution_id` E2F96Z8DTQHAYW, `site_url` https://d1xb7bh7baj78z.cloudfront.net, ECR `forecast-arena-api` and `forecast-arena-shadow`. T462 done. Owner: H70 (set `AWS_SITE_BUCKET` and `AWS_CLOUDFRONT_ID`). Next: the `batch_smoke` and 3-question Ergo smoke (T465).


**Remaining AWS code (2026-12-04, branch `claude/aws-remaining`, on top of PR #90).** T472 (`aws-mirror.yml`), T469 (opt-in cloud box, hidden until `ARENA_ASK_API_URL` is set), T466a (Bedrock batch input/output) and the page and README updates done; T475 cost and compliance notes are in PR #90. Still open: T470, T466b, T435, T444c, T462 and T465 (wait for the #90 merge and the apply), and the owner items. Merge #90 first.

**AWS plan, PR 1 (2026-12-03, branch `claude/aws-bedrock`, offline, branched from `main`).** T460, T461, T463, T464, T467, T468, T471, T473, T474 done: Bedrock Converse adapter and provider, keyless OIDC Terraform with a deny-all budget action, manual workflows, the opt-in Ask API Lambda with its meter, shadow-parity comparison, pre-registration `ergo-r1`, docs. Not built: T466 (Bedrock batch), T470 (shadow runner), T469 and T472. Waiting on the owner: H65 to H68. Terraform was not run locally (a downloaded binary was blocked); CI validates it.

**Ask any question, Part A (2026-12-03, branch `claude/ask-any-question`, one PR, never merged).** T430 to T434 and T455 to T459 done: `meta["dist"]` on `ml` forecasts, browser estimates for typed next-day thresholds, a trained selector and a router with a route trace, all free and pre-registered. Results (negative or null, published): selector H-SEL1 not met (-0.0094 [-0.0192, +0.0018]), H-SEL2 to H-SEL4 met; estimates H-EST1 not met for crypto, currencies and weather, power not yet measured (its forecasts carry `dist` from the 2026-12-04 morning run); router H-RT1 not met, so the page routes with rules. Consequence: the estimate feature is effectively open only for power. Owner may override the gate with a recorded decision. Open: 7-day horizon (T435, not started). Docs: SPEC 17.x, DECISIONS 2026-12-03, explainer 16.

**Remaining tasks (2026-12-03, one PR).** T429 fixed (`skeptic-r4`, 2,048 tokens; check the 4 Dec ledger for committee `error` skips); T222b closed (SMARD D+1 forecasts appear at about 17:06 UTC, after the lock every day); T301b done (stacking card); T093 waits for the batch of Monday 2026-12-07 (the ensemble registers itself); T279 and T398 ticked. Open items that need the owner: H06, H15, H11, H27/H29, H33, H45, H46; T327 waits until 2026-12-24.

**Status (2026-12-03).** Health check: `main` 673b69d, CI green, every morning, evening, resolve and players run since 1 Dec succeeded, no open incidents, deployed site (built 12:22 UTC) shows the memory result and vLLM, a crawl of 90 pages found no broken link; the ledger batches of 1 to 3 Dec are sealed with 15 forecasters each (none of the four retired ones, not `agent_memory`). Snapshots refreshed from the ledger on 3 Dec: README first screen and standings (114 official questions over 9 days), interview numbers, model cards, `docs/case-study.pdf` (one page). Watch item: `agent_committee` records 2 to 8 `error` skips a day (its skeptic returns unparseable JSON; recorded, not guessed): T429.

**Session summary (2026-11-30).**
- **First full live morning read (T418, batch 2026-11-30, from the ledger):** every experimental forecaster published (15 each; `agent_committee` 11 with 4 `error` skips: "skeptic failed: no JSON object in the reply", recorded, not a guess; `agent_graph` and `agent_graph_skills` 5; `llm_local` 14 with 1 `parse_failure`); no `budget_exhausted` on any core forecaster and no `run_time_budget` skips; the morning health checks were green. Seven forecasters were not retired by this read: the owner retired four on 2026-11-30 for cost (`agent_quant`, `llm_vision`, `agent_vision`, `llm_context_cal`; PR #78) and kept the three untested ones for the live comparison.
- **CI:** PR #78's `check` job was cancelled at the 25-minute limit by an endless loop in the docs chunker (`chunk_markdown`), exposed by a long docs line; fixed (a window that starts with a line break), limit raised to 40 minutes, `--durations=15` added.
- **Agent memory (T419-T423, branch `claude/agent-memory`):** `agent_memory` = `agent_skills` plus `recall_memory` (calibration card and closest earlier cases, built by code, as-of filter); flag off; pre-registration `lab/prereg/agent-memory-r1.md` written before any call; harness, `arena lab memory-eval`, lab limit US$6.50. **Waiting on the owner:** merge the pull request, then H57 ("go") for the paid replay (about US$1.1).

**Session summary (2026-11-28, evening).**
- **Merged:** PR #68 (Tier D set-up). **Open:** PR #69 (multimodal chart forecasters T409-T416, Tier D result T408, status labels T407, vision result builder, every wired experimental forecaster live by default T417, time guard before the lock) and one PR for the remaining pages (T407b, T394: stories, case study PDF, README text).
- **Waiting on the owner:** merge #69, then the agent dispatches the three vision runs from `main` (lab limit US$5.00, US$3.19 spent; H53 answered); the next morning's ledger is read for coverage, skips and `budget_exhausted` on any core forecaster (T418); H48, H50, H52, H54.
- **Not live:** `llm_vision_only` (eval arm), `sentiment`, `human_panel`, `llm_router`, `llm_plain`.
- **Risk:** every experimental forecaster now runs in the morning job; the guard records `run_time_budget` skips 15 minutes before the lock, and the caps are 1.5M tokens and 600 requests (measured need about 1.2M and 360).

## Session summary (2026-11-26)

- **State:** nothing the agent can do is waiting except dated checks. `status.py`: OPEN_AGENT_TASKS=4 (T279 launch check, T222b, T093, T301b are time-gated, T327 waits to 2026-12-24).
- **Pipelines (checked on the ledger and in Actions, 2026-11-26 12:00 UTC):** morning batches of 25 and 26 Nov sealed at 03:25 and 02:32 UTC (44 and 47 questions, all nine forecasters), evening of 25 Nov published the 26 Nov batch at 20:02 UTC (cron-job.org dispatch), resolve runs every 3 hours; every health check passes. The 2026-11-24 batch was lost (no evening run on 23 Nov, no morning run before the lock): incident #42, closed 2026-11-25 00:21 UTC; that day stays unclean and shows as missed on Status.
- **Official record:** started 2026-11-23; two official days so far (15 questions scored). Electricity questions of 23 Nov were voided (SMARD did not publish).
- **Merged since 23 Nov:** judge and second-judge results, race chart colours and extra schedule slots, LLM engineering page (T325), health-check fixes, stale-text sweep, recruiter copy (owner's Codex change). T255b dropped; T084b needs your CLAUDE.md line (H11).
- **Lab budget:** US$1.09 of 2.00 (`docs/project/LAB_BUDGET.md`).
- **Waiting on you:** H20 tick after about 2026-12-01, H29 (30 judge labels), H33 (Mac smoke), H11, H40/H42 (paste the profile README), H41, H06/H15, H14.
- **Next agent steps:** `agent_hybrid` dry run in an unsealed window (00:10 UTC, 27 Nov) and, if clean, one line to switch `ARENA_AGENT_HYBRID` on; T222b (27 Nov); T093 and T301b (30 Nov).
- **Open risks:** GitHub's evening slots did not fire on 25 Nov, so the evening job depends on cron-job.org; tier 2 of the chat was tested only with a fake engine.

## In progress

- **Part 3, hiring impact (Phase 25, prepared on a local branch while the Part 2 PR is open).** T390 to T393 and T395 done (README first screen with a generated chart and bullets, site first screens, case-study PDF, EU AI Act note, model cards, stories, questions); T394 waits for the paid evaluation (H46). Branch from `main` after Part 2 is merged, then open the one Part 3 PR.

- **Part 2, forecaster improvements (Phase 24, branch `claude/elegant-noether-e5b2qq`, no PR yet).** T380 to T383 done (evaluation infrastructure, pre-registration, `llm_context_cal`, per-topic reporting, catalog refactor); T384 waits for H45, T385 is data-gated. Part 2 is ready for its pull request. The paid evaluation runs only after the Part 2 PR is merged and needs the owner's budget tier (H46).

- **Part 1, crypto sentiment forecaster (Phase 23, branch `claude/elegant-noether-e5b2qq`, no PR yet): built and evaluated.** Owner decisions 2026-11-27: GDELT only, no Reddit (H44 closed), no X.
  - Result: H-SE1 not met (news tone does not beat `ml` on big moves: +0.0035 [-0.0005, +0.0077] over 1,000 questions); direction inconclusive (305 questions). `sentiment` stays off. See DECISIONS 2026-11-27 and `docs/lab/sentiment.md`.
  - T370-T374 and T376 done; T375 prepared, not run (code, pre-registration, manual workflow; needs H45). The `ARENA_SENTIMENT` archive of GDELT aggregates is off.
  - Open the single Part 1 PR only when the owner asks; the owner merges it before Part 2.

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
- 2026-12-16 · T569 to T591 (README, site and code polish, one PR): golden hashes, race chart on the headline group, front files and 12 ADRs, README in the open, layer rule, `build_site` split, five-item menu and SEO basics, six notes, About and four role pages, lab index, page budgets in `make a11y`, chart style and colour-vision check, CLI split, size limits, strict core types, quality report, wider lint, invariant properties, test map, shared setup action and SHA pins.
- 2026-12-16 · T554 to T556, T558, T560, T561, T564 (Hugging Face, offline): status ids, ground rules, dataset builder, model folders and cards, Space core and app with MCP, open-weights prereg and dry run; workflows for T557, T559, T562, T565 committed, blocked on H96 and H97.
- 2026-12-15 · T540 to T553 (big-tech plan, one PR): experienced-hire recruiter page, one-screen README, authorship page, CV drafts, grouped lab, read-out pre-registered with Holm (T545 waits for 30 official days), technical report, batch endpoint and load test (H-S2 not met), DESIGN.md, owner exercises and application kit; owner items H90 to H94.

- 2026-12-05 · T480 closed from real morning runs on merged main (batch sealed 02:26 UTC before the 09:30 lock; no cancelled run). T482 and T485 remainders re-measured on a real run: ledger and site work is about 2 percent of a 2208 s job, so nothing built; the 221 s local-runtime install is proposed in DECISIONS.

- 2026-12-05 · Left-over tasks: T481 sysmon coverage core on in CI (72 s to 29 s on a subset, same totals), T483 decision (scoped CloudFront/Guardrail rights not safe to build blind), T483b bootstrap variable for the Lambda roles (owner applies, H74), T484 opt-in `RetryOnceLLM` (not wired live), T485 re-checked and left as proposals with reasons.

- 2026-12-05 · T498 + H84 paid runs: improvement round r1 (run 47560009320, US$0.1767) found no candidate that passed the validation gate, test set unused, nothing merged; SQL analyst api arm (run 47561653664, US$0.0079) 34 of 40 correct (85.0%), 3 guard rejections. Card generator fixed for gate rows without an interval. Lab budget now US$5.62 of 6.50.

- 2026-12-04: owner chose Claude Haiku 5.5 on Bedrock (`eu.anthropic.claude-haiku-5-5`) after the Ergo refusal; pre-registration `haiku-bedrock-r1`, role policy and price row written; waiting for H77 (owner applies the bootstrap), then the smoke run.

- 2026-12-04: approved Ergo smoke (`ergo-eval.yml`, run 47415967426, 3 questions) ran end to end through OIDC; Bedrock refused the model for this account (H76). US$0 spent; T465 and T466b blocked on H76.

- README and site refresh (handoff readme-site-refresh, PR #99): lab table no longer links to None, cloud and inference in "What I built", generated at-a-glance row, engine-sim and horizon highlights, two new role cards, stack inference section, LLM page inference section, methods beyond-tomorrow rule, code tour, screenshot of 2026-12-04. Left open: the case-study PDF (needs a layout decision for a one-pager; run `scripts/case_study_pdf.py` after adding a paragraph) and the optional home "Built with" chip row.

- 2026-12-04: T444c threshold augmentation built (off by default); inference-engine brief for the next agent (`docs/project/handoff/inference-engines.md`, T477-T479b) and a ranked project review (`docs/project/REVIEW-2026-12-04.md`, T480-T486); H73, H74 added. T092, T435, T470 next on the same branch.

- 2026-12-04: T092a (human panel behind `ARENA_PANEL`, off), T435 (estimates 2 to 7 steps ahead for crypto and currencies; backtest met, site gate closed while the live next-day check is `not met`), T470 (shadow runner and image workflow, `ml` only) built on PR #97. Paid Ergo runs not started.

- 2026-12-04: second `aws-apply` (run 47312313477) created the bucket, ECR and OAC, then failed on `budgets:ModifyBudget`; the deploy role gets that right on `forecast-arena-monthly` only (branch `claude/aws-budget-perm`); needs H71 (bootstrap re-apply by the owner), then a third apply. Scheduled committee check: skeptic-r4 live but `out-1024`, 4 skeptic skips (DECISIONS).

- 2026-12-04: owner chose to skip H71: the duplicate 80 percent budget is removed from the main stack (branch `claude/aws-no-dup-budget`); the bootstrap hard-cap budget (50/80/100 percent mail and deny-all) is the cost cap. Next: merge, third `aws-apply`.

- 2026-12-04: first `aws-apply` (run 47253261361) planned 12 resources, then failed on `ec2:DescribeVpcs`; the default VPC is now read only when `enable_container_api` is on (branch `claude/aws-apply-vpc-fix`, PR open); re-run `aws-apply` after the merge.

- 2026-11-28: T279 dry run (run 46087721346) clean but could not measure tokens (dry runs make no Claude calls); `agent_skills` goes live as an experiment by owner decision with a 500,000-token daily cap (one PR); check its first live morning run the next day.

- 2026-11-24: the morning batch was missed (GitHub started the first scheduled run at 09:52 UTC, after the lock); nothing written late. agent_hybrid dry run could not measure (past the lock), flag stays off. Home and leaderboard now show rehearsal standings with a note until the first official questions resolve.

- T328 second judge (Sonnet, US$0.134): kappa 0.75-0.80 with the first judge; stale README/site text refreshed (official record started 2026-11-23); branch `claude/judge-second` waits for the agent_hybrid dry run (2026-11-24 00:05 UTC) before the single PR is opened.

- T279 first live measurement (2026-11-23 morning run): sealed 08:02 UTC, 21 min run, llm_local_ft 15 forecasts, 199,608 of 300,000 tokens, health all pass, official start 2026-11-23; agent_hybrid still off.

- T316: Ask the Arena tier 2 (opt-in in-browser model, rewords facts only, grounded check, pinned library hash); untested on a real WebGPU browser, owner check in H41.

- T326: GitHub profile README draft generated (`docs/profile/PROFILE_README.md`), owner steps in H42.

- T247 (distillation) evaluated from release `lab-distill-r1`: student Brier 0.2365 vs teacher 0.1802, QLoRA 0.2378, base rate 0.2182; not live.

- T310-T315 (Ask the Arena): knowledge pack, TypeScript orchestrator, `ask.html`, golden evaluation (refusals 100%, no invented numbers 100%), explainer 10; T252b judge result (US$0.04); T247 labels complete (1,198 of 1,200, US$0.64 total); lab budget US$0.96 of 2.00.

- T322, T323, T324 (forecast-audit): case page `audit.html`, `recruiters-ml.html`, German proof line, README block, CONTRIBUTING, issue form, release note, archive test, explainer 09, pilot/upstream notes, H40. T325 deferred.

- 2026-11-22 T320-T321 (forecast-audit, owner brief): standard-library audit engine with contract, golden four-case fixture and error matrix; German electricity case reproduces the planning table exactly (46 cases, 29 YES; base rate 0.2337, GGUF 0.2499, same 46 decisions, loss 17); DuckDB agrees; CI job on a bare Python 3.12.

- 2026-11-22 T297 done: prompt optimisation search and final phase (free CPU); winner beats the live prompt by -0.0076 [-0.0135, -0.0017] on 276 test questions, still worse than the base rate; card and README row added.






