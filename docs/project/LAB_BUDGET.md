# Lab budget

Hard limit for all paid lab runs together: **US$100.00** (owner decision 2026-12-31 for the ForecastBench entry, at most US$55, and the model comparison `model-tier-r1`, at most US$32 plus repeats from what is left, paid by the Claude API credit of that month; US$6.50 from 2026-11-30 for the agent-memory evaluation; 2026-11-28: US$2.50 for the r2/r3 evaluation, US$3.00 for Tier C, US$3.50 for Tier D, US$5.00 for the vision evaluation; it was US$2.00 from 2026-11-21). The table is the record; `check_budget`
in `src/arena/lab/results.py` sums the `cost_usd` of `evals/results/lab-*.json`, and a unit test fails if that sum is above the limit. Runs without such a file (pilots, the ForecastBench
entry) are only in this table, so add its last column before every paid run.

| Run | Date | Workflow run id | Tokens | US$ | Running total |
|---|---|---|---|---|---|
| lab-judge (first run; no result file: 63 of 100 answers failed the format, output cap 500 was too low, fixed to 1,000) | 2026-11-22 | 45070263620 | 197,531 | 0.04 | 0.04 |
| lab-routing (Claude `llm_context` on 276 test questions) | 2026-11-22 | 45070266130 | 784,145 | 0.15 | 0.19 |
| llm-eval with self-consistency k=5 (24 questions; plain, context, context x5) | 2026-11-22 | 45071241581 | 447,202 | 0.09 | 0.28 |
| lab-distill-labels first run (773 of 1,200 labelled; stopped at its own 2.2M token cap; rows 774 onward still to label) | 2026-11-22 | 45071238970 | 2,197,494 | 0.41 | 0.69 |

| lab-judge (second run, 100 rationales, all scored, no skips) | 2026-11-22 | 45079867618 | 194,536 | 0.04 | 0.73 |
| lab-distill-labels second run (rows 774 to 1,199; 425 labelled, 1 parse error) | 2026-11-22 | 45079870076 | 1,217,859 | 0.23 | 0.96 |
| lab-judge second judge (Claude Sonnet 5.5, the 30 labelled items, 30 of 30 scored; estimate was 0.22) | 2026-11-23 | 45258529928 | 49,479 | 0.13 | 1.09 |
| llm-eval on the 90 November items: agent, agent_quant, agent_skills, agent_committee (one run, all arms answered or skipped by their own rules; estimate was 0.45-0.55) | 2026-11-26 | 45883972017 | 2,956,832 | 0.41 | 1.50 |
| llm-eval, committee r2 only (agent_committee on the 90 November items; the agent_skills arm reused from the first run) | 2026-11-26 | 45905311845 | 1,003,169 | 0.18 | 1.68 |
| llm-eval Tier A: agent_analyst and raw llm_context on the 90 November items (estimate was 0.13) | 2026-11-28 | 46146533142 | 935,475 | 0.13 | 1.81 |
| llm-eval Tier B: raw llm_context on the 186 October items, second test of the calibration map (estimate was 0.09) | 2026-11-28 | 46161529335 | 541,785 | 0.10 | 1.91 |
| llm-eval four arms on the 90 November items: agent, agent_quant r2, agent_skills r2, agent_committee r3 (token cap 3.5M used up during the committee arm: 12 questions skipped by the cap; estimate was 0.45) | 2026-11-28 | 46162162189 | 3,500,064 | 0.49 | 2.40 |
| llm-eval Tier C: agent, agent_quant r2, agent_skills r2, agent_analyst on 60 weather and 60 Wikipedia-attention questions of the live-day replay (estimate was 0.50) | 2026-11-28 | 46172996456 | 3,225,530 | 0.45 | 2.86 |
| llm-eval Tier D: agent, agent_skills r2, agent_analyst on 60 crypto and 60 currency questions replayed from price history (estimate was 0.40) | 2026-11-28 | 46184507665 | 2,517,906 | 0.33 | 3.19 |
| llm-eval vision-charts-r1: llm_context, llm_vision, llm_vision_only, agent, agent_vision on the 90 November electricity items, 60 weather and 60 attention, 60 crypto and 60 currency questions (three runs, estimate was 1.0) | 2026-11-29 | 46252931705, 46252934253, 46252936267 | 5,173,637 | 0.87 | 4.06 |
| llm-eval agent-memory-r1, first attempt, interrupted: agent answered all 330 questions, agent_skills 63 and agent_memory none, because the Anthropic account's own API usage limit was reached (HTTP 400, access back on 2026-12-01 00:00 UTC); no result recorded, to be repeated unchanged | 2026-11-30 | 46451031246, 46451037410, 46451043731 | 2,097,555 | 0.31 | 4.37 |
| llm-eval agent-memory-r1, repeated unchanged after the provider limit was reset: agent, agent_skills, agent_memory on the 90 November electricity items, 60 weather and 60 attention, 60 crypto and 60 currency questions (three runs, estimate was 1.1) | 2026-11-30 | 46453490952, 46453495594, 46453501244 | 7,973,527 | 1.06 | 5.43 |
| agent-improve-r1: gated improvement loop, 3 iterations (2 invalid proposals, 1 rejected candidate), test set not used; tokens not recorded by the loop (cost from the job log: 0.1767; estimate cap was 0.80) | 2026-12-05 | 47560009320 | not recorded | 0.18 | 5.61 |
| sql-analyst-r1 arm `api`: 40 questions, 34 correct (estimate cap was 0.15) | 2026-12-05 | 47561653664 | 58,104 | 0.01 | 5.62 |
| forecastbench-r1 pilot, Sonnet 5.6 on market questions: 20 questions of the 20 December round, all answered (projects 21.00 for a round) | 2026-12-31 | 52872845002 | 198,871 | 0.71 | 6.33 |
| forecastbench-r1 pilot, Opus 5.6 on market questions: the same 20 questions, all answered (projects 34.03 for a round) | 2026-12-31 | 52872861491 | 196,730 | 1.09 | 7.42 |
| model-tier-r1 pilots, llm_context on 20 of the 420 frozen questions, all answered: Haiku 5.5 (0.01), Sonnet 5.6 (0.17), Opus 5.6 (0.31), Fable 5.2 (0.49); they project 0.21, 3.58, 6.50 and 10.21 for a full run, so all four fit in US$32 | 2026-12-31 | 52879169514, 52879185559, 52879201544, 52879217684 | 191,932 | 0.98 | 8.40 |
| model-tier-r1 full runs, llm_context on the 420 frozen questions, all answered: Haiku 5.5 (0.19), Sonnet 5.6 (3.48), Opus 5.6 (6.46), Fable 5.2 (10.31); caps were 0.26, 4.48, 8.13 and 12.76 | 2026-12-31 | 52879682400, 52879701371, 52879719909, 52879737894 | 3,901,497 | 20.45 | 28.85 |
