# Read-only SQL analyst over the public ledger

**EVALUATION: an experiment of the lab, not the live record (SPEC 17).**

Result file: `evals/results/lab-sql-analyst-r1.json`, created 2026-12-05T19:49:11.557168+00:00.

Why companies use it: A data analyst that writes SQL is useful only if code keeps it read-only and its answers are checked by execution. (openai-cookbook-data-analyst)

| Variant | Questions | Tokens per question | Execution accuracy % | Rejected by guard | Execution errors | No SQL |
|---|---|---|---|---|---|---|
| oracle | 40 | 120.0 | 100.0 | 0 | 0 | 0 |
| api | 40 | 1452.6 | 85.0 | 3 | 0 | 0 |


- Golden set sha256 fd852c05506c, 40 questions; ledger snapshot with 807 questions, 4352 forecasts, 712 resolutions.
- Execution accuracy: the generated query returns the reference result set (multiset, floats to 6 places; order only when the reference has ORDER BY).
- Arm A is a harness check: a scripted client that returns the reference SQL. It is not a model result.
- Model arm `api` (arm B): the cost is recorded in docs/project/LAB_BUDGET.md.

## What this does and does not show

- Results depend on the ledger snapshot; equal rows do not prove the question was understood.
- Only the harness check has run; model arms wait for the owner's OK (sql-analyst-r1 prereg).

Paid-call cost: US$0.01.
