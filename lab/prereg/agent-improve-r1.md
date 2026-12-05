# Pre-registration: a gated improvement loop for the `agent` forecaster's system prompt (agent-improve-r1)

Experiment id: `agent-improve-r1`. Registered 2026-12-05, **before any model call of this experiment** (the code is built and tested with `FakeLLM` only). The "current agent" is the replay `agent`: prompt files `agent_system_v1` etc. (the live agent uses v2 when a retriever exists; the replay has none).
Evaluation only (SPEC 17): nothing here changes the live `agent`, a live prompt, threshold or version (I4, I8). The loop runs on frozen golden/replay
sets, never on the live ledger. A paid round waits for the owner's explicit OK in chat and stays inside the lab limit (`BUDGET_LIMIT_USD`, US$6.50;
the agent does not raise it).

## Why

OpenAI's cookbook "agent improvement loop" (read 2026-12-05, `docs/SOURCES.md`) records traces, collects feedback, has a model write evals, grades the
saved answers and ends in a list of recommendations for a person to apply. It does not re-run a changed agent and has no rule that accepts or rejects a
change. Forecasts have real answers, so a proposed change can be scored by Brier instead. The question here is narrow: **can a model-written edit to the
`agent` system prompt, found on one set of questions, beat the current prompt on a different set?** A "no" is a result.

## The mechanism (frozen as `improve-r1`)

1. **Traces** of the current `agent` (prompt `agent_system_v1`, the prompt without a retriever) on the TRAIN set: per question the as-of probability, outcome, skip reason
   and the compact tool trace (tool names, arguments, ok flag, error text; no tool output text).
2. **Feedback**, computed by code from the outcomes: worst Brier questions, confident misses (p > 0.8 or p < 0.2 and wrong), tool errors, parse failures,
   calibration bins, Brier against the golden base rate. In the replay, news, Wikipedia and retrieval tools have no backend and fail by design; these are
   labelled "unavailable in replay", not counted as agent faults, and the reviewer is told so.
3. **Proposal.** A reviewer model (prompt `agent_reviewer_v1`) returns JSON with a diagnosis and one replacement text for `agent_system`. Code accepts it only if:
   it changes nothing but the system prompt text; the final answer-format paragraph (from "When you are done" to the end) is kept verbatim; the `{max_calls}`
   placeholder is kept; the new text is 70% to 130% of the old length. Anything else is recorded as an invalid proposal. Model text is data (S11): it is
   never executed.
4. **Candidate and gate.** The accepted text is written as the next free `agent_system_vN.md` (never over an existing file) and run on the VALIDATION set
   against the current agent (one baseline run, reused by every iteration). Accept only if **all** hold: paired day-block Brier difference
   (candidate minus current, `paired_brier_difference`, 95%) has estimate <= -0.005 and upper bound < 0.005; the share of answers that are not
   `parse_failure` is at most 2 points lower; tokens per question at most 1.25 times the current. At most **3 iterations**; each new proposal is shown the
   previous rejection reasons; stop at the first accept.
5. **Once-only test.** Only if a candidate was accepted: candidate and current agent are scored once on the TEST set with the same rule. The test verdict is
   "confirmed" if the same gate passes, otherwise "not confirmed". If nothing was accepted the TEST set is not touched. The result, a card and a handoff
   note are published whatever they show.

## Data (frozen; disjoint by batch day, train < validation < test)

All three sets are after the stated knowledge cutoff of the model (Claude Haiku 5.5, June 2026, `docs/SOURCES.md`), so I3 holds.

| Split | File | Items used | Batch days |
|---|---|---|---|
| TRAIN | `evals/golden/power-2026-10.jsonl` | `sample(limit=90, seed=0)`, stratified by template | 2026-10-01 .. 2026-10-31 |
| VALIDATION | `evals/golden/power-2026-11a.jsonl` | all 90 | 2026-11-01 .. 2026-11-15 |
| TEST | `evals/golden/replay-weather-attention-2026-11-25.jsonl` | batch days after 2026-11-15 only (the file's 2026-11-15 items share a day with validation and are dropped), `sample_per_topic(60, seed=0)` = 60 weather + 60 attention | 2026-11-16 .. 2026-11-25 |

Each file's sha256 is written into the result file (`dataset_sha256`). The agent gets the replay tools only (stored series, base rate); no ml peer, no news, no retriever.

## Hypotheses

- **H-I1 (confirmatory, one):** a prompt edit accepted by the validation gate also passes the same gate on the TEST set.
  Reported as confirmed / not confirmed / not tested (no accepted candidate).
- Descriptive: per iteration the gate numbers, the reasons for rejection, the share of invalid proposals, tokens and cost.

## Decision rule and limits

The result launches nothing. If a candidate is confirmed, the PR for it adds the prompt file and a flag-off experimental forecaster; going live needs the
owner's decision, a frozen version and a pre-registration before its first live day (SPEC 17 L1). Limits: 90 validation questions over 15 days can
resolve a difference of roughly 0.02 Brier or more, so a real but smaller effect will usually be rejected (the gate is conservative on purpose); up to three
candidates are looked at on the same validation set, so a validation pass is a selection, which is why the test set exists; the test set is another topic
family (weather, attention) than train and validation (electricity), so "confirmed" also means "transfers"; one model, one seed of sampling, provider
sampling noise is not removed. Negative and null results are published in full.

## Cost

Per-question cost from the earlier agent runs: US$1.06 for 990 question-arms (`docs/project/LAB_BUDGET.md`, run 2026-11-30), about US$0.0011 each.
Worst case here: 90 train + 90 baseline validation + 3 x 90 candidate validation + 2 x 120 test = 690 questions, about US$0.74, plus up to three reviewer calls
(each a few thousand tokens, about US$0.02 together): **about US$0.76 worst case, hard stop `--max-usd 0.95`**. The remaining lab budget is about US$1.07
(US$5.43 spent of 6.50). The run stops cleanly when the cap is reached and records it. A free arm B (the local GGUF model as forecaster and reviewer on a CPU
runner) shows the mechanism with no spend and is registered here as descriptive only.
