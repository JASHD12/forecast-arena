# RUNBOOK.md - operating Forecast Arena

How the live system runs every day, and what to do when it does not.

## Daily operations

Everything runs on GitHub Actions from the `stable` branch (the last commit of `main`
that passed CI; `promote.yml` fast-forwards it after every green CI run). All ledger
writers share the concurrency group `arena-ledger`, so two jobs never push at once.

| Cron slots (UTC) | Workflow | What it does |
|---|---|---|
| hourly 00:15 to 08:15 | `morning.yml` | A `gate` job (python and git only, `scripts/gate_due.py morning`, same answer as `arena schedule due --job morning`) asks whether the batch is still unsealed and before the lock; only then does the run generate any missing questions, run every forecaster, snapshot the inputs, seal the batch, push the `ledger` branch, verify it, and rebuild and deploy the site. Later slots are no-ops. |
| 09:30 | (lock) | Every question of the day locks. A run after this writes nothing ("late run" in its manifest). |
| hourly 16:00 to 23:00 | `evening.yml` | Publishes tomorrow's questions (template v2) once, via the same gate. |
| 08:40, 09:00, 09:15 | `players.yml` | Writes the public players' forecasts shortly before the lock (needs H15). |
| every 3 hours at :30 | `resolve.yml` | Resolves whatever has become resolvable, records source revisions, seals finished days, verifies, rebuilds and deploys the site. |
| Sunday 02:00 | `weekly.yml` | Retrains models, promotes them only by the rule in `src/arena/ops/weekly.py`, writes a summary and drift metrics to the ledger. |
| 1st of the month 06:17 | `deps.yml` | Lists outdated dependency pins in the run summary. |

**GitHub starts scheduled runs late.** On this repository the 00:15 morning slot has
started between about 06:20 and 07:53 UTC, evening runs between 22:52 and 04:00, and
players runs between 17:31 and 19:37 (after the lock, so intake cannot work from the
cron alone). That is why the jobs are scheduled hourly behind a gate. The Status page shows
when scheduled jobs actually started. The fix that does not depend on GitHub's scheduler
is owner item H20 (an external scheduler that calls `workflow_dispatch`, see
`docs/project/HUMAN_TODO.md`). A dispatch is always "due", but a morning run after the seal
does nothing (`tests/unit/test_jobs.py::test_morning_writes_seals_and_is_idempotent`), so
extra dispatches are safe.

SMARD forecast timing (T222b): the morning and evening run summaries contain `smard-forecast` lines
(when SMARD rewrote its forecast chunk and whether tomorrow is covered). It is a measurement only.

Starting the official record (owner item H24): set the Actions variable `ARENA_OFFICIAL_START_NOT_BEFORE`
to the chosen date (it is read by the morning, evening and resolve workflows; default `2099-12-31`). The
start is the later of that date and the day after five clean days; `meta/official_start.json` is written once
and never changed. The ensemble (SPEC 8.6) needs no switch: it registers itself in the morning job once 60
questions answered by all five common-set members have resolved in the official record (Monday cutoff).

What to look at (a few minutes):

1. The site's **Home** page: today's batch is there, and "ledger verification" says PASS.
2. The **Status** page: latest runs `ok`; no growing count of voids or skips.
3. The repository's **Actions** tab: the last morning and resolve runs are green.
4. Open issues labelled `incident`. After every morning, resolve and real weekly run, the
   health checks (`arena health check`: batch sealed before lock, nothing overdue, sources
   fresh, LLM parse failures under 20%, AI provider calls working, ledger verify) run; a failed job or check opens one
   issue titled "Forecast Arena incident: a job or health check failed" (or comments on
   the open one), and the next healthy run closes it. The run summary shows the table.

Manual runs (standing approval 6): Actions tab > workflow > Run workflow, **from `main`**
(the `github-pages` environment only accepts deployments from `main`; a run started from
`stable` fails in its deploy job; scheduled runs are fine because they start on `main` and
check out `stable`'s code). Keep
`dry_run` ticked to test without writing anything; untick it only for a deliberate real
run (a real morning run after 09:30 UTC is refused by the job itself and writes nothing).

Checking the record yourself:

```bash
git clone --branch ledger --single-branch https://github.com/JASHD12/forecast-arena.git _ledger
```

```bash
.venv/bin/arena --ledger-dir _ledger ledger verify --git
```

## If something breaks

Never edit or rewrite the `ledger` branch, never force-push, never backdate a forecast
(AGENTS.md I1, I2). Fixes are code changes on `main` (which reach `stable` after CI) or
new correcting records.

| Symptom | Likely cause | What to do |
|---|---|---|
| Jobs fail within seconds, no steps run | Account billing lock or an Actions budget of $0 (seen on 2026-11-12) | github.com/settings/billing: fix the payment issue; raise the Actions budget above $0. Re-run. |
| No morning run by 08:00 UTC (GitHub skipped both schedules, seen on 2026-11-13) | GitHub drops scheduled runs under load | Start it by hand before 09:30 UTC: Actions > morning > Run workflow from `stable` (tested code; its Pages deploy step fails by design) or from `main` if `main` == `stable`. The site updates at the next resolve run. |
| Status page: "rehearsal: n clean day(s) in a row" stays low | A day had no successful morning run, a failed run, a failed health check, or is not sealed yet | The Status page lists the reason per day. Fix the cause; the streak restarts. The official record also waits for the not-before date (`ARENA_OFFICIAL_START_NOT_BEFORE`, default 2099-12-31 until the roadmap changes are live). |
| A morning run says "late run" | The scheduled run started after 09:30 UTC | Nothing to repair: the day has no forecasts and that is recorded. Check whether GitHub's schedule is delayed; the 05:30 and 07:00 runs exist for this. |
| Morning run fails in question generation for one domain | A source was down or returned malformed data | The other domains still run. Check the source with `make smoke-sources`. The run manifest on the ledger lists the warning. |
| Push to `ledger` rejected | Another job pushed first | The job pulls with rebase and retries up to five times; if it still fails, re-run the workflow (it is idempotent). |
| `ledger verify` fails | A sealed file changed or a forecast is after its lock | Stop: this is an integrity incident. Do not "fix" the ledger. Open an issue, compare with an older clone, and investigate the commit history. |
| Site not updated | The Pages deploy job failed | Re-run the workflow from `main`; Settings > Pages must have source "GitHub Actions". "Branch ... is not allowed to deploy to github-pages" means it was started from another branch. |
| `promote` fails ("not an ancestor") | `stable` diverged from `main` | Investigate; never force-push `stable`. |
| `llm_available` fails; AI forecasters show `error` with "credit balance is too low" | The prepaid Anthropic credit is used up (24 to 27 December 2026) | The owner buys credit at platform.claude.com/spending/billing (H115). Then run Actions > llm-smoke. The next batch works again; missed forecasts stay missing (I1). The incident closes after the first batch that works. |
| LLM forecasters show `budget_exhausted` | The daily caps were reached (1,500,000 tokens and 600 requests a day in `morning.yml`; normal use is about 960,000 tokens) | Expected behaviour (SPEC 9.4). Raise caps only deliberately, via Actions variables, and only with the owner's agreement on cost. |
| LLM forecasters show `model_missing` | No key or model configured | H04 in docs/project/HUMAN_TODO.md. |

## Hugging Face (dataset, models, Space)

`hf-publish.yml` publishes from `main` only, through Trusted Publishers (GitHub OIDC, no stored
key). The dataset republishes by itself after the jobs that change the ledger; the models and the
Space are published by hand: Actions > hf-publish > Run workflow, `target` = `models`, `sft` or
`space`, `dry_run` unticked. The site links to the Hub only when the variable `ARENA_HF_LINKS` is
`1` (H104).

| Symptom | Likely cause | What to do |
|---|---|---|
| Upload fails with `invalid_grant` | The repository's Trusted Publisher rows do not match this repository's OIDC subject | Each Hub repository needs the Custom OIDC row of H96 (claim `sub` with the numeric owner and repository ids). |
| Space upload refused: card metadata | `short_description` over 60 characters, or the YAML header does not parse | `tests/unit/test_hf_space.py` checks both; fix `apps/hf_space/README.md`. |
| Space `CONFIG_ERROR` | ZeroGPU accepts only torch 2.8.0 to 2.13.0 | Keep the torch pin of `apps/hf_space/requirements.txt` in that list (tested). |
| Space `BUILD_ERROR` | A pin clashes with what the Space build installs itself (`gradio`, `spaces`) | Do not pin those two; reproduce with `uv pip compile` on the build's install line (docs/SOURCES.md). |
| Space `RUNTIME_ERROR` at start-up | Something reached for the GPU outside a `@spaces.GPU` call | Load on the CPU at start-up; the container log (Space page, the Running badge, Container) shows the traceback; only the owner can open it. |
| GPU tab: `ZeroGPUQuotaExceeded` | Signed-out visitors get no GPU time | Expected; signed-in Hugging Face users get a daily allowance. The tab shows the error and no number. |
| GPU tab: `ZeroGPUTaskException` | An error inside the GPU call; Hugging Face hides its text from visitors | Read the traceback in the container log. |
| GPU tab: "the model returned all-zero logits" | The GPU call got a model without weights: a model passed into a `@spaces.GPU` function as an argument arrives in ZeroGPU's worker as zero-filled copies | Keep the model in module state (`_PAIR` in `apps/hf_space/app.py`) and pass only strings to GPU functions. |
| GPU tab: "No calibration for the fp16 runtime yet" | The Space runs fp16 and its own Platt maps are not recorded yet (brief trap 5) | The owner runs the one-time calibration in the GPU tab, signed in (H105); commit the downloaded record as `evals/results/hf-space-calib-r1.json` and its maps under `space_calibration` in `hub/manifest.json`; then run `hf-publish.yml` with target `space`. |

