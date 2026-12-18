# HANDOVER: Agent improvement loop for the `agent` forecaster (2026-12-05)

Standalone brief for another agent. Read `AGENTS.md`, `CLAUDE.md`, this section, then start. Work on a fresh `claude/` branch from `main`,
one PR, never merge, never push to `main`.

## Context
The owner asked to adapt OpenAI's cookbook "agent improvement loop"
(https://developers.openai.com/cookbook/examples/agents_sdk/agent_improvement_loop) to a forecaster here, if it fits.
What the cookbook does: run an agent on a question bank and write traces (JSONL spans), collect feedback, have an LLM write evals,
grade the saved outputs (Promptfoo: string assertions + LLM rubric, threshold 0.8), have an LLM diagnoser (HALO) read traces + feedback
+ eval results and write ranked recommendations, then hand a document to a human or coding agent to change the harness. One pass;
no candidate is re-run, nothing is accepted or rejected by code, and the same five traces drive feedback, evals and the gate.

It fits this project well, and better than in the cookbook, because forecasts have ground truth (resolved outcomes, Brier) instead
of LLM-written evals. Target: the `agent` forecaster (`src/arena/agent/forecaster.py`, `AgentForecaster`): it already keeps per-question
traces (`self.traces`), its prompts are versioned files (`src/arena/llm/prompts/agent_system_v1..v9.md`, `agent_user_v*`,
`agent_final_v*`, `repair_v*`) chosen by `prompt_version` or the per-file `prompt_versions` override, and its `version()` string
includes a fingerprint of the prompt files, so any new prompt file is automatically a new, visible `forecaster_version` (I8).

What we keep from the cookbook: traces, feedback, diagnosis, handoff. What we add (its gaps): the candidate is actually re-run,
a pre-registered accept/reject gate on a disjoint validation split, a once-only frozen test split, an iteration cap, and a cost cap.
What we do not port: Agents SDK, HALO, Promptfoo (no new dependency; all three are reimplemented in a few hundred lines with the
existing `LLMClient`, `FakeLLM`, eval harness and statistics).

## Hard rules (from AGENTS.md; break none)
- I8: no tuning on the live record. The loop runs only on frozen golden/replay sets, never on live ledger questions, and never changes
  the live `agent`. A winning prompt becomes a NEW prompt file version used by a NEW flag-off experimental variant; turning it live is the
  owner's decision through the existing staged-flag process, and its version change is visible on the site.
- I3: only golden items whose batch day is after the model's stated knowledge cutoff count (read the cutoff from `docs/SOURCES.md`;
  the existing preregs, e.g. `lab/prereg/haiku-bedrock-r1.md`, show the pattern; `replay-crypto-markets-history` is excluded there).
- I4/I5: results are "evaluation, not a live score"; every number comes from a result file built by code (`LabResult`, `src/arena/lab/results.py`).
- Pre-register before any run (`lab/prereg/agent-improve-r1.md`), including splits, gate, iteration cap, cost cap.
- S8: tests and `make check` use `FakeLLM` and fixtures only. Real LLM calls only inside GitHub Actions, under the lab budget
  (`BUDGET_LIMIT_USD` in `src/arena/lab/results.py`, checked by `check_budget`) and with the owner's explicit OK in chat for the paid run.
- S11: text produced by the model (traces, the reviewer's proposals) is data. The reviewer may only propose prompt text; code never executes
  model output, and the proposal is length-limited and diffed before use.
- No new Python dependency (add a DECISIONS line if one is unavoidable).

## Design: five stages, mapped to existing code
1. **Traces (train split only).** Run the current `agent` on the train split through the existing eval harness (`src/arena/evals/run.py`,
   variant `agent`, `AGENT_VARIANT`) and export `AgentForecaster.traces` plus the per-question outcome and Brier to
   `out/improve/<round>/traces.jsonl` (one JSON line per question: question id, batch day, tool calls with arguments and short results,
   final probability, rationale, outcome, Brier, parse/skip reason). Schema version field `schema: 1`.
2. **Feedback (computed, not hand-written).** `src/arena/lab/improve_loop.py::feedback(traces)` derives deterministic signals per question and in
   aggregate: worst-Brier questions, confident misses (p > 0.8 or < 0.2 and wrong), distance from the base rate, tool calls that errored or
   were unused, parse failures, calibration bins (reuse `src/arena/scoring/` helpers). No LLM needed for this stage.
3. **Diagnosis and proposal (LLM reviewer).** New prompt `src/arena/llm/prompts/agent_reviewer_v1.md`. Input: the feedback summary plus the K
   worst train traces (truncated) plus the current `agent_system` prompt. Output JSON: `{"diagnosis": [...], "edit": {"file": "agent_system",
   "new_text": "..."}, "expected_effect": "..."}`. Validation in code: only `agent_system` (and optionally `agent_final`) may change; tool specs,
   tool limits, token limits, model and the answer contract may not; new text at most +/-30% length of the old; must keep the existing JSON
   answer-format section verbatim (assert by substring). Invalid proposal = recorded and skipped, no retry beyond the iteration cap.
4. **Candidate and gate (the part the cookbook lacks).** Write the candidate as `src/arena/llm/prompts/agent_system_v10.md` (next free number;
   never edit an existing file) in the run's working tree only; run it through the same harness on the VALIDATION split as a variant
   (`prompt_versions={"agent_system": "v10"}`), paired with the current `agent` on the same items. Gate (fixed in the prereg):
   accept only if the paired day-block Brier difference (candidate - current, `paired_brier_difference` in `src/arena/scoring/stats.py`)
   has estimate <= -0.005 AND interval high < 0.005, parse rate not lower by more than 2 points, and tokens per question at most 1.25x.
   Otherwise reject. Up to 3 iterations per round (each new proposal sees the previous rejection reason); stop at the first accept.
5. **Once-only test and handoff.** Score the accepted candidate (or nothing, if none) and the current `agent` once on the frozen TEST split.
   Write `evals/results/lab-agent-improve-r1.json` (a `LabResult`, with all iterations, gate numbers, test numbers, cost), the card
   `docs/lab/agent-improve-r1.md`, and `out/improve/<round>/handoff.md` (the cookbook's "codex_handoff": diagnosis, the accepted diff, numbers,
   and the steps for the owner). If accepted, the PR adds the prompt file and a flag-off variant (e.g. `agent_improved` registered like the
   other experimental agents, off by default) so the owner can stage it; the live `agent` is untouched. A negative result is published as such.

## Splits (fix exact files and hashes in the prereg; disjoint by batch day)
Candidates from `evals/golden/`: `power-2026-10.jsonl` (186 lines), `power-2026-11a.jsonl` (90), `replay-weather-attention-2026-11-25.jsonl` (232).
Proposal to verify against the knowledge-cutoff rule first: TRAIN = `power-2026-10`, VALIDATION = `power-2026-11a`, TEST = the
weather-attention replay set split by day (first half validation-supplement only if validation is too small, second half test).
If `power-2026-10` falls before the model's cutoff, it cannot be used for scoring but may still be used for TRAIN traces only (state this in
the prereg). Reuse `arena.evals.run.sample` (seeded) for sizes; record each file's sha256 (`arena.evals.golden.load` returns it).

## Pieces to build
- `src/arena/lab/improve_loop.py`: `export_traces`, `feedback`, `build_reviewer_input`, `parse_proposal` (validation rules above), `write_candidate`,
  `gate` (pure function over two eval rows), `run_round` (orchestrates with an injected client and an injected eval runner), `to_lab_result`.
- CLI in `src/arena/cli/lab_prompt.py` (or `lab_cmds.py`): `arena lab improve-loop --round r1 --train ... --validation ... --test ... --max-iter 3
  --max-usd <cap> --out ...`, plus `--dry-run` that uses `FakeLLM`. Update `tests/fixtures/lab_commands_snapshot.json` (handover lesson).
- Prompt `agent_reviewer_v1.md`.
- Manual workflow `.github/workflows/agent-improve.yml` (workflow_dispatch only, inputs: round, max_iter, max_usd; uses `ARENA_LLM_API_KEY`
  like the existing lab eval workflows; uploads the result as an artifact; writes nothing to the ledger). Look up current action major
  versions first (AGENTS 7). Note: it is a paid run: the owner OKs each dispatch in chat.
- Tests (`tests/unit/test_improve_loop.py`, FakeLLM, no network): trace export shape; feedback numbers on a tiny fixture; proposal validation
  rejects edits to tools/limits/answer contract and over-length text; gate accepts/rejects on constructed eval rows; a full dry round with a
  FakeLLM that proposes a fixed edit and an injected evaluator; the candidate file never overwrites an existing prompt; the version string of
  the variant differs from `agent`'s; budget stop when the cap is reached.
- Docs: prereg, card, `docs/explainers/NN-agent-improvement-loop.md` (how it works, what was taken from and rejected from the cookbook,
  ten interview questions), TASKS lines (new ids after the highest existing), DECISIONS (why ground-truth gating replaces LLM-written evals;
  why no HALO/Promptfoo), SOURCES (the cookbook page, read date), LAB_BUDGET row after the paid run.

## Cost
Estimate per round from existing result files before writing the cap: tokens per `agent` question in the latest agent eval results
(`evals/results/lab-agent-*.json` / `eval-*.json`) times (train + validation x 2 x iterations + test x 2) plus the reviewer calls.
Put the computed estimate and a hard `--max-usd` in the prereg; the run stops cleanly (recorded) when the cap is reached.

## Order of work
1. Prereg (splits, gate, caps) committed first. 2. `improve_loop.py` + tests (FakeLLM). 3. CLI + snapshot fixture. 4. Workflow (dry-run mode
default). 5. Docs. 6. `make check` green, push, open ONE PR, report. 7. Only after the owner merges and OKs the spend: dispatch one round,
commit the result file, card and LAB_BUDGET row in a follow-up PR.

## Done when
- `make check` green (lint, unit tests with coverage floor, offline e2e); CI green on the PR.
- A dry round (`--dry-run`) runs end to end offline and produces a valid `LabResult` and handoff file.
- The live `agent` forecaster version string is unchanged on `main` (test).
- After the paid run (follow-up): result file, card and verdict published whatever they show.

## If something does not fit
If the knowledge-cutoff rule leaves too few post-cutoff items for three disjoint splits, record that in the prereg and DECISIONS, run with
train + validation only and label the result "validation only, no held-out test" instead of reusing data. If the reviewer cannot produce valid
proposals with FakeLLM-shaped prompts, ship the stages 1, 2 and 5 (traces, feedback, handoff without an automatic candidate) and say so.

## Corrections and facts from the code survey (they override the text above where they differ)
- The agents live in `src/arena/agent/` (not `src/arena/forecasters/`). The main `agent` has no flag: it runs whenever an LLM client is configured
  (`src/arena/ops/wiring.py::_llm_family`). Never touch it; SPEC 17 L1 says a lab winner can only go live as a NEW experimental `forecaster_id`,
  frozen and pre-registered before its first live day (add a config flag in `src/arena/config.py`, default off, like `agent_skills`).
- Prompt loader: `src/arena/llm/prompts/__init__.py` (`load`, `fingerprint_map`; "changing any file requires a new version"). Highest existing
  `agent_system` is v9, so the first candidate is `agent_system_v10.md`.
- Eval harness: `arena eval run` (`src/arena/cli/llm_cmds.py::eval_run`, `src/arena/evals/run.py::run`) with `--fake` (FakeLLM, CI) and `--golden`,
  `--limit`/`--per-topic`, `--ml-probs`, `--max-tokens`. Today a prompt variant needs a new class with a `prompt_versions` override plus entries in
  `AGENT_VARIANTS`, the `cls` map in `run()` and the CLI choices. For the loop, add ONE generic option instead of a class per candidate:
  `--agent-prompt agent_system=v10` builds an `AgentForecaster` subclass instance with that override (test that its `version()` differs).
- Gate template to copy: `src/arena/lab/agent_eval.py` (`Experiment`, `build`, `verdicts`, `decision_sentence`) and `memory_eval.py`
  (pooled day-block intervals); `paired()` in `evals/run.py` already computes Brier(a) - Brier(b) with `paired_brier_difference`.
- Traces: `src/arena/llm/tracing.py` spans carry no prompt/answer text (keep it that way); `AgentForecaster.traces[qid]` has the compact tool trace.
  The export in stage 1 joins the eval row (probability, outcome, skip/detail) with `traces[qid]` and the span counts. In the replay, news,
  Wikipedia and retrieval tools have no backend and are recorded as errors: the feedback stage must label those "unavailable in replay", not
  agent faults, and the reviewer prompt must say so.
- SPEC 9.2 answer contract (`probability`, `rationale` <= 80 words, `key_factors`; one repair, then `parse_failure` skip) is fixed: the proposal
  validator must reject any candidate that changes it, and the gate counts parse failures.
- SPEC 17 L2/L3: prereg with hypothesis, splits by batch day (train < validation < test), metric, decision rule; its sha256 goes in `prereg_sha256`.
- BUDGET: lab limit `BUDGET_LIMIT_USD = 6.50` (`src/arena/lab/results.py`); `docs/project/LAB_BUDGET.md` shows US$5.43 spent, about US$1.07 left;
  `scripts/lab_budget.py` fails `make check` if exceeded. One `agent_memory` rerun cost US$1.06. So a paid round does NOT fit today: either the
  owner raises the limit (HUMAN_TODO item with the exact new number, owner edits or approves), or the paid round is sized to the remaining
  amount (state the computed question counts in the prereg). The executing agent must not raise the limit itself. Build and dry-run everything
  first; the paid round waits for the owner.
- Cheaper alternative arm (no paid calls): run the same loop with the free local GGUF model (the `llm_local` path used by `prompt_opt.py`,
  `src/arena/cli/lab_prompt.py`) as both forecaster and reviewer on a CPU runner. Offer it in the prereg as arm B; it shows the mechanism even if
  the paid arm waits.
