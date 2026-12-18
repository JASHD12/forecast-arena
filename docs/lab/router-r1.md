# Router for Ask any question: rules against a trained intent classifier

**EVALUATION: an experiment of the lab, not the live record (SPEC 17).**

Result file: `evals/results/lab-router-r1.json`, created 2026-12-03T19:43:32Z.

Why companies use it: Routing each request to the right path or model, with a hard guard in front, is the common pattern of production LLM applications.

| Variant | Questions |
|---|---|
| rules | 107 |
| rules+classifier | 107 |
| classifier alone | 107 |
| decision | - |


- Intent accuracy, macro-F1, missed refusals, wrong-estimate rate on the test split: rules: 0.6822, 0.5406, 0, 0.0; rules+classifier: 0.785, 0.701, 0, 0.1389; classifier alone: 0.785, 0.701, 0, 0.1389.
- H-RT1 not met (accuracy difference +0.1028, 95% interval [-0.0729, +0.3186]). H-RT2 met. H-RT3 met (model 57 KB, median 0.07 ms). H-RT4 met (same data as H-SEL3).
- Decision rule applied: the page routes with rules.
- Classifier fitted on 197 training texts, C=10.0 chosen on 78 validation questions; test split of 107 questions scored once on the offline fixture pack.

## What this does and does not show

- Synthetic template questions: real visitors may phrase things differently.
- Scored on the offline fixture pack (one topic), not the live pack.
- Measures the intent, not the quality of the final answer.

Paid-call cost: US$0.00.
