# Cost against quality: which arms are not beaten on both

**EVALUATION: an experiment of the lab, not the live record (SPEC 17).**

Result file: `evals/results/lab-pareto.json`, created 2026-12-31T02:33:49.006768+00:00.

Why companies use it: Teams tune agents for cost and quality together and keep the Pareto-efficient configurations. (openai-cookbook-cost-quality)

| Variant | Questions | Brier | US$ per 1,000 answered | On the frontier |
|---|---|---|---|---|
| power-2026-10.jsonl, n=12 / llm_plain | 12 | 0.2255 | 0.2992 | yes |
| power-2026-10.jsonl, n=12 / llm_context | 12 | 0.192292 | 0.5456 | yes |
| power-2026-10.jsonl, n=12 / agent | 12 | 0.2056 | 0.6936 | no |
| power-2026-10.jsonl, n=186 / llm_context | 186 | 0.196841 | 0.554 | yes |
| power-2026-10.jsonl, n=24 / llm_plain | 24 | 0.330933 | 0.2964 | yes |
| power-2026-10.jsonl, n=24 / llm_context | 24 | 0.193746 | 0.5361 | yes |
| power-2026-10.jsonl, n=24 / llm_context_sc5 | 24 | 0.196114 | 2.7988 | no |
| power-2026-11a.jsonl, n=90 / llm_vision_only | 90 | 0.141893 | 0.3875 | yes |
| power-2026-11a.jsonl, n=90 / llm_context | 90 | 0.135939 | 0.4991 | yes |
| power-2026-11a.jsonl, n=90 / llm_vision | 90 | 0.129434 | 0.5297 | yes |
| power-2026-11a.jsonl, n=90 / agent | 90 | 0.135772 | 0.637 | no |
| power-2026-11a.jsonl, n=90 / agent_vision | 90 | 0.134336 | 0.6715 | no |
| power-2026-11a.jsonl, n=90 / agent_analyst | 90 | 0.12566 | 0.9755 | yes |
| power-2026-11a.jsonl, n=90 / agent_quant | 90 | 0.125888 | 1.162 | no |
| power-2026-11a.jsonl, n=90 / agent_skills | 90 | 0.126559 | 1.3773 | no |
| power-2026-11a.jsonl, n=90 / agent_memory | 90 | 0.129866 | 1.4365 | no |
| power-2026-11a.jsonl, n=90 / agent_committee | 66 | 0.139088 | 3.1837 | no |
| replay-crypto-markets-history.jsonl, n=120 / llm_vision_only | 120 | 0.256467 | 0.2964 | yes |
| replay-crypto-markets-history.jsonl, n=120 / llm_context | 120 | 0.25674 | 0.454 | no |
| replay-crypto-markets-history.jsonl, n=120 / llm_vision | 120 | 0.253103 | 0.4547 | yes |
| replay-crypto-markets-history.jsonl, n=120 / agent | 120 | 0.255303 | 0.6725 | no |
| replay-crypto-markets-history.jsonl, n=120 / agent_vision | 120 | 0.255012 | 0.6997 | no |
| replay-crypto-markets-history.jsonl, n=120 / agent_analyst | 120 | 0.24997 | 0.8923 | yes |
| replay-crypto-markets-history.jsonl, n=120 / agent_skills | 120 | 0.249084 | 1.2898 | yes |
| replay-crypto-markets-history.jsonl, n=120 / agent_memory | 120 | 0.247201 | 1.3501 | yes |
| replay-r1.jsonl, n=420 / llm_context (claude-haiku-5-5) | 420 | 0.173222 | 0.4627 | yes |
| replay-r1.jsonl, n=420 / llm_context (claude-sonnet-5-6) | 420 | 0.162274 | 8.2926 | yes |
| replay-r1.jsonl, n=420 / llm_context (claude-opus-5-6) | 420 | 0.149866 | 15.3873 | yes |
| replay-r1.jsonl, n=420 / llm_context (claude-fable-5-2) | 420 | 0.152931 | 24.5545 | no |
| replay-weather-attention-2026-11-25.jsonl, n=120 / llm_vision_only | 120 | 0.185524 | 0.3587 | yes |
| replay-weather-attention-2026-11-25.jsonl, n=120 / llm_context | 120 | 0.11909 | 0.4536 | yes |
| replay-weather-attention-2026-11-25.jsonl, n=120 / llm_vision | 120 | 0.122413 | 0.4846 | no |
| replay-weather-attention-2026-11-25.jsonl, n=120 / agent | 120 | 0.117922 | 0.6849 | yes |
| replay-weather-attention-2026-11-25.jsonl, n=120 / agent_vision | 120 | 0.101576 | 0.711 | yes |
| replay-weather-attention-2026-11-25.jsonl, n=120 / agent_analyst | 120 | 0.079466 | 0.9209 | yes |
| replay-weather-attention-2026-11-25.jsonl, n=120 / agent_quant | 120 | 0.094413 | 1.0489 | no |
| replay-weather-attention-2026-11-25.jsonl, n=120 / agent_memory | 120 | 0.084352 | 1.0969 | no |
| replay-weather-attention-2026-11-25.jsonl, n=120 / agent_skills | 120 | 0.076969 | 1.1233 | yes |


- 23 of 38 points are on a frontier; points are compared only within the same question set (7 sets).
- Cost is the run's cost divided by answered questions, from the run's own token counts and the price table at the time. Points left out for lack of a cost or answers: 0.

## What this does and does not show

- Brier on a few dozen to a few hundred questions has wide intervals; a point on the frontier is not shown to be better than its neighbours.
- Evaluation runs, not the live record (I4). Prices of other days may differ.

Paid-call cost: US$0.00.
