# Tool reliability in the stored live traces

**EVALUATION: an experiment of the lab, not the live record (SPEC 17).**

Result file: `evals/results/lab-tool-evals.json`, created 2026-12-05T17:34:48.949626+00:00.

Why companies use it: Agent teams test tools directly, in a controlled loop and in stored traces, because a model score hides which layer failed. (openai-cookbook-harness-evals)

| Variant | Questions | Failed tool calls % | Questions with the tool | Source tools without a source |
|---|---|---|---|---|
| calculate_probability | 2 | 0.0 | 2 | 0 |
| estimate_probability | 156 | 55.77 | 156 | 0 |
| get_base_rate | 176 | 0.0 | 176 | 0 |
| get_ml_forecast | 76 | 0.0 | 76 | 0 |
| load_skill | 116 | 0.0 | 116 | 0 |
| search_news | 28 | 82.14 | 28 | 1 |
| similar_past_questions | 149 | 0.0 | 149 | 0 |


- 702 stored trace lines with 703 tool calls; research-call limit 4.
- Rule violations: 0
- Layers a and b are unit tests (`tests/unit/test_tool_evals.py`, `test_agent_tools.py`, `test_agent.py`).

## What this does and does not show

- Failed calls include tools that have no data for a topic (for example a news backend that is not configured).
- Descriptive; it does not say whether a tool helped the forecast.

Paid-call cost: US$0.00.
