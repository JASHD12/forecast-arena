# docs/project/HUMAN_TODO.md - things only you can do

Tick an item (`[x]`) when it is done. The agent reads this file at the start of every
session and unblocks the tasks that were waiting. The agent may add items at the bottom.
Keep the first line of each item in exactly this shape; the status script parses it.

## Before the agent starts

- [ ] H01 · Create the repository and add this kit
  - Create a **public** GitHub repository named `forecast-arena` (public keeps the record
    checkable by anyone and suits free automation minutes; confirm current GitHub terms).
  - Clone it, copy every file of this kit into it (including the hidden `.claude` folder
    and `.gitignore`), commit, and push to `main`.
- [ ] H02 · Install and sign in to the tools
  - `git`, Python 3.12 or newer, the GitHub CLI (`gh auth login`), and your coding agent.
  - Optional: `uv` for faster Python installs. The agent falls back to `pip` without it.
  - Check: `gh repo view` works inside the repository folder.
- [x] H03 · Turn on GitHub Pages
  - Repository settings, Pages section: set the source to **GitHub Actions**.
  - Needed before the first live run (task T030).

## Needed later (the agent keeps working on other tasks meanwhile)

- [x] H04 · Choose an LLM provider and add the key
  - Pick a provider and an inexpensive model. **Set a monthly spending limit in the
    provider's console first.** The project's own caps (SPEC 9.4) are a second safety net.
  - In the repository's Actions secrets, add `ARENA_LLM_API_KEY`.
  - In the repository's Actions variables, add `ARENA_LLM_PROVIDER` (`anthropic` or
    `openai_compatible`), `ARENA_LLM_MODEL` (the exact model id), and, only for
    `openai_compatible`, `ARENA_LLM_BASE_URL`.
  - Never paste the key into a chat, a file, or a commit.
  - Needed for tasks T064, T065, T068.
- [x] H05 · Finish the Imprint and Privacy text (drafts are ready)
  - The agent drafted both at your request: `docs/legal/imprint.md` and
    `docs/legal/privacy.md`. Replace every `[FILL IN: ...]` (your name, postal address,
    e-mail, your state's data protection authority, the date).
  - Then copy them to `site_content/imprint.md` and `site_content/privacy.md` and push
    (or tell the agent the details and it does this). A file that still contains
    `[FILL IN` is never published; the page keeps saying "Pending".
  - Optional: `site_content/about.md` (who you are, a link to your profile).
  - Not legal advice: check the result, e.g. with a generator from a German data
    protection authority or a lawyer. Your address will be public on the site.
  - Done 2026-11-12: published from the details the owner gave (name, 35390 Gießen,
    e-mail, Hesse). Street and house number are still missing: see H14.
- [ ] H06 · Recruit the human panel
  - Ask 10 to 15 classmates to forecast once a week. Follow `docs/PANEL_SETUP.md` (the
    agent writes it in task T091): create the form, hand out tokens, publish the sheet as
    CSV, and add the link as the Actions variable `ARENA_PANEL_CSV_URL`.
  - Tell the panel what is stored (a pseudonym and their probabilities) and get their
    agreement. No names or emails go into the repository.
  - Needed for task T092.
- [ ] H07 · Write your interpretation of the findings
  - After at least 30 official days: `site_content/findings.md`, in your own words. What
    surprised you, what you would change, what the results do not show.
- [ ] H08 · Optional decisions (default is no)
  - A second market domain with an equity index, only if you find a data source whose
    terms clearly allow it.
  - A remote experiment-tracking server.
  - Record your answer in `docs/project/DECISIONS.md`.

## Recurring

- [ ] H09 · Review (about five minutes a day at first, then twice a week)
  - Read the top of `docs/project/PROGRESS.md`. Open the live site. Skim the latest commits.
  - Check for open issues labelled `incident`.
  - Read each new file in `docs/explainers/`. You will be asked about this in interviews.
  - Leave this item unticked; it never finishes.

## Added by the agent

- [x] H10 · Make GitHub Actions jobs start
  - Every `ci` run on `main` fails within about 5 seconds and never gets a runner
    (run https://github.com/JASHD12/forecast-arena/actions/runs/43195868006, attempts 1
    and 2). The workflow file and action versions are valid; this pattern usually means an
    account-level block (billing / spending limit, a locked account, or Actions disabled
    or restricted in Settings > Actions > General).
  - Open the run in the browser: the annotation at the top of the job says the exact cause.
    Fix it there (the agent must not change repository or account settings).
  - Check: re-run the job; it should reach the "make check" step and go green.
  - Needed for T002, T074 (CI accessibility job), T083 (CI Docker job), T056 (weekly
    dry-run dispatch) and every live task (T030 onwards).
- [ ] H11 · Approve a workflow that opens a non-incident issue
  - T084 asks for a monthly workflow that opens an issue listing outdated dependency pins.
    The standing approvals in CLAUDE.md cover only issues labelled `incident`, so this is
    not pre-approved. If you agree, add a line to CLAUDE.md's standing approvals, e.g.
    "8. Committing a workflow that opens and updates one issue labelled `dependencies`
    listing outdated pins", and tick this item. Until then the report goes to the job
    summary of the `deps` workflow.
  - Needed for T084b. Exact steps: open `CLAUDE.md` on GitHub > pencil icon, add under "Standing approvals" the line
    `8. Committing a workflow that opens and updates one issue labelled \`dependencies\` listing outdated dependency pins.`
    Commit it (a PR is fine), tell the agent "H11 done", and tick this box. The agent may not add this line itself.
- [x] H12 · Crypto: confirm CoinGecko terms, add the key, approve the workflow secret  (2026-11-22: Demo key created and stored as the secret `ARENA_COINGECKO_API_KEY`; crypto switched on by default in the workflows at the owner's request. Still on you: read https://www.coingecko.com/en/api_terms once and keep the credit link; add standing approval 7 to CLAUDE.md (done by the agent at your instruction on 2026-11-22); if the repository variable `ARENA_DOMAINS` exists, edit it to end with `,crypto` or delete it so the new default applies.)
  - Read the CoinGecko API Terms of Service in your browser:
    https://www.coingecko.com/en/api_terms . Check that a free Demo key may be used to show
    daily prices and yes/no outcomes derived from them on a public, non-commercial research
    site with the credit "Data provided by CoinGecko". If it may not, tell the agent and
    crypto stays off. (The agent could not read this page: it answers 403 to scripts, and
    opening it in a headless browser was refused by the permission system. Refused
    command: `node terms.js .../cg/terms.txt` (Playwright `page.goto` of the terms page),
    wanted to read the terms before building, per AGENTS.md S7.)
  - Create a free CoinGecko Demo account and an API key (developer dashboard).
  - Add it as an Actions secret named `ARENA_COINGECKO_API_KEY` (Settings > Secrets and
    variables > Actions > New repository secret). Never paste it anywhere else.
  - Add to CLAUDE.md's standing approvals: "7. Committing workflows that pass the
    repository secret `ARENA_COINGECKO_API_KEY` to api.coingecko.com to fetch crypto
    prices." (Approval 2 covers only the LLM key.)
  - Tick this item. Needed for T045e.
  - **EU/German rules check (agent's assessment of 2026-11-22; not legal advice).** Publishing free probability forecasts of daily
    crypto price moves, with no trading, no recommendation and no money involved, is not a regulated crypto-asset service under MiCA
    (Regulation (EU) 2023/1114: issuance, custody, exchange, advice and similar services need authorisation; a general forecast is not
    personalised advice) and not investment advice or a financial analysis under the WpHG, because crypto-assets are not financial
    instruments and nothing says "buy" or "sell". The rules that do apply: (1) MiCA's ban on market manipulation and misleading
    information, so never present a forecast as certain and state the track record honestly (the site already does); (2) no
    recommendations, no price targets as advice, no links to exchanges, no affiliate links, no donations tied to crypto content;
    (3) the "research project, not advice" notice on every page and the CoinGecko credit "Data provided by CoinGecko" with a link;
    (4) a complete Impressum (H14: street address) and the privacy page, as for the rest of the site; (5) no personal data.
    It changes if the project ever earns money from the crypto content, lets visitors stake anything, or gives individual
    recommendations: then get advice from a lawyer (IT or financial regulation) first. A one-hour consultation before going live is
    cheap insurance, but nothing here requires it.
  - **How to switch it on, in order:** (1) do the steps above (terms, key, secret, CLAUDE.md approval 7, tick H12); (2) tell the agent;
    (3) the agent adds the crypto notice and attribution checks, runs one dry run, and asks you to set the repository variable
    `ARENA_DOMAINS` to `power,weather,attention,markets,crypto` (Settings > Secrets and variables > Actions > Variables; the agent
    cannot change variables); (4) the first crypto questions appear in the next evening batch and start as rehearsal-only (outside
    the headline until 30 days). To stop at any time, set the variable back without `crypto`.
- [x] H13 · Optional: switch the AI forecasters to a frontier model
  - Declined by the owner on 2026-11-12: the project must stay (almost) free. The AI
    forecasters stay on `claude-haiku-5-5`, and the daily token cap in the workflows is
    150000 (worst case about $1 a month). Recommended: set the monthly spending limit in
    the Anthropic console to $1-2 as a second safety net.
- [ ] H14 · Add your street and house number to the Imprint
  - German law (DDG section 5) expects a full postal address in the Impressum, not only
    postcode and city. Add the street line in `site_content/imprint.md` and
    `site_content/privacy.md` (above "35390 Gießen"), or tell the agent.
- [ ] H15 · Players' leaderboard: form, consent and privacy
  - Create a Google Form whose published response CSV has exactly the columns
    `code,question_id,probability,submitted_at,consent` (one row per answer; `code` is a
    random player code of 12-64 letters, digits, `_` or `-`; `consent` is `yes` when the
    consent box is ticked; `submitted_at` in ISO 8601 with a UTC offset). Do not ask for
    names or emails. Set the Actions variable `ARENA_PLAYERS_CSV_URL` to the CSV link
    (the `players` workflow reads it at 09:00 and 09:15 UTC; see `src/arena/forecasters/players.py`).
  - Write the consent text and extend `site_content/privacy.md` (a player code links a
    person to their forecasts; ledger entries cannot be erased). The agent drafts both on request.
  - Needed for T162.
- [ ] H16 · Recruiter page details
  - Put your degree, university, expected graduation, availability (hours/week, start
    date), languages and LinkedIn URL into `site_content/recruiters.md`, or tell the agent.
  - Short facts for the first screen go into `site_content/recruiter_facts.json`; every key
    is optional and anything missing is simply not shown (https links only):

```json
{"city": "Berlin", "availability": "20 h/week from 2027-01-04", "languages": "German B2, English C1",
 "linkedin": "https://www.linkedin.com/in/YOUR-NAME", "cv_url": "https://YOUR-HOST/cv.pdf",
 "email": "you@example.org"}
```

  - With `cv_url` the main button becomes "Download CV (PDF)"; otherwise LinkedIn or email.
- [ ] H17 · Proofread the German page
  - Ask a German speaker to read `site_content/de.md` / the "Auf Deutsch" page once it
    exists (T141).
- [ ] H18 · Repository presentation on GitHub
  - Repo settings (owner only): description, website link, topics (e.g. forecasting,
    machine-learning, llm, mlops, rag), and pin the repo on your profile.
  - Suggested description: "Live public benchmark: classical ML vs LLM agents forecasting tomorrow, with forecasts locked in a hash-chained ledger before the answer exists."
    Topics: forecasting, machine-learning, llm, llm-agents, mlops, time-series, data-science, python, github-actions, langgraph.
    Social preview (Settings > General > Social preview): upload `src/arena/site/static/og.png` (1200x630).
- [ ] H19 · Streamlit dashboard hosting (optional, free)
  - After T143: create a free Streamlit Community Cloud account, deploy
    `apps/dashboard/streamlit_app.py` from this repo, and set the Actions variable
    `ARENA_DASHBOARD_URL` to its address.
- [ ] H20 · External scheduler for the lock-critical jobs (optional, recommended; since 2026-11-24 the workflows also have many more scheduled slots, T329, which helps but cannot guarantee a start before the lock)
  - Why: GitHub starts scheduled runs hours late on this repository (morning slot 00:15 started
    06:20 to 07:53 UTC; evening runs 22:52 to 04:00; players runs 17:31 to 19:37, after the
    lock). The lock is 09:30 UTC, so one very late day loses a batch.
  - What: in a free cron service (or on a machine you own), create these calls with a
    fine-grained token that has only "Actions: read and write" on this repository:
    - morning: every hour from 05:00 to 08:00 UTC, `workflow_dispatch` of `morning.yml`;
    - evening: once at 20:00 UTC, `workflow_dispatch` of `evening.yml`;
    - players (only after H15): once at 09:00 UTC, `workflow_dispatch` of `players.yml`.
  - Request for each (replace WORKFLOW and TOKEN; keep the token in the cron service):

```bash
curl -X POST -H "Authorization: Bearer TOKEN" -H "Accept: application/vnd.github+json" \
  https://api.github.com/repos/JASHD12/forecast-arena/actions/workflows/WORKFLOW.yml/dispatches \
  -d '{"ref":"main","inputs":{"dry_run":"false"}}'
```

  - Safe to repeat: a morning run after the batch is sealed does nothing, an evening run after
    questions exist does nothing, and a players row already written is never replaced.
  - Do not give the token to the agent (AGENTS.md S2, S3). Done when the Status page shows
    seven days of morning runs starting before 08:30 UTC.
  - Progress (checked 2026-11-26): set up at cron-job.org (morning 05:00-08:30, evening 20:00 and 20:30, resolve every 3 hours at :20). The evening batch of 25 Nov was published by the 20:02 UTC dispatch (GitHub's own evening slots did not fire); GitHub's morning cron sealed the 25 and 26 Nov batches at 03:25 and 02:32 UTC, so the morning dispatches only record "already sealed". Two on-time mornings so far; tick this after about 2026-12-01 if it keeps up.
  - 2026-12-17 (revision 4 of the plan): stays optional. The day without a batch (2026-11-24) was a morning run that started at 12:27 UTC, after the lock; since late November the cron-job.org dispatches start the morning job at about 05:01 UTC. If you want a second outside starter, the Worker of datapilot's F11 can also start `morning.yml`; tell the agent, and it adds here which workflow and ref to start and shows that a run started on a day that already has a batch ends without a second append.
- [ ] H21 · `main` now rejects direct pushes (found 2026-11-19)
  - What happened: `git push origin main` was refused: "Protected branch update failed ...
    Changes must be made through a pull request. 2 of 2 required status checks are expected."
    CLAUDE.md standing approval 1 allows pushing to `main`, so the branch rule was added
    after it. The agent did not retry or look for another route (AGENTS.md 2.4, S4, S10).
  - Refused command: `git push origin main` (commit "T200-T203 ...").
  - The work is on branch `claude/relaxed-bardeen-rmhyal` (pushed there, as the session requires).
  - You decide: (a) merge that branch yourself via a pull request (the agent does not merge), or
    (b) change the branch rule or the standing approval so the agent may push to `main` again.
    Until then Phase 12 tasks stay on the branch and CI/promote results for them are unconfirmed.
- [x] H22 · Decision: raise the LLM eval token cap for the larger ablation (T223b)
  - Why: the 24-question run of 2026-11-19 stopped at the default 60,000-token cap (about 14
    questions for two variants). A fair 24-question comparison of plain and context needs about
    100,000 tokens (roughly 2 US cents on the current model); adding the agent variants needs
    more.
  - Decision for you: allow the `max_tokens` input of `llm-eval.yml` to go up to 150,000 for one run?
    Reply yes (and the agent dispatches it from `main`) or no (T223b stays at the 60,000-token size).
  - Decided 2026-11-19 (yes, same model): one run with `max_tokens=100000` was dispatched from `main` (about 2 US cents). A free model was considered; the free options need an account or a much weaker local model.
- [x] H23 · Decision: one paid eval run of the agent variant (T223b)
  - What: dispatch `llm-eval.yml` from `main` with `agent=true`, `limit=12`, `max_tokens=200000`,
    plus the default plain and context variants. The agent makes up to 6 requests per question.
  - Estimated cost: 24 questions of plain plus context cost about 2 US cents; the agent is
    roughly 5 times heavier per question, so about 8 US cents at most for 12 questions (hard cap
    200,000 tokens).
  - Reply yes and the agent dispatches it, reads the result from the job log and commits it; or no.
  - Decided 2026-11-19 (yes): run 44611596780 dispatched from `main` (`agent=true`, 12 questions, 200,000-token cap); it cost about 1.8 US cents.
- [x] H24 · Start the official record (this also switches the ensemble on)
  - Owner reported on 2026-11-20 that `ARENA_OFFICIAL_START_NOT_BEFORE=2026-11-23` is set (the agent cannot read repository variables to confirm; the Status page "Road to the official record" shows the effect).
  - You said yes on 2026-11-19 to a start on **2026-11-23** and asked the agent on 2026-11-20 to set it. The agent
    cannot: `gh variable set` / the Actions variables API is refused by the sandbox proxy (HTTP 403, command
    `gh variable list`), and repository settings are outside its approvals (CLAUDE.md, S4). No other route was tried.
  - Steps: on GitHub open the repository > Settings > Secrets and variables > Actions > tab "Variables".
    Edit `ARENA_OFFICIAL_START_NOT_BEFORE` if it exists, otherwise "New repository variable". Name:
    `ARENA_OFFICIAL_START_NOT_BEFORE`, value: `2026-11-23`. Save. Nothing else (no workflow edit).
    Do it before the morning run of 2026-11-22 so the daily clean-day check sees it.
  - What it does: the official record starts on the later of the day after five clean days in a row
    and 2026-11-23. From then the headline scores, findings and the leaderboard count only official days
    and nothing may be tuned on them (integrity rule I8). Rehearsal days stay visible but do not count.
  - Expected timeline: 17 and 18 Nov are clean; if 19 to 22 Nov are clean too (a successful morning run,
    the evening job done, health green, day sealed, no open incident), the record starts on 2026-11-23.
    The evening job runs late on GitHub (see H20), so one late evening can make a day unclean and move the
    start; the Status page ("Road to the official record") lists each day and its reason.
  - Ensemble: it registers itself when 300 resolved common-set forecasts, that is 75 questions answered by all four members of the common group (`MIN_COMMON` in `scoring/boards.py`; the group had five members until `llm_plain` was retired on 2026-11-27; about 12 to 15 a day), have
    resolved in the official record, using the Monday cutoff, so its first forecasts are expected in the
    batch of Monday 2026-11-30. If the start slips, so does this by the same days.
  - How to check: Status page; `meta/official_start.json` on the `ledger` branch; then the "ensemble" row
    on the Leaderboard and `ensemble` forecasts in the ledger.
  - Undo: set the variable back to `2099-12-31` before the start is written. Once `meta/official_start.json`
    exists it is never changed.
- [ ] H25 · Decision: wording of "supported" on boards that still say "too early to tell"
  - Today the leaderboard shows "supported: better than base_rate" in the Reading column even when the same board is
    labelled "too early to tell" (3 days, 30 questions). A first-time reader finds that contradictory.
  - Proposal: show "early sign: better than base_rate" while a board carries the "too early to tell" label, and
    "supported" only after the 30-day and 300-forecast gates. Statistics and the label rule stay as they are; only the
    word changes. SPEC section 10 (scoring and wording) is yours to change, so the agent has not touched it.
  - Reply yes (and the agent changes the wording and its tests) or no.

## Experiments lab (Phase 14, owner request 2026-11-21)

- [x] H26 · Run the QLoRA notebook on Colab (needed for T245)  (done 2026-11-22)
  - Open `notebooks/lab/qlora_qwen_forecast.ipynb` from the repository in Google Colab (File > Open notebook > GitHub, or the
    badge at the top of the notebook), Runtime > Change runtime type > T4 GPU, then Runtime > Run all. It takes about 30 to 60
    minutes. At the end it prints the SHA-256 of every output file and writes `outputs.zip`; download it.
  - You need a Google account. The agent cannot do this (AGENTS.md S2: no accounts, no signing up).
- [x] H27 · Approve the use of the Claude API key for non-forecast lab runs (needed for T247 and T252b)  (approved by the owner in chat, 2026-11-22: distillation labels and the LLM judge, within the US$2.00 lab budget; each run is still a manual dispatch)
  - CLAUDE.md standing approval 2 covers workflows that use `ARENA_LLM_API_KEY` to generate forecasts. The lab also wants two
    small paid runs: distillation labels (about US$0.35) and an LLM-as-judge run (about US$0.10), together at most US$2.00
    (`docs/project/LAB_BUDGET.md`). Reply yes to allow the agent to commit those two workflows; each is still a manual dispatch.
- [x] H28 · Upload the lab files as GitHub release assets (needed for T245)  (done 2026-11-22: release `lab-qlora-r1`)
  - After H26: GitHub > repository > Releases > Draft a new release, tag `lab-qlora-r1`, attach the files from `outputs.zip`
    (adapter, GGUF, logs; the training data is already in the repository, nothing to upload for it), publish.
    Paste the printed SHA-256 values and the release URL into the chat. The agent then pins them in code.
- [ ] H29 · Label 30 model rationales for the judge calibration (needed for T252b)
  - Easiest: open `lab/judge/label-cards.md` on GitHub (one readable card per item, nothing pre-filled, same 30 items as the sheet below) and
    note your three numbers per card. The raw table is `lab/judge/label-sheet.csv` (GitHub > the file > "Raw", or download it; 30 rationales, no forecaster names). For each row read the question, the data excerpt, the probability and the rationale, then give three whole numbers
    from 1 (poor) to 5 (excellent): **data_use** (are the numbers used correctly, none invented), **direction** (does the probability
    follow from the rationale), **hedging** (is the confidence right for the evidence). Do not guess the outcome.
  - The agent rated the same 30 cards itself (`lab/judge/ratings-agent.json`, card `docs/lab/judge-agent.md`); that is labelled as an LLM rater and does not replace your labels. If you still prefer not to label, say so and H29 stays open as "uncalibrated against humans".
  - Send me 30 lines in the chat, nothing else: `id,data_use,direction,hedging` (for example `9dcceff67a,4,5,3`). The agent writes
    the labels file and computes the agreement with the judge.
- [x] H30 · Decision: allow shadow forecasting (no longer needed: the lab techniques run live as normal forecasters, Phase 15)
  - A shadow forecaster writes real forecasts before the lock into a separate `shadow/` tree on the ledger that no board reads.
    It needs a small ledger-schema change. Reply yes to allow it, or no to keep both tasks as written proposals.

- [x] H31 · Approve one paid `llm-eval` run on the two frozen lab test sets (needed for T250)  (approved by the owner in chat, 2026-11-22; workflow `lab-routing.yml`, about US$0.15)
  - The routing study needs Claude's `llm_context` probabilities on all 276 test questions (`evals/golden/power-2026-10.jsonl` and
    `power-2026-11a.jsonl`). The existing workflow `llm-eval.yml` does it in one dispatch for about US$0.15 (recorded cost per call
    about US$0.0004, total lab budget limit US$2.00). Reply yes and the agent dispatches it once, with a token cap.
- [x] H32 · (owner decided 2026-11-22: calibrate on the GGUF (b) AND go live now with the pinned map; the workflow default is on, repository variable `ARENA_LLM_LOCAL_FT=0` switches it off) How the fine-tuned model goes live (needed for T271's go-live; you decided "whatever the result")
  - What the evidence says (`docs/lab/qlora-r1.md`, 276 test questions, 46 days; lower Brier is better):
    tuning helps (tuned 1.5B beats its untuned self, interval excludes zero) but the tuned 1.5B model is **worse than the plain base rate**
    and far from the `ml` champion; the 0.5B LoRA model is slightly better than the 1.5B QLoRA model. The 4-bit GGUF that would run live
    **missed the pre-registered parity limit** on 31 rows (Brier loss 0.0123, limit 0.005), probably because the Platt map was fitted on
    the Colab margins, not on the GGUF's.
  - Options, reply with a letter: (a) go live as pinned (Colab Platt map; expected a little worse than the card shows), flag `ARENA_LLM_LOCAL_FT=1`;
    (b) first calibrate on the GGUF itself: the agent adds a manual `lab-eval.yml` run that scores the validation and test sets with the GGUF
    on a free runner (a few hours, no API key), refits Platt on validation only and pins that (new version string); (c) do not go live yet.
    The agent recommends (b), then (a).
  - Also, if you ever set the repository variable `ARENA_LLM_MAX_TOKENS_PER_DAY`, it overrides the workflow default: it must be `500000` (since 2026-11-28) or deleted, otherwise `agent_skills` is cut off by the old cap.

- [ ] H33 · Mac smoke run for the monthly retrain (needed for T281a), and later the launchd schedule
  - Needs your MacBook Air (M5, 16 GB). The agent cannot reach it from the cloud, so it will give you one script to run; send back the printed
    summary (memory, minutes, Brier). Run it on mains power, lid open. Do not schedule anything yet: the monthly schedule steps come after the smoke
    result in T281c.
- [ ] H34 · Phoenix documentation not reachable (T255b)
  - The agent could not read `https://arize.com/docs/phoenix/self-hosting/deployment-options/docker` (host does not resolve here), so it did not write a `make smoke-phoenix` target from memory. To unblock: allow the host `arize.com` for the session environment, or paste the page's image name, ports, OTLP traces path and licence into this item. Optional: nothing else depends on it.
- [x] H35 · Run the DPO notebook on Colab (needed for the DPO result, T299)  (done 2026-11-22: release `lab-dpo-r1`; no GGUF, the optional export cell failed on a notebook bug that is now fixed; rerun only if you want a DPO GGUF)
  - Ready: `notebooks/lab/dpo_qwen_forecast.ipynb` with the pre-registration `lab/prereg/dpo-forecast.md` (both on `main` after this PR is merged). Same steps as H26/H28: Colab, free T4, Runtime > Run all (about 1.5 to 2.5 hours), upload `outputs.zip` and the `.gguf` as release `lab-dpo-r1`, paste the release URL and the hashes (also `run_summary.json`). The export step stops with a clear error if the GGUF is not produced.
- [x] H36 · OK for the small paid runs of self-consistency (k=5) and the LLM judge (needed for T298)  (approved by the owner in chat, 2026-11-22)
  - Each is one capped manual workflow run within the US$2.00 lab budget (`docs/project/LAB_BUDGET.md`); the agent states the estimate and the cap before dispatching and waits for your yes.

- [ ] H37 · Optional: check the Terraform formatting on your own machine (T292)
  - The agent wanted to download the Terraform CLI from releases.hashicorp.com and run `terraform fmt -check -recursive infra/aws` locally before pushing; the permission system refused that action, so the agent did not retry or look for another route. The same check runs in CI (job `terraform`), which is enough; nothing is blocked. If you want to see it locally: install Terraform 1.17 from the official site and run `terraform fmt -check -recursive -diff` in `infra/aws`.

- [ ] H38 · Optional, only if you name a new topic: allow more data hosts so the agent can read their terms and record real responses (T302)
  - Blocked by the cloud environment's network allowlist (not by the sources): `www.umweltbundesamt.de`, `luftqualitaet.api.bund.dev` (air quality), `autobahn.api.bund.dev` (roadworks and traffic), `ec.europa.eu` (Eurostat), `www.bundesbank.de`. To allow them: claude.ai > Settings > the environment "forecast-arena" > Network access > add the hosts (exact names), then tell the agent. Nothing is blocked meanwhile. The owner said no to a pollen topic (2026-11-22); this item matters only if you name another topic. Crypto stays off until H12.
- [x] H39 · Run the distillation notebook on Colab (needed for the student model of T247; only after the label PR is merged)
  - Open `notebooks/lab/distill_qwen_forecast.ipynb` (File > Open notebook > GitHub, `JASHD12/forecast-arena`, branch `main`), Runtime > Change runtime type > **T4 GPU**, Runtime > **Run all** (about 1 to 2 hours). It trains the small model on the teacher's probabilities (`lab/data/distill-labels-v1.json`, already in the repository) and prints the SHA-256 of every output file. No GGUF is needed.
  - Download `outputs.zip`, unzip it, then GitHub > Releases > Draft a new release: tag `lab-distill-r1` (target `main`), tick pre-release, attach `scores_distill_1_5b.jsonl`, `run_summary.json`, `SHA256SUMS.json`, `train_log_distill_1_5b.json` (and the adapter file if you like), publish, and paste the release link into the chat. The agent then evaluates it against the teacher, the QLoRA model and the base rate.

- [ ] H40 · forecast-audit: owner-only steps (T324)
  - Contact and CV: add your CV link / LinkedIn / email to `site_content/recruiter_facts.json` (H16); the recruiter pages show a contact button only when you do.
  - Confirm the wording "Backend engineer targeting applied ML roles in Germany" on `recruiters-ml.html`, or tell the agent your real title.
  - GitHub About text and topics (repository settings, so the agent cannot): description "Offline tool that audits alert decisions from forecast probabilities against a baseline" and topics `forecasting`, `forecast-verification`, `python`, `energy`.
  - Discovery and pilot: run `docs/pilot/forecast-audit-pilot.md` with three volunteers and record the results.
  - Outreach choice (openmod or PyData Berlin) and whether to open an upstream issue (`docs/upstream/scores-candidate.md`): your decision; the agent posts nothing.
  - Tagging a `forecast-audit-v0.1` release from `docs/releases/forecast-audit-v0.1.md` is yours.

- [x] H41 · Optional: decide on the in-browser model tier for Ask the Arena (T316)
  - Today the chat answers from lookups and document search only; nothing is downloaded. A third tier could rephrase retrieved facts with a small model that runs in the visitor's browser (about 300 MB, loaded only after a click, from a third-party host). It needs your OK because it changes the privacy page and adds an outside download. Reply "yes tier 2" or leave it as is.
  - Answered yes 2026-11-23 (chat): tier 2 is built. Please test it once after the redeploy, in a recent desktop Chrome or Edge: open Ask the Arena, click "Load the in-browser model" (about 290 MB), ask "Who is winning?" and tell me what appears. The agent could not run it on a real WebGPU browser or reach jsDelivr, so this is the first real test.

- [ ] H42 · Put Forecast Arena on your GitHub profile (T326)
  - Work experience: added from your CV (2026-11-24) as `site_content/profile_cv.md` (four roles, wording copied from the CV, no phone or email). Edit that file and run `python scripts/profile_readme.py` to change it; `docs/profile/PROFILE_README.md` is the text to paste.
  - The agent cannot do this: the profile page is the README of a separate repository (`JASHD12/JASHD12`), and About text, topics and pinning are repository settings.
  - Profile README: GitHub > New repository, name exactly `JASHD12` (public), tick "Add a README file", create. Open its `README.md`, replace everything with the contents of `docs/profile/PROFILE_README.md` from this repository (regenerate first with `python scripts/profile_readme.py` after the latest merge), commit. It then shows on https://github.com/JASHD12.
  - 2026-12-07: the profile now has a generated banner and project cards (light and dark SVGs, `docs/profile/*.svg`, served from the site under `/profile/`). Follow `docs/profile/OWNER_STEPS.md` (paste after the site is rebuilt; pins, bio, repo descriptions, archive old repos).
  - Pin: your profile > "Customize your pins" > tick `forecast-arena` (and `JASHD12` is not needed).
  - About box of `forecast-arena` (gear icon next to "About"): description "Live public benchmark: classical ML vs LLM agents forecasting tomorrow, with forecasts locked in a hash-chained ledger before the answer exists." Website `https://jashd12.github.io/forecast-arena/`. Topics: forecasting, machine-learning, llm, llm-agents, mlops, time-series, data-science, python, github-actions, langgraph. Tick "Use the topics..." as you like; untick Releases/Packages if empty.
  - Check the wording "Specified and directed by me; implemented with AI coding agents" is how you want to describe your role; add your CV/LinkedIn/email to `site_content/recruiter_facts.json` (H16) so the profile shows a contact line.


- [x] H43 · Decide whether to try the committee again as `committee-r2` (T368): answered yes 2026-11-26 (chat); built, pre-registered, run pending the merge
  - Result of r1 (2026-11-26): it answered 37 of 90 questions because the skeptic's JSON broke (119 of 316 calls hit the 300-token output limit) and it was worse than `agent_skills` on those 37. `agent_skills` also missed its rule by a hair (cost 1.31x against 1.30x; the Brier interval includes zero). Nothing is live; see DECISIONS and `docs/lab/agent-committee.md`.
  - If yes: say "go for committee-r2" in chat. The agent then writes the fix as a new version (larger output budget for the scout and the skeptic, tolerant critique parsing), pre-registers it before any run, and asks you for the cost estimate of one more paid run (about US$0.15-0.25 for the committee arm; budget left after this run: US$0.50).
  - If no: tick this item and write "no"; the r1 result stays as the published outcome.

- [x] H44 · Decide whether Reddit may be used for the sentiment forecaster (T371b)
  - Why it is an owner decision: the Reddit Data API Terms (https://www.redditinc.com/policies/data-api-terms, read 2026-11-27) forbid "using User Content to train a machine learning or AI model without the express permission of rightsholders" (3.2), require deleting data not needed for the approved use, and forbid revenue from the API. The agent also could not read the rate limits (the Developer Documentation page only served a JavaScript check to its fetcher). Using the sentiment of posts as an input of a fitted model may fall under 3.2. The agent will not guess.
  - Recommended default: **no Reddit**. The forecaster runs on GDELT news tone alone (Part 1 as built). Reply "no Reddit" and T371b is closed.
  - If you want Reddit anyway: read https://www.reddit.com/wiki/api/ and the terms yourself, then reply "yes Reddit". You then need to: create a Reddit "script" app on your own account (https://www.reddit.com/prefs/apps) and accept the terms, add the repository secrets `ARENA_REDDIT_CLIENT_ID` and `ARENA_REDDIT_CLIENT_SECRET` (Settings > Secrets and variables > Actions; the agent never sees the values), and add standing approval 8 to `CLAUDE.md` for workflows that send them to Reddit's API. Until all of that is ticked the agent builds nothing that calls Reddit.
  - Answered 2026-11-27 (chat): **no Reddit, stay GDELT only.** T371b is closed; no Reddit secrets or CLAUDE.md approval 8 are needed. X is not used either (DECISIONS 2026-11-27).

- [ ] H45 · Approve the one paid run of the headline-label comparison (T375)
  - *Status 2026-12-06: still open and still optional. No result file `lab-sentiment-labels.json` exists. The estimate below still fits the remaining lab budget (about US$0.88). To run it, reply "run the labels" in chat; nothing is spent before that.*
  - What it does: 500 current crypto headlines from GDELT are rated by a small open model (free, on the runner) and by Claude Haiku (paid), and the agreement is measured (`lab/prereg/sentiment-labels.md`). No headline is stored or shown. Estimated cost about 150,000 tokens, about US$0.03 to US$0.10; hard cap 400,000 tokens; lab budget left US$0.32.
  - It only helps the portfolio story (open model against LLM labeller); no forecaster needs it. Skipping it costs nothing.
  - To approve: reply "run the labels" in chat after the Part 1 pull request is merged. The agent then dispatches the workflow `lab-sentiment-labels` from `main` once.

- [x] H46 · Choose the budget tier for the Part 2 paid evaluation (T381, `lab/prereg/analyst-and-calibration.md`)
  - *Status 2026-12-06: closed. The owner chose tiers A to D, the runs finished and the results are in `evals/results/` (T381, T382, Tier D). The text below is the original question and its US$ figures are out of date; the lab budget now has about US$0.88 left (US$5.62 of 6.50 spent).*
  - The lab budget had US$0.32 left. Tier A (about US$0.13): `agent_analyst` and `llm_context` on the 90 November power questions. Tier B (about US$0.10 more): `llm_context` on the 186 October questions. Tier C (about US$0.40 more): `agent_quant`, `agent_skills` and `agent_analyst` on 120 weather and Wikipedia replay questions. The Part 1 label comparison (H45, at most about US$0.10) uses the same budget.
  - Reply with the tier and, for B or C, the new total lab budget (for example "tier A" or "tier A, B and C, lab budget US$2.50"). The agent then dispatches `llm-eval` from `main` once per tier, after the Part 2 pull request is merged. Nothing is spent before your reply.

- [ ] H47 · Hiring-impact actions only you can do (Part 3 of the hand-off plan)
  - Repository About (gear icon next to "About"): description "Live benchmark: AI agents vs a classical ML model forecasting tomorrow, every forecast locked before the answer exists"; website `https://jashd12.github.io/forecast-arena/`; topics `machine-learning`, `llm`, `ai-agents`, `forecasting`, `mlops`, `data-science`, `python`, `langgraph`, `time-series`. Pin the repository on your profile and publish the profile README (H42).
  - Fill `site_content/recruiter_facts.json` (H16): degree, university, semester, hours per week, start date, English and German level, city, LinkedIn, CV link. Without them the pages cannot show what a Werkstudent posting filters on (enrolment, hours, start). The agent never invents these.
  - Record the two-minute walkthrough from `docs/interview/walkthrough.md` and send the link.
  - CV: put the project in the first third of page one, three lines, one number, a link to the recruiter page; the same on LinkedIn (Featured).
  - Applying: send the recruiter-page link with two sentences tailored to each posting, apply in volume to Werkstudent roles, and ask for referrals. A project helps an application; it does not replace one.
  - Proofread the German page (`de.html`, H17); until then it is marked as not proofread.
  - Refresh the numbers when you want fresh ones: pull the `ledger` branch, then run `python scripts/standings_snapshot.py <ledger dir>`, `python scripts/readme_sections.py`, `python scripts/model_cards.py`, `python scripts/interview_numbers.py` and `python scripts/case_study_pdf.py <ledger dir>` (or ask the agent).

- [ ] H48 · Publish the new GitHub profile (T396; after the PR is merged)
  - Profile README: regenerate nothing; copy `docs/profile/PROFILE_README.md` from `main` into `JASHD12/JASHD12/README.md` and commit (the agent cannot push to that repository).
  - github.com/settings/profile: Bio `Software engineer · M.Sc. Data Science @ Uni Marburg · Python, Azure, Kafka, ML & LLM evaluation · building Forecast Arena`; Location `Gießen, Germany`; Website `https://jashd12.github.io/forecast-arena/`; public email: the one on your CV.
  - Pins ("Customize your pins"): `forecast-arena` and `datapilot`; leave the 2022 repos unpinned.
  - Repo About: `forecast-arena` description `Live benchmark: LLM agents vs a classical ML model forecasting tomorrow (electricity, weather, crypto); every forecast locked before the answer exists`, website the live site, topics `machine-learning, forecasting, llm, ai-agents, time-series, energy, mlops, python, github-actions`. `datapilot` description `Text classification and multilingual retrieval workbench: TF-IDF vs E5 embeddings, chronological evaluation`, topics `nlp, machine-learning, retrieval, python`.
  - Optional: archive or describe TODOLIST, CHAT-ROOMS, Expense-Tracker, Crypto_Feed, QuizCMS, Driver-Drowsiness-Detection, Share-Memories (reversible).
  - CV link: your CV PDF contains your phone number. If you want a "CV (PDF)" link, host a copy without it (for example in `JASHD12/JASHD12`) and tell the agent its https URL for `cv_url` in `site_content/recruiter_facts.json`.
  - Check your DataPilot numbers on the live profile (6,548 reviews, macro-F1 0.6475): the new text leaves them out until they are verified in that repository.

- [x] H49 · Launch `agent_hybrid` (T398; after the PR is merged)
  - 2026-11-28: superseded by the owner's decision to switch every wired experimental forecaster on by default (DECISIONS); set the repository variable to 0 to switch one off.
  - Agent first (no action from you): a dry run at about 00:05 UTC (`gh workflow run morning.yml --ref main -f dry_run=true -f only=agent_hybrid`; the run will look red because the health check reads the unsealed real checkout, the agent reads the morning step's log line), and a headroom check of the last three days' token and request use on the `ledger` branch. The agent writes the result under this item.
  - You, once the agent says the headroom is enough: GitHub > repository > Settings > Secrets and variables > Actions > Variables > New repository variable, name `ARENA_AGENT_HYBRID`, value `1`. To undo it, set the value to `0`.
  - The agent checks the next morning: coverage, skips, parse failures, no `budget_exhausted` skips on the core forecasters, the version string.

- [ ] H50 · Optional: archive GDELT news aggregates for a fresh-days test of `sentiment` (T402)
  - Only if you want the news-tone idea tested again: GitHub > repository > Settings > Secrets and variables > Actions > Variables > New repository variable, name `ARENA_SENTIMENT`, value `1`. The morning job then archives daily tone and article counts of the five coins in the crypto context (aggregate numbers only, no article text, no secret). To stop, set it to `0`.
  - About 60 days of archive are needed before a re-test is worth running; the agent then writes a new pre-registration first. The forecaster itself stays off (it failed its pre-registered rule, and the lag note explains why).

- [x] H51 · Optional: switch on `bandit_hedge` (T293; your call, no agent work left)
  - 2026-11-28: superseded by the owner's decision to switch every wired experimental forecaster on by default (DECISIONS); set the repository variable to 0 to switch one off.
  - It blends the other forecasters by Hedge weights learned from the ledger, with no tokens. Its replay on the early live record beat the equal-weight mean of the forecasters, not the `ml` model, and it is outside the headline board and the ensemble. To switch it on: GitHub > repository > Settings > Secrets and variables > Actions > Variables > New repository variable, name `ARENA_BANDIT`, value `1` (set it to `0` to switch it off). The agent checks the next morning that it appears with its version and no skips.

- [ ] H52 · Decide PR #65 (`agent_skills` r2 live) now that r2 is evaluated (T405)
  - Result (`docs/lab/agent-skills-r2.md`): H-S1' not met (Brier difference to `agent_quant` r2 -0.0014, interval includes zero), H-S2' met (cost 1.18 times, limit 1.30). By the pre-registered rule it stays off. Merging PR #65 is your explicit override of that rule (as you did for r1), and from the first live morning run the r2 version string is frozen (I8).
  - Options: (a) merge #65 as it is (launch r2, experimental, outside the headline board, 500,000-token cap); (b) close #65 and keep `agent_skills` off; (c) merge #65 with `ARENA_AGENT_SKILLS` set to `0` in the repository variables (cap change only). The agent does not change the flag.

- [x] H53 · Paid evaluation of the chart-reading forecasters (T414; after T410 to T413 are merged)
  - What: the pre-registered test `lab/prereg/vision-charts-r1.md` (does a model that sees charts of the data forecast better than one that reads the same numbers as text?) on the three frozen replay sets. The agent prints the cost estimate in the PR; the lab limit is US$3.50 and US$2.86+ is spent, so you need to state the new limit (for example "raise to US$X").
  - You: reply with the limit you allow, then the agent dispatches `llm-eval.yml` from `main`. Nothing goes live from this alone.
  - Answered 2026-11-28: lab limit US$5.00; the agent dispatches the three runs from `main` after PR #69 is merged.

- [ ] H54 · Optional: real weather imagery (DWD radar) as a source (T415)
  - Read `docs/lab/vision-sources-feasibility.md` (terms, storage, value). Decide: approve it as a source with a storage cap, or not. The agent builds nothing until you say yes.

- [ ] H55 · Get the `llm-eval.yml` variant fix onto `main`, then the agent dispatches the vision runs (T414)
  - What happened: the three vision runs (46244839071, 46244844291, 46244848982) were refused in 30 seconds, at no cost, because the workflow's variant whitelist did not list `llm_vision`, `llm_vision_only` and `agent_vision`. The fix is commit `c4472ba` (one line in `.github/workflows/llm-eval.yml` plus a test that every harness variant passes the whitelist); it passed `make check` (1269 unit, 8 e2e).
  - Refused action: `git push origin HEAD:main` was declined by the protected-branch hook ("protected branch hook declined"). Per `CLAUDE.md` the agent did not try another route to `main`. The commit is on the branch `claude/elegant-noether-e5b2qq` (cherry-picked, with this item).
  - You: merge that branch into `main` in the way you prefer (for example, open a pull request from `claude/elegant-noether-e5b2qq` to `main` on GitHub and merge it), then tell the agent. It then dispatches the three runs from `main` (about US$1.0, worst case US$1.4; lab limit US$5.00).


- [ ] H56 · Check repository variables after the retirement of four forecasters (2026-11-30)
  - The workflow defaults for `ARENA_AGENT_QUANT`, `ARENA_LLM_VISION`, `ARENA_AGENT_VISION` and `ARENA_LLM_CONTEXT_CAL` are now 0. If any of those exists as a repository variable set to 1 (Settings, Secrets and variables, Actions, Variables), it overrides the default and the forecaster keeps running: delete it or set it to 0. The agent cannot change repository variables.

- [x] H57 · OK to run the paid agent-memory replay (T422b) · answered 2026-11-30: go; done
  - What: the pre-registered test `lab/prereg/agent-memory-r1.md` (does an agent with a memory of its own record forecast better than `agent_skills` and `agent`?), three eval runs from `main`, about US$1.1 (US$1.6 at the caps); the lab limit is US$6.50 (you approved it on 2026-11-30), US$4.06 spent.
  - You: reply "go" after the pull request with the memory code is merged; the agent then dispatches `llm-eval.yml` three times. Nothing goes live from this alone.

- [x] H58 · Anthropic account usage limit reached on 2026-11-30 · the owner reset it the same day
  - What: the paid memory runs were cut off at about 15:35 UTC with "You have reached your specified API usage limits. You will regain access on 2026-12-01 at 00:00 UTC". That limit is set in the Anthropic console (Settings, Limits), outside this repository, and the daily forecasts use the same account. The evening and resolve jobs of 2026-11-30 may have had LLM calls refused (recorded as skips, not guessed); the next morning (09:00 UTC) is after the reset.
  - You: check the monthly limit in the Anthropic console and raise it if the project needs more room in December (the arena's own daily token cap is 1,500,000; lab runs add to it). The agent cannot change it.

- [ ] H62 · Decide whether `llm_own` may be trained on Claude Haiku 5.5 outputs (T440, blocks the Haiku teacher)
  - What I found (2026-12-03, quotes in `docs/SOURCES.md`): Anthropic's Usage Policy (effective 2026-11-12) lists "Use outputs to train an AI model (e.g., “model scraping” or “model distillation”)" among the things not to do "without prior authorization from Anthropic", and Commercial Terms D.4 say not to use the Services "to train competing AI models ... except as expressly approved by Anthropic". Neither page describes a self-serve exception. I do not interpret the terms for you.
  - Effect today: the Haiku-teacher code is written but locked (`allow_claude_teacher=False`, needs an owner decision id); nothing trains on Claude outputs. `llm_own` can still be built and trained on real outcomes, the `ml` teacher and code-written rationales (the plan's fallback), which is what PR 1 prepares.
  - Also for your attention (existing, not new): the 2026-11-22 distillation experiment (`lab/data/distill-run1-probs.json`, `distill-run2-probs.json`, `docs/lab/distill-r1.md`, student `distill_1_5b`) used Claude outputs as soft labels after 2026-11-12. You may want to decide whether to keep it, mark it, or ask Anthropic.
  - You: (a) ask Anthropic for written authorization (the Usage Policy names "prior authorization"), or (b) decide the fallback is enough and tick this as "no Claude teacher", or (c) record your own decision. Then tell the agent: "H62: allow" (with the authorization reference) or "H62: no Claude teacher".

- [ ] H59 · Run the three training notebooks on a free GPU (T444; after the PRs with the notebooks and the dataset export are merged; run `arena lab own-dataset` first, see the line below)
  - Open `notebooks/lab/own_midtrain.ipynb`, `own_sft.ipynb` and `own_rl.ipynb` from the repository in Google Colab or Kaggle (your account, free GPU), run them in order, and attach the adapter files to the release the notebook names. Report the run times. The first cell checks the GPU, the `transformers` version and fp16 support and stops with a clear message if the model cannot be trained there.

- [ ] H64 · Run the teacher notebook before the SFT notebook (T451; optional arm, after the PRs are merged)
  - Open `notebooks/lab/own_teacher.ipynb` in Colab or Kaggle (free GPU), first with `DRY = True`, then `DRY = False`. It loads `Qwen/Qwen3.5-9B` at the pinned revision in 4-bit and writes `lab/data/own/teacher-qwen3.5-9b.jsonl.gz` (resumable in chunks). Attach that file to the release the notebook names (or send it to the agent) and report the run time. Skip this item if you do not want the teacher arm; training then uses `ml` and outcomes only.

- [ ] H60 · Approve switching `ARENA_LLM_OWN=1` after the gate result (T446). The agent reports the pre-registered gate and the test-split comparison; the flag stays off until you decide.

- [ ] H61 · Only if the daily update does not fit the CPU runner: run the weekly update notebook yourself (T445).

- [ ] H65 · Create the AWS account and its safety net (T460; nothing in the AWS plan can run before this)
  - You (your account, your payment details; the agent never does this, S1 and S2): (1) create or use an AWS account, turn on MFA for the root user, and do not create access keys; (2) in Billing, create a monthly cost budget of US$10 with e-mail alerts; (3) in Amazon Bedrock, open "Model access" and enable Amazon Ergo in **Europe (Stockholm) eu-north-1** (the account's organization policy allows creating resources only in eu-north-1, us-east-1 and us-west-2, and buckets and Lambdas only in eu-north-1; model calls are allowed from any region, so if Ergo is not offered in Stockholm, enable it where it is and set the repository variable `AWS_BEDROCK_REGION`).
  - Why: the plan `docs/project/PROGRESS.md` / TASKS Part 7 keeps the whole AWS side under US$10 a month, with a deny-all budget action as the last backstop. If that action ever fires, detach the policy `forecast-arena-deny-all` from the roles `forecast-arena-gh-deploy` and `forecast-arena-gh-bedrock` to resume.

- [ ] H66 · Run the one-time bootstrap and set the repository variables (T460)
  - You: in a terminal with your own AWS credentials: `export AWS_REGION=eu-north-1; cd infra/aws/bootstrap && terraform init && terraform apply -var budget_email=<your address>`. It creates the Terraform state bucket, the GitHub OIDC provider, three roles and the cost cap. Then in GitHub, Settings, Secrets and variables, Actions, **Variables** (not secrets): `AWS_ROLE_PLAN`, `AWS_ROLE_DEPLOY`, `AWS_ROLE_BEDROCK` (the three `role_*_arn` outputs), `AWS_STATE_BUCKET` (the `state_bucket` output), `AWS_REGION` (eu-north-1), `AWS_BUDGET_EMAIL`, and only if Ergo is enabled in another region `AWS_BEDROCK_REGION`; and create a GitHub environment named `aws` (add yourself as required reviewer if you want an approval before each apply). No access key is ever stored.
  - Until these exist, `aws-plan`, `aws-apply` and `ergo-eval` are skipped.

- [x] H67 · Standing approval for the AWS workflows (T461)
  - The agent may not run them without it (`CLAUDE.md` lists what is pre-approved; AWS is not). Add to `CLAUDE.md` "Standing approvals" a line such as: "8. Starting this repository's `aws-apply.yml` and `ergo-eval.yml` with `gh workflow run`, which assume roles in the owner's AWS account through GitHub OIDC; calling Amazon Bedrock (Amazon Ergo) inside the US$10 monthly cap." Without it the first AWS step is marked `BLOCKED(permission)` and the agent continues with offline work.

- [x] H68 · Decide whether the opt-in Ask API may send a typed question to Amazon Bedrock (T467)
  *Draft notice text and the rules table are in `docs/project/handoff/privacy-aws-draft.md` (2026-12-04); approve or edit it, confirm the [CHECK] items, then tick H69.*
  *Owner said yes on 2026-12-04, with Claude Haiku 5.5 (EU profile) and tight limits (20 calls a day, US$1 a month; DECISIONS 2026-12-04). H69 is still open: the privacy notice does not yet name AWS or the consent, and the data-protection check is yours.*
  - Today the site promises "nothing you type is sent anywhere" (SPEC 17.x). The Ask API is a separate, opt-in endpoint (an explicit checkbox on `ask.html`, rate-limited, a hard monthly cap, no question text logged) that sends the question to Amazon Bedrock to reword facts the site already publishes. It is built but off (`enable_ask_api = false`). Tick this only if you accept that change; otherwise the API stays unbuilt in the cloud and the page is unchanged.


- [ ] H69 · EU and German data rules for the AWS parts (owner request 2026-12-04)
  *Parked 2026-12-04: owner chose NOT to enable the Ask API (`enable_ask_api` stays false, `ARENA_ASK_API_URL` stays unset; DECISIONS 2026-12-04). Nothing here blocks anything while it is off. The draft notice and rules table are in `docs/project/handoff/privacy-aws-draft.md` for if you turn it on later. The H70 mirror also needs the privacy-notice text, so it is parked unless you want it.*
  The AWS resources are in eu-north-1 (Stockholm). Amazon Ergo is offered only through the `us.` and `global.` inference profiles, and `global.` may route a request outside the EU. Before the Ask API (H68) is turned on, check this: (a) whether an EU-only Ergo profile exists by then; (b) if not, whether you accept the transfer, with a consent checkbox on `ask.html` and a privacy notice (Datenschutzerklärung) and Impressum on the German site; (c) a data-protection check by you or a lawyer. The agent gives no legal advice and keeps the Ask API off until you tick this and H68.
  *Update 2026-12-04:* the code now refuses any non-EU model and any request without consent. To go live you also need to (1) choose an EU model in the Bedrock console and give me its `eu.` profile id and prices, (2) write your privacy notice and imprint, (3) tick H68 and H69. I then add the `ask.html` opt-in (T469) and apply with `enable_ask_api=true`.

- [ ] H70 · After the apply: set three more repository variables (not secrets)
  From the Terraform outputs of the apply (the job summary): `AWS_SITE_BUCKET` (output `site_bucket`), `AWS_CLOUDFRONT_ID` (output `distribution_id`). They switch on the S3 and CloudFront mirror (`aws-mirror.yml`). Only when H68 and H69 are done and you want the cloud answer on the site: set `ARENA_ASK_API_URL` to the Ask API address (output `api_url`, an https URL); the next site build then shows the opt-in box and the privacy text.
- [ ] H72 · Optional: send LLM call traces to LangSmith (EU region), for a demo of the tracing
  Why: the project already records one OpenTelemetry span per model call; the opt-in export lets a visitor or interviewer see them in LangSmith. It is off until you do all of this. You: (1) create a LangSmith account and **choose the EU region when you create it** (the region cannot be migrated later), read and accept their terms and data-processing terms yourself, and decide whether your privacy notice must name them; (2) create an API key; (3) in GitHub, Settings, Secrets and variables, Actions, **Secrets**: `ARENA_LANGSMITH_API_KEY`; (4) add a line to CLAUDE.md's standing approvals that allows committing and starting `langsmith-export.yml`, which passes that secret to the LangSmith API (nothing is pre-approved for this today). Then tell the agent: it runs the workflow with `dry_run` first, then one real day. What leaves: span metadata only (model, token counts, prompt version, forecaster and question ids), never prompt or question text. Not needed for anything else; skip it if you prefer.

- [ ] H73 · Optional: GPU runs of the inference-engine comparison (T479b)
  When the agent has committed `lab/notebooks/serve_bench_gpu.ipynb` and the pre-registration `serving-r2`, open it in Colab (or on your own NVIDIA GPU), run all cells, and attach the result file it writes to the pull request the agent names. TensorRT-LLM needs an NVIDIA GPU; GitHub has no free GPU runner, so the agent cannot run these arms itself.
- [ ] H74 · Re-apply the AWS bootstrap so the budget deny-all also covers the Lambda roles (T483b)
  After the agent's pull request for T483b is merged: in a terminal with your own AWS credentials, from the repository root, `export AWS_REGION=eu-north-1; cd infra/aws/bootstrap && terraform init && terraform apply -var budget_email=<your address>`. Add the Lambda roles that exist (for example `-var 'budget_extra_denied_roles=["forecast-arena-app-shadow"]'`; the Ask API role only if `enable_ask_api` is on). Read the plan first: it should change only the budget action's role list and the budget action role's rights.
- [ ] H75 · Optional: run the LiteRT-LM Qwen4-35B-A3B notebook on Google Colab (T487)
  Not needed any more (2026-12-17): T487 was dropped with the scope freeze (T594). You can tick this item without running anything.
  After the agent's pull request for T487 is merged: open `lab/notebooks/litertlm_qwen4_colab.ipynb` from GitHub in Colab and run Cell 1 on the free runtime. It measures RAM and GPU and says whether the model's stated minimums (32 GB RAM for CPU, or 24 GB GPU) are met. If not, send the JSON it prints (the task closes with that finding), or choose a paid high-memory runtime yourself and run all cells; send back `evals/results/lab-serving-r2-litertlm.json`. The agent never pays or signs up.
- [ ] H76 · Amazon Ergo is "not available for this account" on Bedrock (T465, T466b)
  The approved smoke run of `ergo-eval.yml` (run 47415967426, 2026-12-04, 3 questions, cap 20,000 tokens) reached Bedrock through the OIDC role, and every call failed with `AccessDeniedException: amazon.ergo-1.0 is not available for this account` (0 tokens, US$0). The role and the keyless login work; the account cannot use the model. In the AWS console, region eu-north-1: Bedrock, Model access (or Model catalog), find Amazon Ergo and request or enable access; if it is not listed for your account or region, tell the agent (the model may be limited to some accounts or regions, and the pre-registration then closes with "not runnable", never with a guessed number). When access shows as granted, tick this item and the agent re-runs the 3-question smoke, then the batch smoke, then the pre-registered replay, one step at a time. The agent does not try another model or route meanwhile.
- [ ] H77 · Allow the cheap Bedrock model in the keyless role: re-apply the AWS bootstrap (T465b; also finishes H74)
  The Bedrock role may invoke only the listed models, and the list now includes Claude Haiku 5.5 through the EU profile. Only you can apply the bootstrap (it needs your own AWS credentials). After the agent's branch with this change is merged: in a terminal with your own AWS credentials, from the repository root, `export AWS_REGION=eu-north-1; cd infra/aws/bootstrap && terraform init && terraform apply -var budget_email=<your address>`. Read the plan first: it should change the Bedrock role's policy (and, once T483b is merged, the budget action's role list). Then tell the agent. Anthropic models on Bedrock may still say "not available for this account"; if the first call does, send the exact message (H76 then covers both models).

- [ ] H78 · New AWS rights and approvals for the retrain, watchdog and other AWS jobs (T490, T491)
  Approvals: on 2026-12-05 the owner said in chat that the agent may start `retrain-image.yml`, `aws-cost.yml` and `llm-lambda-bench.yml`; this is now CLAUDE.md standing approval 9. The bootstrap re-apply part of this item is done (H79).
  The bootstrap stack now grants the deploy role the rights the retrain task needs (ECS for the `forecast-arena-retrain` cluster, a security group in the default VPC, the models bucket). Same apply as H77: from `infra/aws/bootstrap` with your own AWS credentials, `terraform plan` first and read the diff, then `terraform apply`.
  Then, in this order, each only when you want it: (1) run `retrain-image` (Actions tab, environment `aws`), copy the image URI from the job summary; (2) run `aws-apply` with `enable_retrain` and `retrain_image`; (3) the first training run is the monthly schedule, or start the task by hand in the ECS console (cluster `forecast-arena-retrain`). The watchdog (`enable_watchdog`) needs the site mirror filled first (H70).
  Standing approval: CLAUDE.md approval 8 covers `aws-apply.yml` and `ergo-eval.yml` only. If you want the agent to start `retrain-image.yml` (and later `aws-cost.yml`) itself, add them to that line; otherwise start them yourself.
  Also in the same bootstrap apply: Glue and Athena (the data lake, `enable_lake`, T492) and Step Functions (the shadow-day state machine, `enable_pipeline`, T494; it needs `enable_shadow`). Both are off until you switch them on in `aws-apply`. After that, `aws-cost.yml` (T493) prints the month's real cost per service; run it once, then ask the agent to commit the result file.
  Serverless llama.cpp (`enable_llm_lambda`, T495): (1) run `llm-lambda-bench` with step `image` (about 20 to 40 minutes on the arm runner; it compiles llama.cpp and downloads the pinned 1.1 GB model); (2) run `aws-apply` with `enable_llm_lambda` and the printed image URI; (3) run `llm-lambda-bench` with step `bench` (a few cents of Lambda time). Add `llm-lambda-bench.yml` to CLAUDE.md approval 8 if you want the agent to start it. Then ask the agent to commit the result file. The bootstrap rights already cover it (`forecast-arena-*` Lambda and ECR names).
  Unverified, to check on the first run: that the `ubuntu-24.04-arm` runner label is available to this repository, and that the Scheduler accepts `FARGATE_SPOT` (see `docs/SOURCES.md`).

- [ ] H79 · Re-apply the bootstrap once more: the deploy role needs `logs:DescribeLogGroups` (T495; found 2026-12-05)
  The first `aws-apply` with `enable_llm_lambda` created the Lambda role and then stopped: the Terraform AWS provider reads a log group with `logs:DescribeLogGroups`, which cannot be limited to a name, so the bootstrap now has one read-only `LogsList` statement. Same steps as H77/H78: temporary IAM user in account 555241810988 with a CLI access key, `aws configure`, then from `infra/aws/bootstrap`: `terraform plan -var budget_email=<your address>` (expect `0 to add, 1 to change, 0 to destroy`: only the deploy role's policy), `terraform apply`, then delete the user and the key. After that the agent re-runs `aws-apply` with `enable_llm_lambda` and the image `555241810988.dkr.ecr.eu-north-1.amazonaws.com/forecast-arena-llm:a2a7f6f7a0ef` (already built and pushed), then the bench. The same right is needed by the watchdog, shadow and retrain log groups, so this unblocks them too.


- [ ] H80 · Bedrock says Claude Haiku 5.5 is "not available for this account" (T465b)
  On 2026-12-05 the 3-question smoke (`ergo-eval.yml`, run 47507744780, model `eu.anthropic.claude-haiku-5-5`, region eu-north-1) logged in keylessly but Bedrock refused every call with `AccessDeniedException: anthropic.claude-haiku-5-5 is not available for this account` (0 tokens, US$0). The IAM role is not the cause (the message is the service's, not an IAM denial). Anthropic models on Bedrock usually need a one-time access step in your account, which only you can do (no agent may accept terms, AGENTS S2): AWS console, region Europe (Stockholm) eu-north-1, Amazon Bedrock, Model access (or Model catalog), find Anthropic Claude Haiku 5.5, request or enable access and fill the use-case form if asked; also check that your account is not a new account with a payment-method hold. When it shows "Access granted", tick this item. The agent then re-runs the same smoke, then the registered run (`lab/prereg/haiku-bedrock-r1.md`). Nothing else to do; the Ask API stays off either way.

- [ ] H81 · Bootstrap re-apply for the state-bucket expiry (T483)
  The bootstrap stack now expires old versions of the Terraform state file after 90 days (the current version is never touched). It changes only the state bucket's lifecycle rule. Same steps as H79: temporary IAM user in account 555241810988 with a CLI access key and `aws configure`, then from `infra/aws/bootstrap`: `terraform plan -var budget_email=<your address>` (expect `1 to add, 0 to change, 0 to destroy`: one `aws_s3_bucket_lifecycle_configuration`), `terraform apply`, then delete the user and the key. Nothing depends on it; do it with any other bootstrap change. Also left as written proposals in DECISIONS (not built, they cannot be validated without Terraform here): narrowing `cloudfront:*` and the Guardrail rights, and putting the Ask API and shadow roles under the budget's deny-all action (those roles only exist while their switches are on, and the budget action needs existing role names).
  Update 2026-12-05 (owner saw the same console error, "Error 403 ... is not available for this account ... contact AWS Sales"): this is an account-level refusal by Bedrock, not our role or code, and no agent may work around it. Steps, in order, stop at the first that works:
  1. Test other models (2 minutes): AWS console, region Europe (Stockholm) eu-north-1, Amazon Bedrock, Playground (Chat), Select model. Try one Amazon Nova model (for example Nova Micro) and one Meta Llama model. Send "hello". Tell the agent the exact model names that answer and those that show a 403.
  2. If some model answers, the agent writes a new pre-registration for it (never an edit of `haiku-bedrock-r1` or `ergo-r1`), adds its price row from the current AWS pricing page, adds it to the role's model list, and runs the smoke.
  3. If every model shows the 403: Billing and Cost Management, Payment preferences: confirm a valid payment method, and Account: confirm the account is not still in verification. Then open an AWS Support case (Support Center, Create case, Account and billing or Service limit increase, service Amazon Bedrock) with this text: "Amazon Bedrock returns 403 'model is not available for this account' for anthropic.claude-haiku-5-5 and amazon.ergo-1.0 in eu-north-1 (account 555241810988). Please enable access to Amazon Bedrock foundation models for this account, or tell me what verification is missing." The case text contains the account number; do not paste more than that.
  Until one works, T465b stays blocked and nothing else depends on it.

- [x] H82 · OK for the paid round of the agent improvement loop (T498)
  What it is: one run of the workflow `agent-improve` (Actions, Run workflow, untick `dry_run`) that lets a model propose up to three new system prompts for the `agent` forecaster and tests them on frozen questions (`lab/prereg/agent-improve-r1.md`). Nothing live changes. Cost: about US$0.76 worst case, hard stop US$0.95; the lab has about US$1.07 left of its US$6.50 limit, so it fits without raising the limit.
  Steps: (1) Say in chat "run the improvement loop" (the agent then dispatches it with `dry_run=false`; this needs no CLAUDE.md approval line beyond your chat OK for one run, or add a standing line if you want future runs). (2) Optional: run it yourself in the Actions tab first with `dry_run` ticked to see the files; it costs nothing.
  **Owner answer (chat, 2026-12-05): approved.** The run needs `agent-improve.yml` on `main` (a new workflow cannot be dispatched before it is merged), so it starts after PR #102 is merged. Budget split agreed in the plan: this round with `max_usd=0.80`, the SQL arm with 0.15, together inside the US$1.07 left.
  **Done 2026-12-05 (run 47560009320, US$0.1767): no candidate passed the gate, test set not used.** If you want more rounds or a bigger sample, raise `BUDGET_LIMIT_USD` in `src/arena/lab/results.py` yourself (the agent will not) and tell the agent the new number.

- [ ] H83 · Label 30 claims (T502, about 10 minutes)
  The sheet is ready: `docs/project/claims_sheet.csv` (30 seeded claims from the live ledger snapshot of 2026-12-05). Fill the last column and send it back; the agent cannot label them for you (it would be inventing the answer, I5).
  `python -m arena --ledger-dir <ledger checkout> lab claims --sheet claims_sheet.csv` writes 30 seeded claims (the sentence, what the checker read from it, the stored value, the checker's verdict). Fill the last column `owner_label` with `correct` (the sentence says what the data says), `wrong` or `unclear` and give the file to the agent. The agent then reports the checker's precision (how many "contradicted" were really wrong) in a follow-up commit. Until then the card says the precision is unknown.

- [x] H84 · OK for the SQL analyst model arm (T503, optional, about US$0.05 to US$0.15)
  **Owner answer (chat, 2026-12-05): approved.** The workflow `sql-analyst.yml` and the hard `--max-usd 0.15` cap are built; the run starts after PR #102 is merged (workflows run from `main`).
  The offline harness is done. To get a real execution-accuracy number, say in chat "run the SQL analyst arm". The agent then adds a manual workflow that runs `arena lab sql-analyst --arm api` inside GitHub Actions (40 short questions, `ARENA_LLM_API_KEY`, inside the lab limit shared with T498) and records the cost in `docs/project/LAB_BUDGET.md`. The free local model is not offered yet: its backend forces the forecast JSON grammar and a SQL backend is not built.

- [ ] H85 · OK for the daily shadow plan (T511, optional)
  Not needed any more (2026-12-17): T511 was dropped with the scope freeze (T594). You can tick this item.
  What it is: a daily plan for an EV and a battery computed before the lock and scored after the auction, shown as "shadow, not part of the record". It adds a daily output outside the ledger. Say in chat "build the shadow plan" and the agent builds it behind a flag that stays off until you turn it on.

- [ ] H86 · Approve the "How it was built" wording in `README.md` (one sentence added: you reviewed and merged every pull request and approved every paid run). Change it if it is not exactly true for you.

- [ ] H87 · Do exercise O2: write `cheapest_hours` yourself (`docs/owner/defend.md`, last section). 20 minutes; then say in the README which function you wrote.

- [ ] H88 · Owner choices for the hiring pitch: (1) one contact e-mail address (the README and the privacy page show different ones); (2) fill `docs/owner/targets.md` if you want it (employers, with the pitch variant); (3) have a German speaker check any German summary before it is added; (4) edit `docs/owner/cv_bullets.md` (numbers are generated).

- [ ] H89 · Do the three Karpathy exercises (T519), optional, about 90 minutes in total
  - Files: `exercises/` (failing tests plus stubs, outside `make check`), guide `docs/owner/learning-path.md`. Run `pytest exercises -q` after you implement each stub; push to your own `claude/` branch or fork.
  - Optional later: a CI run of the capped search needs a standing approval line in CLAUDE.md for a new `autoresearch.yml` workflow (not built; the run was local). An LLM-proposer session (`program.md`) is yours to start; the agent never starts it.


- [ ] H90 · Fill the new recruiter facts (shown only when filled; nothing is invented)
  - File: `site_content/recruiter_facts.json`, keys `target_role`, `notice_period`, `locations` (for example "Bengaluru, Hyderabad, Berlin, Munich"), `work_authorisation` (per country, in your words). Also check the contact "city" text, which still names Germany only.
  - Then read `recruiters.html` on the site and `docs/owner/cv-ml-engineer-india.md`, `cv-ml-engineer-germany.md`; correct anything not exactly true.

- [ ] H91 · Settle three open questions before applying in Germany (the agent states no answer)
  - Whether a full-time job is allowed on your current residence permit and what changing it needs: read make-it-in-germany.com and ask the international office at your university.
  - Whether to pause or leave the M.Sc. for a full-time role.
  - German beyond A1: English-only limits you to international teams.

- [ ] H92 · Your own hands on the code (Part D of the plan)
  - Do `exercises/core/` (ledger chain, scoring, as-of gateway; `pytest exercises/core -q`), commit under your own name.
  - One feature alone, then ask the agent for a review: `--workers N` for `scripts/serve_load.py` with a new pre-registration (serve-load r2) (brief in `docs/owner/weekly-plan.md`).
  - Upstream: pick one of the three candidates in `docs/upstream/scores-candidate.md` and open the issue yourself (extends H40).
  - Fill the `[FILL IN]` parts of `docs/interview/star-stories-work.md` with real facts from Paytm Money and MAQ Software.

- [ ] H93 · Applications and referrals (extends H47, H42, H48, H16)
  - Apply to full-time ML / AI engineer and backend-ML roles, not working-student roles; log each in `docs/owner/applications.csv`.
  - Ten referral requests a week with `docs/owner/referral-kit.md`; review the counts after four and eight weeks.
  - Post the technical report once the read-out is in (`docs/report/`, after T545): a blog or arXiv on your account, and one LinkedIn post with the standings chart.

- [ ] H94 · Optional: run the load test on a GitHub runner after the merge
  - `gh workflow run serve-load.yml` (manual, no secret). Not covered by a standing approval line; say "run serve-load" in chat or start it yourself. The result is an artifact; the committed numbers are from the agent's container.

- [x] H95 · Hugging Face: say what may be published and approve it (opens Part 11; nothing starts before this)
  **Owner answer (chat, 2026-12-16):** licence CC BY 4.0 for the project's own record; the publish list as below; CoinGecko and Wikimedia values left out; both approval lines added to `CLAUDE.md` by the agent at the owner's instruction. The privacy sentence is still the owner's: the agent drafts one in T567 (after the Space is deployed) and marks it as a draft; the Hub links on the site stay off until `ARENA_HF_LINKS` is set (H96).
  - Decide the dataset licence (recommended: CC BY 4.0 for the project's own record; source data keeps its terms).
  - Confirm the publish list: record tables, the QLoRA adapter and its GGUF build, the own transformer, the fine-tuning set. Not the distilled student (H62).
  - Confirm that CoinGecko and Wikimedia values are left out of the copy (outcomes stay) until their terms are read.
  - Add these two lines to "Standing approvals from the repository owner" in `CLAUDE.md`, or tell the agent in chat to add them:
    > 10. Committing workflows in this repository that publish to the Hugging Face repositories under the namespace in the Actions variable `ARENA_HF_NAMESPACE`: the dataset built from the public ledger, the lab files listed in `hub/manifest.json`, and the Space app under `apps/hf_space/`. They sign in through Hugging Face Trusted Publishers (GitHub OIDC, no stored key). Also starting `hf-publish.yml` with `gh workflow run`, including real (not dry-run) runs.
    >
    > 11. Committing a workflow that passes the repository secret `ARENA_HF_INFERENCE_TOKEN` to router.huggingface.co to evaluate open-weights models, and starting `hf-open-eval.yml` with `gh workflow run`, inside the US$2 monthly Hugging Face credit with automatic recharge off.
  - Write one privacy sentence for the site: the Space is hosted by Hugging Face and reached only by clicking a link; Hugging Face's privacy policy applies there.

- [x] H96 · Create the Hugging Face repositories and connect them without a stored key (about 20 minutes)
  - Create, public and empty: datasets `forecast-arena` and `forecast-arena-sft`; models `forecast-arena-qwen2.5-1.5b-qlora`, `forecast-arena-qwen2.5-1.5b-qlora-gguf`, `forecast-arena-tsfm`; Space `forecast-arena` (SDK Gradio, hardware ZeroGPU).
  - In each one: Settings, Trusted Publishers, add GitHub Actions with repository `JASHD12/forecast-arena` (capitals, as GitHub reports the owner), branch `main`, workflow `hf-publish.yml`, Read-only unticked.
  - **And** in each one a **Custom OIDC** row: issuer `https://token.actions.githubusercontent.com`, claim `sub` = `repo:JASHD12@77898132/forecast-arena@1455059307:ref:refs/heads/main`. This repository's GitHub tokens carry the account and repository ids inside `sub`, and the GitHub Actions row alone was refused (`invalid_grant`, 2026-12-16); the Custom OIDC row is what lets the publish in.
  **Done 2026-12-16 (owner, in chat):** six repositories public, both rows in each, variable set, ZeroGPU chosen. First publishes the same day: dataset, fine-tuning set, three models.
  - Repository variable `ARENA_HF_NAMESPACE` = `Jash700`. Later, once you have seen the Space and the privacy sentence is in: `ARENA_HF_LINKS` = `1`.
  - Merge the pull request that carries Part 11 into `main` (workflows start only from `main`, and the Trusted Publisher rows name branch `main`). Then tick this item; the agent runs `hf-publish.yml` itself (approval 10): a dry run of each target first, then `dataset`, `sft`, `models`, `space` for real, each checked by `scripts/smoke_hub.py` or `scripts/smoke_space.py`.
  - In the Space's settings choose the hardware **ZeroGPU** (it cannot be set from the README). If 4-bit loading fails there, the Space shows the error; the agent then follows trap 5 of the brief.
  - Only if the agent asks (T563): run `python scripts/space_bench.py` once on your computer after `hf auth login`, and paste the result block back.

- [ ] H97 · Hugging Face credit runs (optional; US$0 beyond PRO)
  - 2026-12-17: the GPU serving arms (T566, third bullet) were dropped with the scope freeze (T594); the first two bullets (T565) still apply.
  - On the billing page confirm automatic recharge is off, so paid compute stops at a balance of US$0.
  - Create a fine-grained token with only "Make calls to Inference Providers" and add it as the Actions secret `ARENA_HF_INFERENCE_TOKEN`. Then say "run the open-weights arm" (T565, cap US$0.80).
  - GPU serving arms: run the commands the agent prints, one job per engine (T566; each job stops after 45 minutes; at most US$0.90 in total), and paste each result block back. This replaces the Colab run of H73. Not ready yet (2026-12-16): the commands do not exist yet; the agent writes them in T566 after reading each engine image's current documentation (tags, entrypoint, supported GPUs). Until then do only the first two bullets.

- [ ] H98 · Profile, collection and article (after the read-out T545; extends H93)
  - Profile: bio, interests, links to the site and GitHub; pin the Space. Collection "Forecast Arena" with the Space, both datasets and the models.
  - Publish the technical report as a Hugging Face blog article (a PRO feature) and link the dataset and the Space; use the same links in the LinkedIn post of H93 and in both CVs.
  - Optional: a DOI for the dataset (afterwards deleting, renaming or hiding it needs Hugging Face support, and your full name goes to DataCite). Optional: ask Hugging Face to allow-list the dataset as a benchmark.

- [ ] H99 · Optional: your own hands on the Space (extends H92)
  - Write one MCP tool yourself with its tests (for example a calibration table for one forecaster), commit it under your name, then ask the agent for a review.

- [ ] H100 · Fill `site_content/recruiter_facts.json` (role, locations, notice period, work authorisation, LinkedIn, CV link) and the "About me" text (extends H16, H90); optional photo. Nothing is shown until it is filled.
- [ ] H101 · Read and approve the first-person text on the About and role pages (`recruiters.html`, `for-*.html`).
- [ ] H102 · On GitHub (repository settings, only you can do this): About text "Live forecasting benchmark: baselines, ML and LLM agents scored daily on an append-only ledger"; website `https://jashd12.github.io/forecast-arena/`; topics `forecasting`, `llm-evaluation`, `mlops`, `machine-learning`, `python`, `github-actions`; pin the repository; upload `src/arena/site/static/og.png` as the social preview.
- [ ] H103 · When the draft PR shows screenshots, and again after the merge: open the About page on a phone and say what still reads badly.
- [ ] H104 · Switch on the Hugging Face links on the site (after the Space's GPU tab works, T562)
  - Read the draft Hugging Face section of the privacy page (`src/arena/site/templates/privacy.html`, shown only when the links are on) and change it if you want; it is the agent's draft, not your notice. Name Hugging Face, Inc. as a recipient in your own notice (`site_content/privacy.md`, H05).
  - Then set the repository variable `ARENA_HF_LINKS` = `1` (Settings, Secrets and variables, Actions, Variables). The next site build shows the links on the stack, data and privacy pages.
- [ ] H105 · Run the Space's one-time calibration, signed in (T562, brief trap 5)
  - 2026-12-16: you ran it once; every margin came back 0.0 because of a bug in the Space code (the model was passed into the GPU call), so the file was not committed. The Space now runs the recorded 4-bit runtime, which needs no calibration of its own: this item is only needed again if the agent switches the Space back to fp16.
  - Why: the 4-bit model fails inside ZeroGPU's GPU calls, so the Space runs the model in fp16, and fp16 needs Platt maps of its own, fitted on the 552 validation rows (never on test rows). A signed-out visitor has no GPU allowance, so only you can start it. It uses about two minutes of your daily ZeroGPU allowance (PRO: 40 minutes).
  - After the agent says the new Space version is running: sign in to Hugging Face, open https://huggingface.co/spaces/Jash700/forecast-arena, tab **Fine-tuned model on a GPU**, open **One-time calibration of this runtime (owner)**, click **Score the validation rows and fit the maps**, and wait (about one to three minutes).
  - Download the file `hf-space-calib-r1.json` it offers and attach it in the chat (or paste its contents). If it shows an error instead, copy the error and the container log (green **Running** badge, Logs, Container).


- [x] H106 · Run the pre-registered check hf-space-r1 on the Space, signed in (T563)
  - Done by the owner 2026-12-17 (run 23:49:43 to 23:49:58 UTC; file attached in the chat, committed as `evals/results/hf-space-r1.raw.json`). The file says the Space process had served 25 GPU calls before it, so the cold start was not measured (T563, DECISIONS 2026-12-17).
  - When: after the agent says the new Space version is running, and before anyone else uses the GPU tab (it must be the first GPU use after the deployment; the result records this).
  - Sign in to Hugging Face, open https://huggingface.co/spaces/Jash700/forecast-arena, tab **Fine-tuned model on a GPU**, open **Pre-registered check hf-space-r1 (owner)**, click **Run the 24 pre-registered rows** and wait (about one to two minutes; it uses that much of your daily ZeroGPU allowance, no money).
  - Download the file `hf-space-r1.raw.json` it offers and attach it in the chat. If it shows an error, paste it and the container log (green **Running** badge, Logs, Container). Do not run it twice: the first run is the one that counts.
## Part 14 · Focus (approved 2026-12-17; plan `docs/project/handoff/focus-2026-12-17.md`)

Do these first, in this order (revision 4 of the plan, 2026-12-17): H102; H106 (the Space check, which must be the first GPU use after the deployment) and H104; H88; H98 after the first read-out (post the read-out as a normal link); then H108 to H110 and H112 (H106 and H107 done 2026-12-17). H20 and H111 are optional.

- [x] H107 · Approve the scope freeze (T594); the retirement list moved to H112
  - Freeze approved by the owner in chat on 2026-12-17; T594 done. The second half of this item (the retirement list, T596) is now H112.
  - Read T594 in `docs/project/TASKS.md`: until the second read-out, no new forecasters, lab experiments, cloud services or site pages beyond Part 14; T487 (LiteRT-LM arm), T511 (daily shadow plan) and T566 (GPU arms on Hugging Face Jobs) are closed as not built.
- [ ] H108 · Derive and code a simple confidence sequence by hand, then write three sentences (T597)
  - In `exercises/`, derive and code a confidence sequence for the running mean of a bounded daily difference yourself (no agent code), with one test of your own.
  - Then write three plain sentences for the leaderboard page: what the sequence shows, why it stays valid when the board is read every day, and how it differs from the fixed 30-day read-out. Paste them in the chat or commit them; the agent shows them as written.
- [ ] H109 · A private repository for the owner notes (T600)
  - Create a private repository on your own account (for example `forecast-arena-notes`) and copy `docs/owner/`, `docs/interview/`, `docs/profile/` and your personal items in this file into it. Check the copy opens.
  - Tick this item. Only then does the agent remove those paths from the public tree (git history is not rewritten, so the old versions stay readable in history).
- [ ] H110 · Write the argument of the report "Do better forecasts lead to better decisions?" (T605)
  - After the second read-out: a few paragraphs in your own words over the numbers the page generates (own transformer against LightGBM, the electricity alert case, both read-outs, the rain-cover replay). The agent only assembles the numbers and the limits.
- [ ] H111 · Optional: a DOI for the dataset on the Hub (after the first read-out, T545a; revision 4 of the plan)
  - Decide whether to give the Hugging Face dataset `Jash700/forecast-arena` a DOI (the current steps are in Hugging Face's documentation on DOIs; read them first). A DOI fixes the repository's name for good: afterwards deleting, renaming or hiding the dataset needs Hugging Face support, and your full name goes to DataCite. Tell the agent your decision; it then adds the DOI to the dataset card's citation.
- [x] H112 · Approve the retirement list (T596; split from H107 on 2026-12-17)
  - Approved by the owner in chat on 2026-12-28: `llm_local_ft`, `agent_skills`, `agent_committee`, `agent_hybrid`, `agent_graph_skills` and `agent_hybrid_skills`, each after its 30-day live test (DECISIONS 2026-12-28).
  - After the first read-out the agent writes the list of experimental forecasters to retire (T596), each with the line from `src/arena/forecasters/catalog.py` that says why. Tick this item when you agree with the list, or write in the chat which forecaster stays and why. The list you approve is the live set after T596 (on 2026-12-17 the rule named six of the 16 forecasters that wrote forecasts that day).
- [ ] H114 · Try the four live features on a phone and read their texts (after pull request B of Part 15; T617, T626, T627)
  - Open the game, "Try to cheat the record" on the guide, an agent run on a question page and the threshold slider on an electricity question. Tell the agent what is unclear.
  - Read the short answers of Ask the Arena, the what-if texts and the "Try it in 90 seconds" links: they stand beside your name. Correct anything you would not say yourself, then tick this item.
- [ ] H115 · Decide on auto-reload for the Anthropic credit (T634)
  - The prepaid credit ran out during the morning run of 2026-12-24, and all AI forecasts of 25, 26 and 27 December are missing. You added credit on 2026-12-27; a test call worked at 23:00 UTC.
  - Without auto-reload this happens again when the credit is used up. At https://platform.claude.com/spending/billing, section "Credit balance", choose "Set up auto-reload" with a trigger and a target amount. If the balance is already under the trigger, you are charged at once. This is your money and your decision; the agent changes nothing there.
  - For the size: 14 to 23 December used about 859,000 input and 103,000 output tokens a day in the morning runs. At the list prices in `src/arena/llm/pricing.py` that is about US$0.14 a day, or US$4 a month (an estimate, without lab runs; the Billing page shows the real use).
- [ ] H116 · Decide whether a hypothesis needs a minimum number of questions (T654)
  - H3 ("Nobody beats the base rate on exchange-rate direction") shows "contradicted" only because of comparisons with 1 to 5 questions. None of the seven comparisons with 30 or more questions beats the base rate. The rule was fixed before the data and has no minimum, so the agent did not change it; the Findings page says it next to the status.
  - Choose: keep the rule as it is, or ask for a new, dated version of the rule with a minimum (for example 30 questions). The old status stays on record either way.

## Part 20 · Outside benchmark and model comparison (approved 2026-12-31)

- [x] H117 · Raise the monthly spend limit in the Claude Console from US$10 to US$100 (T662, T665; about 5 minutes, before 2 January)
  - Console, Settings, Limits. Usage paid by the included credit counts towards this limit, so the paid runs stop at US$10 without it, and the daily forecasts with them. US$100 is the ceiling for everything together (owner, 2026-12-31); the caps of all runs add up to it. Done 2026-12-31 (in chat); the expiry date is still open.
  - On the Billing page, read the expiry date under "Promotional credits" and tell the agent. Keep auto-reload off (H115). On 16 January set the limit back to US$10.
- [ ] H118 · Register at https://register.forecastbench.org/ (T662; about 15 minutes, today: a reply can take 24 hours)
  - Answered on 31 December: a project name needs its own domain and an email address on it. You chose the anonymous entry, so all three files carry the anonymous number and there is no rank.
  - Reply to the organisers that you want anonymous submissions from the 3 January round on. When the number and the folder come, upload a test file and tell the agent the **anonymous number**. The run needs it by 3 January, 17:00 UTC.
- [ ] H119 · Upload the three files on Sunday 3 January before 23:59 UTC (T663)
  - Actions, the `forecastbench` run of that day, artifact `forecastbench-upload`: unzip it and upload the files to the folder from H118 with their names unchanged. Then tick this item.
