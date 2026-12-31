# Pre-registration: does a model that costs up to 80 times more forecast better? (model-tier-r1)

Experiment id: `model-tier-r1` (T664 to T666). Registered 2026-12-31, **before any call of this experiment**. Evaluation only (SPEC 17): a replay of
past live days, never the live record; no live forecaster, prompt, threshold or repository variable changes (I4, I8).

## Data (frozen)

`evals/golden/replay-r1.jsonl`, SHA-256 `1e7d9c890364bff18d300aeb038072f7f6f0cd474cbdf49efa2d730ed83f0fd3`: the 420 questions compared in the first
read-out (30 official days, 23 November to 23 December 2026; 90 weather, 90 attention, 90 crypto, 84 electricity, 66 currencies), each with the
context saved that morning. Built from the ledger at commit `ff521149` by

    arena --ledger-dir LEDGER eval build --from-ledger --until 2026-12-23 --topics power,weather,attention,markets,crypto --common-set r1 --out evals/golden/replay-r1.jsonl

The first read-out is published, so its scores for the live forecasters (`llm_context` on Haiku 5.5 among them) are known. No answer of the other
three models on these questions exists. Their training data ends in June 2026 (Haiku 5.5, Fable 5.2) or October 2026 (Sonnet 5.6, Opus 5.6), before
the first question. No question after 23 December is used: the second read-out is still open.

## Arms

`llm_context` with its live prompt, effort `low`, at most 4,096 output tokens, no tools, no search. Only the model differs.

| Arm | Model | US$ per million tokens in / out | Expected for 420 questions |
|---|---|---|---|
| `haiku-5.5` | `claude-haiku-5-5` | 0.10 / 0.50 | 0.21 |
| `sonnet-5.6` | `claude-sonnet-5-6` | 2 / 10 | 4.30 |
| `opus-5.6` | `claude-opus-5-6` | 4 / 20 | 8.50 |
| `fable-5.2` | `claude-fable-5-2` | 8 / 40 | 17.00 |

References: `ml` (the live forecast of each morning, from the ledger) and `base_rate`. The live run used an output cap of 1,024; Haiku runs again here
so that all arms share one setting.

## Tests

Brier score on the questions that every compared arm answered. Paired differences with day-block 95% intervals and Diebold-Mariano p-values, as in the
read-out. "Supported" needs the interval to exclude zero **and** a Holm-adjusted p-value below 0.05 in its family; anything else is "no difference shown".

- **Family 1 (primary, 3 tests):** each larger model minus Haiku 5.5.
- **Family 2 (4 tests):** each model minus `ml`.
- A test whose arm was not run or not compared counts as p = 1, so leaving an arm out cannot help the others.
- An arm that answered under 95% of the questions is reported with its skips and its cost, and is not compared.
- Tables per topic are descriptive.

420 questions separated `agent` from `ml` only to about ±0.014 Brier, so a smaller gain will not show. "No difference shown" is not "equal".

## Order, pilots and cost

1. One pilot of 20 questions per model (format, tokens and cost only; the log also prints a score on those 20 questions, and no decision uses it). Then the full runs in the order of the table.
2. Fable 5.2 starts only if its pilot projects less than the money left for this experiment. All of this costs at most US$32.
3. **Second part (T666), until 13 January 2027, with what is left of the approved US$100:** the same runs again with identical settings: Opus, Sonnet, Opus,
   Sonnet, and so on, while a whole run fits. The first run stays the arm's result. Reported: the mean absolute change of the probability between the
   first two runs, and the average of all runs in log-odds minus the first run (its own family, one test per model).

A run that hits its cap is reported as stopped and is not compared unless it reached 95%. A single failed run may be repeated unchanged; the reason
is recorded.

## What the result can change

Nothing live. The card shows Brier against cost per 1,000 questions. A different live model would be a new forecaster version, the owner's decision
after the second read-out.
