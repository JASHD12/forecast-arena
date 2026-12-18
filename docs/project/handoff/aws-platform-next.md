# Handover: AWS features with real engineering value at minimum cost (2026-12-04)

A plan for another agent to carry out. Nothing here is built yet. Work on the open PR branch
(`claude/ergo-h76-1796415164748`, PR #100) or a fresh `claude/` branch after it merges. One PR. Never merge.

## Context
The AWS path today: Terraform (main + bootstrap), keyless GitHub OIDC, a US$10 monthly cap with a
deny-all budget action, an opt-in Ask API (Lambda + HTTP API + Bedrock, **kept off by the owner**),
a shadow runner (Lambda container, EventBridge Scheduler), a site mirror (S3 + CloudFront), a
freshness watchdog Lambda (T490), a guardrail version (T483), and the generated `aws.html` page (T489).

The owner wants more AWS work that (a) adds real features, (b) reads well to a hiring manager
(training and serving our own models, MLOps, data engineering), (c) costs very little, and
(d) needs **no EU/German data-protection review**.

**Rule (d) in practice:** every item below processes only the project's own public data (ledger,
questions, public source data). Nothing takes visitor input, sets cookies, or logs visitor data.
Do not build anything visitor-facing that sends typed input anywhere. That keeps the Ask API off.

## Hard limits (from AGENTS.md, CLAUDE.md)
- **Integrity:**
  - I3, I4, I8: everything here is shadow or evaluation only. Nothing writes to the ledger or
    changes a live forecaster.
  - Results carry "evaluation, not a live score" or "shadow".
  - Pre-register every experiment in `lab/prereg/` **before** any run.
- **I5:** every number on the site or README comes from a committed result file by code.
- **Cost:**
  - Everything must stay inside the existing US$10 monthly cap, including Bedrock.
  - Each item states its expected cost, read from the **current AWS pricing page**, with the date
    noted in `docs/SOURCES.md`. Never write a price from memory.
  - Every new switch defaults to `false`.
  - Paid runs need the owner's explicit OK in chat (standing approval 8 covers only `aws-apply.yml`
    and `ergo-eval.yml`). New workflows need a CLAUDE.md approval line written by the owner: add a
    HUMAN_TODO item.
- **Bootstrap rights:** new services need rights in `infra/aws/bootstrap/main.tf`, which only the
  owner applies (with H77).
  - Batch all rights into **one** bootstrap change and **one** HUMAN_TODO item, scoped to the
    `${var.name_prefix}-*` names.
  - Update `test_bedrock_role_lists_exactly_the_registered_models`-style tests if relevant.
- **Tooling:**
  - Terraform is not installed locally. CI job `terraform` (fmt and validate) is the check, so
    match the existing alignment style exactly.
  - No new Python dependency without a DECISIONS line. Lambdas use only the standard library plus
    boto3 from the runtime, or a container image.
  - Look up the current major version of every GitHub Action before using it (AGENTS 7).

## Step 0: fix the two local `make check` failures on PR #100 first
The local `make check` run (started before the last commits) failed two tests:
- `tests/unit/test_readme_sections.py::test_readme_generated_sections_are_current`
  - Likely cause: the README "glance" counts, because new workflows (`serve-bench.yml`) and
    test files were added.
  - Fix: run `python scripts/readme_sections.py` and commit the regenerated README.
- `tests/unit/test_recruiter_cards.py::test_the_site_has_the_case_study_german_cards_and_the_skills_table_on_the_stack_page`
  - Likely cause: the AWS line in `src/arena/site/templates/stack.html` that T489 changed (it now
    has a link to `aws.html` inside the `<strong>` label).
  - Fix: read the test and adjust the template or the test, without weakening the check.
- Then rerun `make check` and confirm CI `check` is green on the PR head.

## Items (in priority order; each is its own task id, T491+)

### 1. Train our own model on AWS: monthly `ml` retrain on Fargate Spot (shadow MLOps). Highest impact.
- **What:**
  - An ECS Fargate **Spot** task (arm64) retrains the LightGBM power model (`ml_power_lgbm`) from
    a baked or S3 copy of the public ledger data.
  - It writes the model and its metrics to a versioned S3 "model registry" prefix
    (`models/ml_power/<date>/model.txt`, `metrics.json`, `card.md`).
  - It never promotes anything live. A promote-or-keep comparison against the committed live model
    runs on a held-out window and is recorded only.
- **Reuse:**
  - The shadow image (`shadow-image.yml`, `infra/aws/shadow.tf`).
  - The existing train/eval code in `src/arena/forecasters/ml_power_lgbm.py`.
  - The promote-or-keep logic of `src/arena/lab/own_*` / T442 (find it).
  - The ECS cluster resources in `main.tf`.
- **Pieces:**
  - `src/arena/lab/aws_retrain.py` (train, evaluate, write registry entry; fake-S3 tests).
  - The `arena lab aws-retrain` CLI.
  - `infra/aws/retrain.tf` (task definition with `FARGATE_SPOT` capacity provider, arm64, a role
    limited to `models/*`, a monthly EventBridge Scheduler entry, `enable_retrain = false`).
  - The `aws-apply.yml` input.
  - Pre-registration `lab/prereg/aws-retrain-r1.md` (metric: Brier on a held-out window, parity
    with a local run on the same data within 1e-6 for a fixed seed, run time, cost per run).
- **Done when:**
  - The unit tests pass.
  - A local run of the same command produces a byte-identical model for a fixed seed (the parity
    test).
  - CI `terraform` is green.
  - The cost per run is computed from the pricing page.

### 2. Serve our own LLM serverless: llama.cpp in a Lambda container (Graviton) vs Bedrock Haiku. High impact.
- **What:**
  - An evaluation arm, not a site feature. The live open model (Qwen2.5-1.5B Q4_K_M GGUF, pinned
    in `arena.llm.local`) runs inside an arm64 Lambda container image with llama.cpp.
  - It is invoked only by a manual workflow on the 24 golden questions (`evals/golden/power-2026-11a.jsonl`).
  - Report cold start, latency, parse rate, Brier (descriptive) and **cost per 1,000 answers**, next
    to Bedrock Haiku (`haiku-bedrock-r1`) and the GitHub-runner llama.cpp result (`serving-r2`).
- **Reuse:**
  - The `llamacpp` backend in `src/arena/llm/serving_backends.py`.
  - `arena lab serve-bench` result format (`src/arena/lab/serve_bench.py`).
  - The shadow ECR pattern.
- **Pieces:**
  - `apps/llm_lambda/` (Dockerfile using the official Lambda Python base image for arm64, a
    llama-cpp-python wheel pinned as in `requirements/local.txt`, model baked in or loaded from S3).
  - `infra/aws/llm_lambda.tf` (`enable_llm_lambda = false`, memory sized from the docs, reserved
    concurrency 1, no Function URL, invoked only by the workflow role).
  - Workflow `llm-lambda-bench.yml` (manual, OIDC).
  - Pre-registration arm `lab/prereg/serverless-llm-r1.md`.
- **Check first:** the current Lambda limits (image size, memory, /tmp, timeout) and arm64 support
  on the official pages. If the model does not fit, record `not_runnable` with the reason (I5).

### 3. Ledger data lake: Parquet on S3, Glue catalog, Athena. Medium impact, pennies.
- **What:**
  - A daily step in the existing mirror or apply path writes the public ledger tables to S3 as
    Parquet (partitioned by `batch_date`).
  - A Glue table definition is written in Terraform (`aws_glue_catalog_table`, no crawler).
  - Saved Athena named queries reproduce three site numbers (for example the leaderboard Brier per
    forecaster).
  - A test proves that the Athena SQL and the local DuckDB SQL give the same result on the e2e
    ledger. Run the SQL through DuckDB locally; Athena is Trino-compatible, so keep to the shared
    subset.
- **Reuse:** `src/arena/analytics/sql.py`, the Parquet export behind `data.html`.
- **Pieces:**
  - `infra/aws/lake.tf` (Glue database and tables, Athena workgroup with a **bytes-scanned limit**
    and a results bucket with 7-day expiry, `enable_lake = false`).
  - `arena export lake` (Parquet layout).
  - The SQL files in `analytics/athena/`.
  - The parity test.

### 4. Pipeline orchestration with Step Functions: the shadow day as a state machine. Medium impact.
- **What:**
  - Replace the single shadow Lambda trigger with a Standard state machine: fetch → forecast
    (shadow) → parity check against the sealed ledger (`arena ops shadow-parity`) → write a
    summary.
  - It has retries, a catch on each step, and a failure path that sets a CloudWatch metric.
  - Commit the ASL definition as JSON with a unit test that validates its structure, and render it
    as an SVG on `aws.html` (generated, not hand-drawn).
- **Cost:** within the Step Functions free tier. Check the current transition price and free tier.
- **Pieces:** `infra/aws/pipeline.tf` (`enable_pipeline = false`), `infra/aws/state_machine.asl.json`,
  the tests, and the `aws.html` diagram.

### 5. Real AWS cost on the site, from the Cost Explorer API. Small and very credible.
- **What:**
  - A monthly manual workflow `aws-cost.yml` (OIDC, read-only role, `ce:GetCostAndUsage`) writes
    `evals/results/aws-cost-<YYYY-MM>.json` (cost per service, cap, share of the cap).
  - It commits on a branch for the owner to merge.
  - `aws.html` and `docs/AWS_COSTS.md` show the numbers from that file (I5).
- **Cost:** check the Cost Explorer API price per request (it is not free).

### 6. Page and docs (do this last, after the items you built)
- Extend `aws.html` (`src/arena/site/aws_page.py`):
  - an architecture diagram generated from the Terraform inventory (data, not a typed figure);
  - one card per item above with its state (built and off, run, result);
  - links to the result files.
- Add a "Cloud / platform" role card and stack rows (`src/arena/site/recruiters.py`, `stack.html`).
- Add a README highlight bullet generated in `scripts/readme_sections.py`.
- Update explainer `docs/explainers/18-aws-bedrock.md`. Rename it, or add `20-aws-platform.md`
  with the ten interview questions (AGENTS 8).
- Update `docs/CODE_TOUR.md` stops.

## Not recommended (record under "Proposals" in DECISIONS, do not build)
- **SageMaker training or endpoints:** a GPU quota is often 0 on new accounts, and an endpoint
  costs money every hour. Proposal only, with the price and quota steps for the owner.
- **Anything visitor-facing that sends visitor input:** this breaks rule (d).
- **A NAT gateway, a load balancer, or always-on instances:** these break the cap.

## Owner items to add to HUMAN_TODO (one each, copy-pasteable)
- **Bootstrap re-apply with the new rights:** ECS Spot, ECR, Glue, Athena, Step Functions, Cost
  Explorer read. This can be the same apply as H77.
- **CLAUDE.md standing-approval lines:** for the new manual workflows (`llm-lambda-bench.yml`,
  `aws-cost.yml`, the retrain dispatch), or one approval per run.
- **H70 (mirror variables):** needed by items 3 and 4 if they read from the site bucket.

## Verification
1. `make check` (lint, unit tests with `--cov-fail-under=87`, offline e2e). Read the summary line.
2. CI on the PR: `terraform` (fmt and validate), `plan`, `check`, `cloud` all green.
3. Parity tests:
   - item 1: model bytes identical to a local run;
   - item 3: DuckDB and Athena SQL agree;
   - item 4: the ASL structure test.
4. `make site-e2e`: the link check passes and `aws.html` renders the new cards and diagram.
5. A grep of the diff for new numbers: each one traces to a result file or a pricing page dated in
   `docs/SOURCES.md`.
6. Every new Terraform switch defaults to `false`, and `aws-plan` shows no resources created with
   the defaults.
7. The PR description lists each item, its expected monthly cost with its source, and the owner
   steps still needed.
