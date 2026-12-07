# Pre-registration: tuning the transformer with an autoresearch-style loop (autoresearch-r1)

Experiment id: `autoresearch-r1`. Registered 2026-12-06, **before the first search run**. An **evaluation** (I4) of whether a capped,
logged search improves the transformer of `tsfm-own-r1`. It changes no live forecaster (I8). The loop follows Karpathy's autoresearch
(fixed evaluator, one editable space, a fixed budget per experiment, keep or discard, a log of every run) with the changes listed in
`src/arena/lab/autoresearch.py`: a seeded search instead of an agent (S9), a step budget instead of wall-clock time, no git commits or
resets (S5), a trial cap fixed here, and a single test evaluation.

## Question

Does a search over a small declared space find a configuration of the day-patch transformer with a lower **validation** pinball loss than
the default of `tsfm-own-r1`, and does the gain survive on the untouched **test** year, or does selection only fit the validation days?
The gap between validation and test for the chosen configuration is a result in itself (selection optimism).

## Fixed before the run

- **Evaluator:** the validation pinball of `arena.lab.tsfm.train.val_pinball` on 2025-06-01 to 2025-10-31 after the three stages; the test
  year 2025-11-01 to 2026-10-31 as in `tsfm-own-r1`. Same data, same split, same baselines.
- **Space (exactly this):** `depth` in {1, 2, 3}; `dropout` in {0.0, 0.1}; `lr_scale` in {0.5, 1.0, 2.0} (multiplies the learning rate of
  every stage); `weight_decay` in {0.0, 0.01, 0.1}; `optimizer` in {adamw, muon}; `context` (mid- and post-train days) in {14, 21}.
  That is 216 configurations. Anything else (data, splits, loss, metric, the number of steps) is not editable.
- **Default (trial 0):** depth 2, dropout 0.0, lr_scale 1.0, weight decay 0.01, adamw, context 21: the configuration of `tsfm-own-r1`
  but with the shorter budget below.
- **Budget per trial:** pretrain 600 steps, mid-train 300 steps, post-train 300 steps (32 windows per step), seed 0. The same for every
  trial, so a trial is comparable to any other whatever the machine.
- **Proposer:** seeded random draw without replacement (seed 0) from the space; no agent, no model output is executed.
- **Trial cap:** **30 trials**, including the default. The run stops there whatever it finds.
- **Keep rule:** a trial is kept only if its validation pinball is lower than the best so far; ties prefer fewer parameters. A trial that
  crashes is logged and the loop goes on. Every trial is published, including discards and crashes (`results.tsv`).
- **Test:** the best kept configuration is retrained with the budget of `tsfm-own-r1` (3000 / 1500 / 1500 steps) and scored once on the
  test year against the default retrained the same way and against LightGBM; a second test evaluation raises an error in the code.

## Decision rule and claims

H-AR1: the best configuration has a lower test pinball than the default (paired by day, 95% day-block interval excludes 0). H-AR2 (the
selection-optimism check): validation gain minus test gain is reported; a large gap means the search mostly fitted the validation days.
Either may fail and is published. Not claimed: that the best configuration is optimal, or better than other model families; only that
30 trials were run in a space of 216.
