# Trained forecaster selector for Ask any question

**EVALUATION: an experiment of the lab, not the live record (SPEC 17).**

Result file: `evals/results/lab-selector-r1.json`, created 2026-12-03T19:32:17Z.

Why companies use it: Choosing the model by its measured record per kind of question is the core of model routing in production systems.

| Variant | Questions | Brier | ECE |
|---|---|---|---|
| p1/official/select | 371 | 0.1582 | 0.0362 |
| p1/official/blend | 371 | 0.1668 | 0.08 |
| p1/official/ml | 371 | 0.1675 | 0.0658 |
| p1/official/equal_mean | 371 | 0.1881 | 0.1029 |
| p1/official/base_rate | 371 | 0.2279 | 0.0312 |
| p1/rehearsal/select | 210 | 0.1335 | 0.0814 |
| p1/rehearsal/blend | 210 | 0.1483 | 0.1469 |
| p1/rehearsal/ml | 210 | 0.1019 | 0.0788 |
| p1/rehearsal/equal_mean | 210 | 0.1732 | 0.1935 |
| p1/rehearsal/base_rate | 210 | 0.2653 | 0.1367 |
| p2/official/select | 371 | 0.1646 | 0.0506 |
| p2/official/blend | 371 | 0.1657 | 0.0598 |
| p2/official/ml | 371 | 0.1675 | 0.0658 |
| p2/official/equal_mean | 371 | 0.1658 | 0.0598 |
| p2/official/base_rate | 0 | - | - |
| p2/rehearsal/select | 210 | 0.1058 | 0.0823 |
| p2/rehearsal/blend | 210 | 0.1028 | 0.0727 |
| p2/rehearsal/ml | 210 | 0.1019 | 0.0788 |
| p2/rehearsal/equal_mean | 210 | 0.1027 | 0.0727 |
| p2/rehearsal/base_rate | 0 | - | - |

- select [p1 official] minus ml: Brier difference -0.0094, 95% interval [-0.0192, +0.0018] over 371 questions (interval includes zero).
- blend [p1 official] minus equal_mean: Brier difference -0.0213, 95% interval [-0.0251, -0.0169] over 371 questions (interval excludes zero).
- select [p1 rehearsal] minus ml: Brier difference +0.0315, 95% interval [-0.0080, +0.0990] over 210 questions (interval includes zero).
- blend [p1 rehearsal] minus equal_mean: Brier difference -0.0250, 95% interval [-0.0375, -0.0129] over 210 questions (interval excludes zero).
- select [p2 official] minus ml: Brier difference -0.0029, 95% interval [-0.0059, +0.0005] over 371 questions (interval includes zero).
- select [p2 rehearsal] minus ml: Brier difference +0.0039, 95% interval [-0.0030, +0.0118] over 210 questions (interval includes zero).

- H-SEL1: not met. H-SEL2: met. H-SEL3: met. H-SEL4: met.
- Decision rule applied: locked questions lead with ml; threshold estimates use the P2 selector.
- Walk-forward replay on the live record; 581 questions in P1 and 581 in P2; official start 2026-11-23. Rules and hypotheses: lab/prereg/selector-r1.md.

## What this does and does not show

- Few days per cell: the selector may fall back to ml almost everywhere.
- Only forecasters that answered a question can be selected for it.
- P2 has a reference model for the power topic only.

Paid-call cost: US$0.00.
