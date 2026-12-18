# Pre-registration: a tiny forecasting GPT from scratch (nanoforecaster-r1)

Experiment id: `nanoforecaster-r1`. Registered 2026-12-07, **before the first real run**. An **evaluation** (I4): it never enters the
live scores, writes nothing to the ledger and changes no live forecaster (I8). It is task K5 of the Karpathy handover
(`docs/project/handoff/karpathy-repos.md`). New code only: `src/arena/lab/nanoforecaster/`.

## Question

Can a byte-level decoder-only transformer of about 0.5 M parameters, written and trained from scratch on a CPU (language-model
pretraining, then a yes/no head trained on the SFT split), forecast the yes/no power questions of `lab/data/forecast-sft` better
than the base rate? The honest expectation is **no**: it reads at most 640 bytes of each prompt. A negative answer is a result.

## Data and splits (fixed by `lab/data/forecast-sft/manifest.json`)

Train 6,000 rows (2018 to 2026-09), validation rows, then `test_oct` (186 rows) and `test_nov` (90 rows), scored **once** each.
Input text = the question sentence plus the last 380 characters of the prompt before the answer instruction (the latest day's
statistics and hourly prices). Nothing after the lock time is in a prompt (as-of rows from the export).

## Model and stages (one size dial, `depth = 2`, width 128)

Bytes plus pad (vocabulary 259), learned positions, `depth` pre-LayerNorm blocks reused from `arena.lab.tsfm.model`. Stage 1:
next-byte language-model loss on the train texts. Stage 2: the margin of two answer logits (YES minus NO) at the last position,
logistic loss on the train labels; the epoch is chosen on validation Brier. Then a Platt map fitted on validation margins only.
Seed 0, one run. The test sets are scored once (a second call raises an error).

## Arms and metrics

Brier score and log score per test set for: the nano model, the base rate of the row (as exported), and, copied from
`evals/results/lab-qlora-r1.json`, `ml` and the QLoRA 1.5B model on the same questions. Paired differences against the base rate use
the day-block bootstrap.

## Hypotheses and decision rule

- **H-NF1:** the nano model's Brier on each test set is lower than the base rate's, with a paired day-block interval whose upper
  end is below 0. **Expected: not met.**
- **H-NF2:** it does not beat `ml` (the classical model) on either test set. **Expected: met.**
Whatever the outcome, the result file and card are published and no live forecaster is touched.

## Limits

One seed, one small model, 640 bytes of context, a six-template power question set: the result says nothing about larger models.
