# Handover: refresh the README and site for a hiring-manager reader (2026-12-04)

A plan for another agent to carry out. Nothing here has been built yet.

## Context
In the last few sessions the repository gained a lot of work that the README and the website do
not show yet:
- AWS / Amazon Bedrock (Ergo): Terraform, OIDC, a Lambda Ask API, the shadow runner (T460–T474,
  T470), explainer 18.
- The inference-engine simulator (T477, `evals/results/engine-sim-r1.json`, explainer 19).
- The backend-neutral serving harness `arena lab serve-bench` (vllm, sglang, llama.cpp, TensorRT-LLM,
  LiteRT-LM; T478) and its pre-registration `lab/prereg/serving-r2.md` (T479).
- The LiteRT-LM Qwen4-35B-A3B Colab arm (T487, runs pending owner item H75).
- Estimates two to seven days ahead (horizon-r1, T435).
- Reliability and CI work: install-free schedule gate, workflow-syntax test, pip cache, ECR
  lifecycle (T480–T483, T488).

A hiring manager gives the README about 60 seconds. Today it opens with a lot of dense,
number-heavy text. The new engineering work (cloud, inference engines, serving) is missing or
hidden in footnotes. The README also has a visible bug: the lab table shows `[None](None)` for the
committee row.

**Goal:** a sharper first screen, every new capability visible with a link to evidence, and no loss
of honesty. Start on a fresh branch from `main` after PR #99 is merged, and put everything in one
PR.

## Rules that limit this work (from AGENTS.md)
- **I5:** every number comes from code: `scripts/readme_sections.py`, the site builders, or the
  result files. Never type a number by hand.
- Keep these labels exactly:
  - "too early to tell", "backtest", "evaluation, not a live score";
  - "simulation, not a measurement" for engine-sim;
  - `not_runnable` / "pending owner run" for serving-r2 and LiteRT-LM. Never imply a Qwen4 or GPU
    number exists.
- **I7:** the base rate stays on every board.
- **S12:** the research / not-advice notice stays.
- No new dependency and no new service. Do not change scoring, templates or live forecasters.

## Work items (in order)

### 1. Fix what is broken or stale
- Fix the `[None](None)` row in the README lab table. `lab()` in `scripts/readme_sections.py`
  prints `r.card` without checking it, and one lab result (the committee) has no `card`. Either
  map it to its card (`docs/lab/agent-committee-r3.md`, check which result file it is) in the
  result loader, or render "-" when the card is missing. Add a test in
  `tests/unit/test_readme_sections.py` that fails on the literal `None`.
- The README screenshot `docs/img/home.png` is dated 2026-11-24. Regenerate it the way the
  existing screenshot step does (look in the Makefile or `scripts/` for it) and update the caption
  date from code if possible.
- The lab result loader (`arena/lab/results.py`) reads only files named `lab-*.json`, so the
  site's Lab page does not list `engine-sim-r1.json`. Decide whether to give it a lab card
  (`docs/lab/engine-sim-r1.md`). Do not rename the file to `lab-*` unless it matches the
  `LabResult` schema.

### 2. README first screen (above the `<details>` fold)
Keep the title, badges, standings chart and the generated `top` bullets. Then:
- Rewrite **"What I built"** (static text, about lines 20–25 of `README.md`) as six to seven
  bullets, each one line with one evidence link. Add:
  - **Cloud (AWS):** Terraform, GitHub OIDC with no stored keys, a Lambda Ask API on Amazon
    Bedrock with a US$10 monthly kill switch, a shadow runner that replays `ml` from a baked ledger
    copy. Links: `infra/aws/`, `docs/explainers/18-aws-bedrock.md`.
  - **LLM inference engineering:** a paged-KV / chunked-prefill / prefix-cache simulator, a serving
    harness over five engines, and a pre-registered benchmark. Links:
    `src/arena/lab/engine_sim.py`, `src/arena/llm/serving_backends.py`,
    `lab/prereg/serving-r2.md`, explainer 19.
  - Merge "CI/CD and operations" with the reliability work: a gate that installs nothing, a
    workflow-syntax test, an idempotent ledger.
- Add a one-line **"Engineering at a glance"** row of counts generated from code. Add a new marker
  pair `<!-- glance:start/end -->` and a `glance()` function in `scripts/readme_sections.py`
  (register it in `render()`). Show: tests (reuse the badge source `docs/badges/tests.json`),
  coverage, workflows (count `.github/workflows/*.yml`), lab experiments (count result files),
  explainers (count), and days live (from the standings data that `top_caption()` already uses).
- Update **"Where to look, by role"** (static table, about lines 79–85). Add rows for:
  - **Cloud / platform:** `infra/aws/`, explainer 18, `aws-plan.yml`.
  - **LLM inference / serving:** explainer 15 (vLLM), explainer 19, serving-r2 prereg, the
    LiteRT-LM Colab notebook `lab/notebooks/litertlm_qwen4_colab.ipynb`.

### 3. README body (below the fold)
- Generated `highlights()` in `scripts/readme_sections.py`: add a bullet for engine-sim. Read the
  numbers from `evals/results/engine-sim-r1.json`: hash-chain vs radix saved tokens and their
  percentage, labelled "simulation". Add a bullet for horizon-r1 from
  `evals/results/lab-horizon-r1.json`: met/not met per lead, labelled "backtest; site offers only
  met leads".
- `lab()` → add `serving-r2` (pending runs) and the LiteRT-LM arm to `PLANNED` in
  `arena/lab/results.py` with the state "pre-registered, runs pending". Do not add them as results.
- "How it works": add one short paragraph and one line in the architecture diagram for the AWS
  path (Ask API Lambda → Bedrock, guardrail, kill switch; shadow runner → S3), and say that the
  GitHub Actions path is still the system of record.
- Shorten the "Honest so far" table cell and the long lab paragraph in `lab()`. Move the retired
  and off lists to the Lab page and link to it. Target: the `<details>` body is 20–30% shorter with
  no claim lost.
- Update "Documentation" to list explainers 18 and 19, the handoff briefs and the code tour.
- The German section ("Auf Deutsch") gets one line on the AWS and inference work. Keep it short.

### 4. Website pages (`src/arena/site/templates/*.html`, builders in `src/arena/site/`)
- **`recruiters.html` / `recruiters.py`:**
  - Add role cards for "Cloud / platform" and "LLM inference", in the same structure as the
    existing `role_cards`.
  - Refresh "Five things worth 30 seconds" so that one item is the AWS stack and one is the
    inference lab; drop the weakest current item.
  - Keep `recruiters-ml.html` in step.
- **`stack.html`:**
  - New section "LLM inference and serving": engine-sim, the serving harness with its five
    backends, the vLLM result, serving-r2 pending, and the LiteRT-LM arm marked
    "pre-registered, pending owner run".
  - Expand the existing AWS mentions in "Infrastructure" into a short section: Terraform modules,
    OIDC, Lambda, Bedrock, kill switch, ECR lifecycle, shadow parity.
  - Update "What the postings ask for" with rows for these skills, from the existing skills data
    source (`readme_sections.skills()` reads the same data; find it).
- **`lab.html`:** show the engine-sim result (after item 1) and the planned serving-r2 / LiteRT-LM
  rows. These come from `PLANNED` automatically.
- **`llm-engineering.html`:**
  - Add a section "Inference: what the engine does with your tokens" linking explainer 19 and the
    engine-sim numbers. The numbers go through the page builder, not the template.
  - Update "What I would do next" to name the serving-r2 runs and the LiteRT-LM arm.
- **`about.html` / `de.html` / `methods.html`:**
  - About and German: one line each on the AWS and inference work.
  - Methods: add the horizon-r1 offer rule (estimates beyond the next day are offered only for met
    leads), if it is not already there.
- **`index.html` hero:** check that the hero still names the research question first. If space
  allows, add one "Built with" chip row (Python, LightGBM, Claude, LangGraph, Bedrock, Terraform,
  vLLM) linking to `stack.html`. Static text is fine here because it has no numbers.

### 5. Supporting docs
- `docs/CODE_TOUR.md`: add stops for `engine_sim.py`, `serving_backends.py`, `ops/shadow_run.py`,
  `infra/aws/` and `scripts/gate_due.py`.
- The case study PDF `docs/case-study.pdf`: if a generator exists (find it in `scripts/`), rebuild
  it with one AWS / inference paragraph. If it is hand-made, add an item to `HUMAN_TODO`.
- `docs/interview/` numbers and the model cards: regenerate (`scripts/interview_numbers.py`,
  `scripts/model_cards.py`).
- Profile README (`scripts/profile_readme.py`): regenerate. If it lists skills, add AWS and
  inference.

## Files to change (main ones)
- `scripts/readme_sections.py`: `lab()` card guard, new `glance()`, new highlight bullets,
  `render()` registration.
- `src/arena/lab/results.py`: `PLANNED` entries, and the engine-sim card decision.
- `README.md`: only the static parts. Generated blocks are rewritten by the script.
- `src/arena/site/recruiters.py`, `src/arena/site/llm_engineering.py`, and the templates
  `recruiters.html`, `stack.html`, `llm-engineering.html`, `about.html`, `de.html`, `index.html`.
- Tests: `tests/unit/test_readme_sections.py`, `test_recruiters.py`, `test_site_pages.py`,
  `test_lab_results.py`, `test_profile_readme.py`.
- `docs/CODE_TOUR.md`, `docs/lab/engine-sim-r1.md` (new, if item 1 chooses a card).

## Verification
1. Run `python scripts/readme_sections.py` (or its make target), then check that
   `tests/unit/test_readme_sections.py` passes and that a second run leaves `git diff` empty
   (idempotent).
2. Run `grep -n "None" README.md` and check that no link target is `None`.
3. Run `make check` (lint, unit tests with `--cov-fail-under=87`, e2e). Read the summary line.
4. Run `make site-e2e`. The link check must pass, including the new `stack` and recruiter links.
   Then run `make a11y` if Node is available.
5. Take screenshots at a 1280 px width and at phone width of `index`, `recruiters`, `stack`, `lab`
   and `llm-engineering`. Check that the new sections render, nothing overflows, and the
   not-advice notice is present.
6. Honesty review: search the diff for every new number and trace each one to a result file or
   builder function. Check that the LiteRT-LM and serving-r2 text says "pending" everywhere.
7. Push to one branch and one PR. The PR description lists the before/after README first screen
   (line count above the fold) and the checks run. Never merge.
