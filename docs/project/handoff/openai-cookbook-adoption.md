# HANDOVER: OpenAI Cookbook techniques with hiring impact (2026-12-05)

Standalone brief for another agent (written 2026-12-05). Start by reading `AGENTS.md`, `CLAUDE.md` and `docs/project/PROGRESS.md`.

## Context
The owner wants techniques from the OpenAI Cookbook (https://developers.openai.com/cookbook, index `llms.txt` read 2026-12-05,
61 entries) that make the strongest impression in AI/ML/data-science working-student hiring, built into Forecast Arena.
Survey result: many cookbook themes are ALREADY built here and must not be duplicated:
- agent memory (`agent_memory`), skills (`agent_skills`), multi-agent committee, the improvement loop (T497), prompt optimisation
  (`lab/prompt_opt.py`), LLM-as-judge (`lab/judge.py`), numeric grounding (`lab/grounding.py`), red team (`lab/redteam.py`), vision arms,
  open-model fine-tuning (QLoRA, `lab/finetune/`), Bedrock, LangSmith export, cost routing (`lab/routing.py`), budget guard
  (`arena.llm.budget`).
Gaps that a hiring manager notices and that nothing here covers yet (checked by grep): a cost-quality Pareto analysis, clustering of agent
failures, layered tool evals, claim-level evidence checks, a read-only text-to-SQL analyst with an execution-accuracy eval, and a
USD-denominated per-run spending controller. These six items are the plan.

## Rules for the executing agent (from AGENTS.md / CLAUDE.md; break none)
- Read `AGENTS.md`, `CLAUDE.md`, `docs/project/PROGRESS.md` first. Fresh `claude/` branch from `main`, one PR, never merge, never push `main`.
- Task ids start after the highest in `docs/project/TASKS.md` (T498 at writing). One commit per task `T###: summary`.
- Evaluation only: nothing changes a live forecaster, prompt or score (I4, I8). Every number shown is computed by code from committed files (I5).
- Pre-register any experiment with a decision rule in `lab/prereg/` before its first run.
- Zero spend by default. Paid calls only in GitHub Actions, under the lab limit (`BUDGET_LIMIT_USD` = 6.50, about US$1.07 left and shared with
  T498), and only after the owner's OK in chat. Never raise the limit. Tests use `FakeLLM`.
- No visitor input anywhere (no data-protection review): everything runs offline, from the CLI or in a manual workflow.
- No new dependency without a DECISIONS line. Prefer stdlib, numpy, scikit-learn, DuckDB and fastembed, which are already pinned (verify in
  `requirements/*.txt` before use).
- Cite each cookbook page in `docs/SOURCES.md` with the read date. Read the page itself before building; do not copy APIs from it (we use our own
  `LLMClient`, not the OpenAI SDK).
- `make check` green before each push. Explainer at the end (AGENTS 8) with ten interview questions.

## Items (priority order: hiring impact per hour, zero spend first)

### 1. Cost-quality Pareto frontier (cookbook: "Optimizing Customer Support Agents for Cost and Quality"). Zero spend.
- What: from the committed lab and eval results (`evals/results/lab-*.json`, `eval-*.json`; cost, tokens, Brier, answered share per arm) and
  the live ledger's LLM spans (cost per forecaster, `src/arena/site/llm_obs.py`), compute every forecaster/arm as a point (cost per 1,000 answers,
  Brier on the shared questions, latency where recorded) and the Pareto-efficient set. Compare only points measured on the same question set
  (group by golden sha256; live points separate from evaluation points, I4).
- Pieces: `src/arena/lab/pareto.py` (pure functions, tests with constructed points, including ties and dominated points), `arena lab pareto`,
  a section with an SVG scatter drawn by code on the Lab page (reuse the existing SVG helpers in `src/arena/site/`), card `docs/lab/pareto.md`.
- Done when: tests pass, the chart renders in `make site-e2e`, every point traces to a file.

### 2. Failure-pattern clustering of agent traces ("Macro Evals for Agentic Systems"). Zero spend (optional naming step paid).
- What: the morning job stores compact agent traces (`agent_traces/` in the ledger; `AgentForecaster.trace_lines`) and every forecast is scored.
  Build per-question feature vectors by code (tool sequence, errors, calls used, parse/repair, distance from the base rate, Brier, confident miss,
  domain/template) plus an embedding of the rationale (fastembed, already used by `arena.agent.retrieval`; check). Cluster (scikit-learn
  agglomerative or k-means, seeded, k chosen by silhouette) and report each cluster: size, mean Brier, share of all Brier loss, typical
  traces (ids only), defining features. Optional and gated: one LLM call per cluster to write a short name, paid, owner OK.
- Pieces: `src/arena/lab/macro_evals.py`, `arena lab macro-evals`, result `evals/results/lab-macro-evals-r1.json` (`LabResult`), card,
  Lab page table. Pre-register the method (features, k range, seed) in `lab/prereg/macro-evals-r1.md` before the first run on the ledger.
- Done when: deterministic output for a fixed seed (test), clusters sum to all scored agent forecasts, "share of Brier loss" adds to 1.

### 3. Layered tool evals for the agent ("Harness-aware evaluation of plugins"). Zero spend.
- What: three layers for every agent tool in `src/arena/agent/tools.py` (`TOOL_SPECS`, `ToolBox`):
  (a) direct tool tests on recorded as-of contexts from the golden sets (correct values, as-of filter, errors on bad arguments, result size limit);
  (b) a controlled model loop: scripted `FakeLLM` sequences drive `AgentForecaster` through tool limits, the final-answer prompt, repair and
  injection-looking tool output (assert the harness, not the model, enforces each rule);
  (c) trace assertions on the stored live traces (every call within limits, no tool after the limit, sources present).
  Produce a "tool reliability" table (per tool: calls, error rate in live traces, tests per layer).
- Pieces: `tests/unit/test_tool_evals_*.py`, `src/arena/lab/tool_evals.py` (layer c over the ledger), `arena lab tool-evals`, a section on
  the Lab or agent page. No prereg needed (no decision rule), but say so in the card.
- Done when: each tool has at least one test in each layer a and b; layer c runs on the e2e ledger in `make check`.

### 4. Claim-level evidence checks ("AML analysis with the Agents SDK", "prior authorization review assistant"). Zero spend.
- What: extend the numeric grounding of `src/arena/lab/grounding.py` from "is the number in the prompt" to "is the claim true": parse
  claims of the form (series, comparison, value, time) from rationales and `key_factors` of stored forecasts with a small deterministic grammar,
  verify each against the as-of context the forecaster had, and label `supported`, `contradicted`, `unverifiable`. Report per forecaster the
  contradiction rate and whether contradicted forecasts score worse (paired, day-block interval). Human review gate = a review sheet export
  (like `arena lab judge-sheet`) for the owner to label 30 claims; until labelled, the parser's precision is shown as unknown.
- Pieces: `src/arena/lab/claims.py`, `arena lab claims`, prereg `lab/prereg/claims-r1.md` (grammar, labels, hypothesis), result, card.
- Done when: tests with hand-written rationales for every label, result built from the ledger, no claim text published beyond what is already
  public in the ledger.

### 5. Read-only data analyst over the ledger ("Build a data analyst with the Agents API"). Small spend or free with the local model.
- What: an offline, CLI-only analyst that answers questions about the public record ("which forecaster had the best Brier on weather in
  November?") by writing DuckDB SQL over the analytics tables (`src/arena/analytics/sql.py`). Safety by code: parse and allow only one SELECT
  over allow-listed tables and columns, row and time limits, read-only connection. "Saved corrections" = a reviewed file of
  question-to-SQL examples used as few-shot context. Eval: a golden set of about 40 questions with reference SQL, scored by execution accuracy
  (same result set) on the e2e ledger; arms: local GGUF model (free) and, with owner OK, the configured API model.
- Pieces: `src/arena/lab/sql_analyst.py` (guard, prompt, runner), prompt `sql_analyst_v1.md`, `evals/golden/sql-analyst-v1.jsonl`,
  `arena lab sql-analyst --eval`, prereg `lab/prereg/sql-analyst-r1.md`, result, card. Not on the site as an input box (rule: no visitor input).
- Done when: the guard rejects every write, DDL, multi-statement, file and network function in a test list; the eval runs offline with `FakeLLM`.

### 6. USD per-run spending controller ("Build a per-run spending controller"). Zero spend.
- What: `arena.llm.budget` caps tokens and requests; add a USD layer: before each request reserve the worst-case cost (input tokens estimate +
  `max_tokens` output at the price row in `src/arena/site/llm_obs.py`), settle to the reported usage after, refuse when the reservation would pass
  the run's cap. Use it in eval runs (`EvalCaps`) and the improvement loop (`--max-usd` becomes hard inside a run, not only between runs).
  Unknown price = refuse paid calls (never guess, I6).
- Pieces: `src/arena/llm/spend.py`, wiring in `src/arena/evals/run.py` and `src/arena/lab/improve_loop.py`, tests (reservation, settle,
  refusal, unknown price, local model free). Live forecasters unchanged unless a new flag is added (default off).
- Done when: tests pass and outputs of existing evals are unchanged with no cap given.

### 7. Page and docs (last)
- Lab page sections for items 1 to 5, an "Evaluation engineering" role card and stack rows (`src/arena/site/recruiters.py`, `stack.html`), a README
  highlight via `scripts/readme_sections.py`, explainer `docs/explainers/22-evaluation-engineering.md` (ten questions), CODE_TOUR stop, TASKS,
  PROGRESS, DECISIONS (why these six, what was rejected).

## Not recommended (record under Proposals in DECISIONS)
- Voice/realtime, Codex/workspace agents, sandboxes, Sign in with ChatGPT, SharePoint/admin pages: unrelated to forecasting.
- Promptfoo migration and the OpenAI Agents SDK: new dependencies for work the existing harness does.
- gpt-oss fine-tuning: GPU cost; the QLoRA path already shows fine-tuning.
- Temporal knowledge graphs: large build; the as-of gateway already solves time correctness.
- Provider Usage/Cost API reconciliation: needs an admin API key (owner item only, S2/S3); propose it, do not build.

## Owner items to add to HUMAN_TODO
- OK in chat for any paid run (item 2 naming, item 5 API arm), each with its estimate, shared with T498's budget.
- 30 claim labels for item 4 (sheet produced by the agent).

## Verification
`make check` (lint, mypy, unit tests with the coverage floor, offline e2e), `make site-e2e` (links, a11y), CI green on the PR, a grep of the diff
for numbers (each traces to a result file), every prereg committed before its first run, no visitor-facing input added.

