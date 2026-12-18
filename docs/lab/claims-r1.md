# Are the factual claims in stored rationales true?

**EVALUATION: an experiment of the lab, not the live record (SPEC 17).**

Result file: `evals/results/lab-claims-r1.json`, created 2026-12-05T17:36:00.457457+00:00.

Why companies use it: Evidence-grounded review checks each claim against deterministic data before any model judges the answer. (openai-cookbook-evidence-review)

| Variant | Questions | Supported | Contradicted | Unverifiable | Contradiction rate % | Brier with a contradiction | Brier without |
|---|---|---|---|---|---|---|---|
| agent | 36 | 31 | 3 | 2 | 8.82 | 0.1552 | 0.2176 |
| agent_analyst | 12 | 9 | 3 | 0 | 25.0 | 0.0225 | 0.1503 |
| agent_committee | 1 | 1 | 0 | 0 | 0.0 | None | 0.4225 |
| agent_graph | 6 | 3 | 0 | 3 | 0.0 | None | 0.2856 |
| agent_graph_skills | 2 | 2 | 0 | 0 | 0.0 | None | 0.3364 |
| agent_hybrid | 11 | 8 | 3 | 0 | 27.27 | 0.1731 | 0.2288 |
| agent_hybrid_skills | 1 | 0 | 1 | 0 | 100.0 | 0.0225 | None |
| agent_skills | 3 | 3 | 0 | 0 | 0.0 | None | 0.1165 |
| agent_vision | 1 | 1 | 0 | 0 | 0.0 | None | 0.3025 |
| llm_context | 32 | 24 | 8 | 0 | 25.0 | 0.2114 | 0.2444 |
| llm_local | 21 | 10 | 0 | 11 | 0.0 | None | 0.3581 |


- 126 claims (electricity, date + metric + number in one clause) in 92 forecasts.
- Parser precision: unknown until the owner labels the 30-claim sample (`arena lab claims --sheet`); rates are rates of what the checker flagged.

## What this does and does not show

- Electricity only; weekday-only dates are not parsed; a claim about another metric than the parser inferred counts as contradicted.
- Brier of forecasts with and without a contradicted claim is descriptive; no inference below 30 forecasts in the smaller group.

Paid-call cost: US$0.00.
