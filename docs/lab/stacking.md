# Stacking with a scikit-learn Pipeline on pandas DataFrames

**EVALUATION: an experiment of the lab, not the live record (SPEC 17).**

Result file: `evals/results/lab-stacking.json`, created 2026-12-03T15:20:48Z.

Why companies use it: pandas DataFrames feeding scikit-learn Pipelines and ColumnTransformers are the everyday modelling stack of most data science teams.

| Variant | Questions | Brier |
|---|---|---|
| stacking | 472 | 0.1502 |
| equal_mean | 472 | 0.1826 |
| ml | 472 | 0.152 |

- stacking minus equal_mean: Brier difference -0.0324, 95% interval [-0.0490, -0.0192] over 472 questions (interval excludes zero).
- stacking minus ml: Brier difference -0.0018, 95% interval [-0.0087, +0.0047] over 472 questions (interval includes zero).

- 472 live questions answered by every peer (ml, base_rate, persistence), replayed walk-forward with a two-day outcome lag; refitted each batch day.

## What this does and does not show

- Only a few live days: the stacker has little to learn from; intervals are wide.
- A mechanism check of the DataFrame stack, not a proposal for a new forecaster.

Paid-call cost: US$0.00.
