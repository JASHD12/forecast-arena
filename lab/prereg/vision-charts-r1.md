# Pre-registration: do the vision forecasters read charts better than text forecasters read the same numbers? (vision-charts-r1)

Experiment id: `vision-charts-r1`. Registered 2026-11-28, **before any model call of this experiment and before its result builder exists**.
Evaluation only (SPEC 17): nothing here changes a live forecaster, prompt, threshold or version (I4, I8). The sets are test sets that no
prompt, chart or threshold is chosen on. The paid run waits for the owner's OK and a stated lab limit (HUMAN_TODO H53).

## Why

SPEC 7.0 now allows images drawn from the as-of context. The question is the project's own: does letting the model *see* the data
(`llm_vision`, `agent_vision`) help, compared with the same data as text (`llm_context`, `agent`)? A null result is a result.

## Data (frozen)

- `evals/golden/power-2026-11a.jsonl` (90 electricity questions, November 2026), all questions.
- `evals/golden/replay-weather-attention-2026-11-25.jsonl`: 60 weather and 60 attention questions, `--per-topic 60`, seed 0, only questions with a live
  `ml` forecast (the Tier C rule and subset).
- `evals/golden/replay-crypto-markets-history.jsonl`: 60 crypto and 60 currency questions, `--per-topic 60`, seed 0 (the Tier D subset).
- 330 questions in all. Every one renders a chart (checked on all golden questions before this registration; PNG at most 17 KB, 800x450, 493 visual tokens).

## Arms (same model, same limits, replayed tools only; three runs, one per set, same settings)

`llm_context`, `llm_vision` (the same prompt data plus the chart), `llm_vision_only` (the chart, the question and the rule, no numbers),
`agent` and `agent_vision` (the same agent plus `get_chart`, which counts as one of the 4 tool calls). References: replayed live or replayed
`ml` where a file exists, and the base rate; both descriptive only for the power set if no replay file exists.

## Hypotheses (paired day-block 95% intervals on the questions both arms answered, pooled over the 330 questions; per-topic tables descriptive)

Confirmatory, four tests, no multiplicity correction (stated):

- **H-V1**: Brier(`llm_vision`) minus Brier(`llm_context`): interval entirely below zero.
- **H-V2**: Brier(`agent_vision`) minus Brier(`agent`): interval entirely below zero.
- **H-V3** (does the model read charts at all): Brier(`llm_vision_only`) minus Brier(base rate): interval entirely below zero.
- **H-V4** (cost and reliability): each vision arm costs at most 1.6 times its text counterpart per question asked, and no arm has more than 2% parse failures.

**Attribution rule.** A gain of `llm_vision` (H-V1) is credited to the picture only if H-V3 is also met; otherwise it is reported as "a gain that
the chart-alone arm does not explain". `agent_vision` is credited only if the traces show that it called `get_chart` on at least 30% of questions.

## Decision rule and limits

The result launches nothing and switches nothing off. Going live (`ARENA_LLM_VISION=1`, `ARENA_AGENT_VISION=1`) needs the owner's decision, as with
the earlier experiments, and a frozen version (L1). Limits: replayed tools only (no news, no retriever); questions of a day are correlated, so intervals
resample whole days; one model; charts of one style (`chart-r1`); small effects (about 0.005 Brier) cannot be separated from zero with 330 questions.
All results are published with intervals and sample sizes, negative ones included. One run, once.

## Cost

Rough estimate from earlier runs (about US$0.0005 per question for a one-shot arm, about US$0.0009 for an agent arm, plus about 40% for the images and
extra turns): US$1.0 expected, about US$1.4 at the token caps. US$2.86 was spent before Tier D (about US$0.4 more), under the lab limit of US$3.50, so the
owner must state a higher limit (H53). The run is dispatched from `main` only after that OK.
