# Pre-registration: does an agent that remembers its own track record forecast better? (agent-memory-r1)

Experiment id: `agent-memory-r1`. Registered 2026-11-30, **before any model call of this experiment**.
Evaluation only (SPEC 17): nothing here changes a live forecaster, prompt, threshold or version (I4, I8). The sets are test sets that no prompt or
threshold is chosen on. The paid run waits for the owner's OK and the lab limit of US$6.50 (DECISIONS 2026-11-30).

## Why

The project already lets an agent search for similar past questions. A *memory of its own record* is different: for this kind of question, how did my
earlier forecasts compare with how things resolved (too high, too low, close), and what happened in the closest earlier cases? The question is the
project's own: does that help, compared with the same agent without it? A null result is a result.

## The mechanism (frozen as `memory-r1`, prompt `agent_system_v9`)

`agent_memory` is `agent_skills` plus the tool `recall_memory(k, same_domain)`, one call per question, outside the research calls. The memory is built by
code, not by a language model (`arena.memory.store`): each resolved question is a case (kind, text, outcome, the agent's own probability if it gave one).
A recall returns a calibration card for this domain and template (n, mean forecast, YES rate, own Brier and the Brier of always forecasting the YES rate;
a reading only from at least 8 earlier forecasts, with a 0.05 margin) and up to k closest cases (same kind first, then same domain, newest first).
**Leakage rule (I3):** only cases whose answer arrived before the forecast time are returned, never the question being forecast. The constants above are
part of the version.

## Data (frozen)

The same three sets, subsets and seeds as `vision-charts-r1`, 330 questions: `evals/golden/power-2026-11a.jsonl` (all 90),
`evals/golden/replay-weather-attention-2026-11-25.jsonl` (`--per-topic 60`, seed 0, questions with a live `ml` forecast),
`evals/golden/replay-crypto-markets-history.jsonl` (`--per-topic 60`, seed 0).

**Walk-forward.** For `agent_memory` the harness processes the sampled questions in forecast-time order. The memory starts with the outcomes (no own answer)
of the questions of the same golden file that are *not* in the sample, and gains each sampled question, with the arm's own answer, once it is scored; its
answer is available from the question's `resolve_after` time. A question therefore never sees an outcome that had not arrived at its forecast time.

## Arms (same model, same limits, replayed tools only; three runs, one per set)

`agent`, `agent_skills`, `agent_memory`. References (descriptive): the replayed `ml` and the base rate. The replay has no news backend and no retriever.

## Hypotheses (paired day-block 95% intervals on the questions all arms answered, pooled over the 330 questions; per-topic tables descriptive)

Confirmatory, two difference tests, no multiplicity correction (stated):

- **H-M1**: Brier(`agent_memory`) minus Brier(`agent_skills`): interval entirely below zero.
- **H-M2**: Brier(`agent_memory`) minus Brier(`agent`): interval entirely below zero.
- **H-M3 (attribution)**: `agent_memory` called `recall_memory` on at least 50% of its answered questions after the first 10 batch days of each set. A gain
  (H-M1) is credited to the memory only if H-M3 holds; otherwise it is reported as a gain the memory does not explain.
- **H-M4 (cost and reliability)**: `agent_memory` costs at most 1.4 times `agent_skills` per question asked, and has at most 2% parse failures.

## Decision rule and limits

The result launches nothing and switches nothing off. Going live (`ARENA_AGENT_MEMORY=1`) needs the owner's decision and a frozen version (L1). Limits:
replayed tools only; the early days of each set have little memory by design (the card reads a pattern only from enough earlier forecasts of the same
kind); questions of a day are correlated, so intervals resample whole days; one model; effects of about 0.005 Brier cannot be separated from zero with 330
questions. All results are published with intervals and sample sizes, negative ones included. One run, once.

## Cost

Estimate from the Tier D run (three agent arms, 120 questions, US$0.33): about US$0.9 for three arms on 330 questions, plus the recall turn of the memory
arm, so US$1.1 expected and about US$1.6 at the token caps. US$4.06 is spent against the limit of US$5.00; the owner approved raising it to US$6.50 for
this run. The run is dispatched from `main` only, with the owner's OK.
