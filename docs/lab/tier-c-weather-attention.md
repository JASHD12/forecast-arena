# The tool-using agents on weather and Wikipedia attention (replay of live days)

**EVALUATION: an experiment of the lab, not the live record (SPEC 17).**

Result file: `evals/results/lab-tier-c-weather-attention.json`, created 2026-11-28T18:26:21.676817+00:00.

Why companies use it: Whether tools and a statistical reference help a language-model forecaster is topic-dependent: weather has a strong reference model, Wikipedia attention is news-driven. (anthropic-tool-use)

| Variant | Questions | Brier | Log score | ECE | US$ per 1,000 |
|---|---|---|---|---|---|
| agent / weather | 60 | 0.1242 | 0.3961 | 0.0883 | - |
| agent_quant / weather | 60 | 0.0975 | 0.3243 | 0.1128 | - |
| agent_skills / weather | 60 | 0.0787 | 0.2768 | 0.0773 | - |
| agent_analyst / weather | 60 | 0.0814 | 0.2687 | 0.0424 | - |
| ml (live forecast of the morning) / weather | 60 | 0.0765 | 0.2574 | 0.0517 | - |
| base_rate / weather | 60 | 0.2762 | - | - | - |
| agent / attention | 60 | 0.0955 | 0.2962 | 0.0687 | - |
| agent_quant / attention | 60 | 0.0913 | 0.2814 | 0.0515 | - |
| agent_skills / attention | 60 | 0.0819 | 0.2651 | 0.052 | - |
| agent_analyst / attention | 60 | 0.0775 | 0.2574 | 0.0644 | - |
| ml (live forecast of the morning) / attention | 60 | 0.0999 | 0.3252 | 0.0389 | - |
| base_rate / attention | 60 | 0.25 | - | - | - |
| agent / all | 120 | 0.1098 | 0.3462 | 0.0827 | 0.6856 |
| agent_quant / all | 120 | 0.0944 | 0.3028 | 0.0888 | 1.0489 |
| agent_skills / all | 120 | 0.0803 | 0.271 | 0.057 | 1.1069 |
| agent_analyst / all | 120 | 0.0795 | 0.263 | 0.051 | 0.9209 |

- agent_quant (weather) minus agent (weather): Brier difference -0.0267, 95% interval [-0.0431, -0.0096] over 60 questions (interval excludes zero).
- agent_skills (weather) minus agent (weather): Brier difference -0.0454, 95% interval [-0.0694, -0.0231] over 60 questions (interval excludes zero).
- agent_analyst (weather) minus agent (weather): Brier difference -0.0428, 95% interval [-0.0677, -0.0149] over 60 questions (interval excludes zero).
- agent (weather) minus ml (weather): Brier difference +0.0477, 95% interval [+0.0161, +0.0750] over 60 questions (interval excludes zero).
- agent_quant (weather) minus ml (weather): Brier difference +0.0210, 95% interval [-0.0035, +0.0472] over 60 questions (interval includes zero).
- agent_skills (weather) minus ml (weather): Brier difference +0.0023, 95% interval [-0.0149, +0.0211] over 60 questions (interval includes zero).
- agent_analyst (weather) minus ml (weather): Brier difference +0.0049, 95% interval [-0.0008, +0.0151] over 60 questions (interval includes zero).
- agent_quant (attention) minus agent (attention): Brier difference -0.0042, 95% interval [-0.0264, +0.0147] over 60 questions (interval includes zero).
- agent_skills (attention) minus agent (attention): Brier difference -0.0136, 95% interval [-0.0341, +0.0081] over 60 questions (interval includes zero).
- agent_analyst (attention) minus agent (attention): Brier difference -0.0179, 95% interval [-0.0614, +0.0188] over 60 questions (interval includes zero).
- agent (attention) minus ml (attention): Brier difference -0.0044, 95% interval [-0.0543, +0.0520] over 60 questions (interval includes zero).
- agent_quant (attention) minus ml (attention): Brier difference -0.0086, 95% interval [-0.0526, +0.0398] over 60 questions (interval includes zero).
- agent_skills (attention) minus ml (attention): Brier difference -0.0180, 95% interval [-0.0558, +0.0230] over 60 questions (interval includes zero).
- agent_analyst (attention) minus ml (attention): Brier difference -0.0223, 95% interval [-0.0478, -0.0012] over 60 questions (interval excludes zero).

- Run eval-20261128T182621 of llm-eval.yml on replay-weather-attention-2026-11-25.jsonl (120 questions, 60 weather and 60 attention, drawn from the questions that have a live `ml` forecast); a replay of live days, labelled evaluation, never the live record.
- `ml` is the live `ml` forecast of each question's morning, read from the ledger (not recomputed). The replay has no news backend and no retriever; the `ml` probabilities were passed to every arm.
- Versions: agent `claude-haiku-5-5|prompt-v1-c431eac3ad4a|tools-4|out-1024`; agent_quant `claude-haiku-5-5|prompt-v1-c645565dffa4|tools-4|out-1024|quant-r2`; agent_skills `claude-haiku-5-5|prompt-v1-03d70e91e0e5|tools-4|out-1024|quant-r2|skills-r2-9fd4d88f`; agent_analyst `claude-haiku-5-5|prompt-v1-c34fe4efced0|tools-4|out-1024|analyst-r1`.
- Skips per arm: agent none; agent_quant none; agent_skills none; agent_analyst none. Tokens used 3,225,530 of the cap of 4,500,000.
- Paired differences are Brier(first) minus Brier(second) with day-block 95% intervals on the questions both answered; negative means the first is better.

## What this does and does not show

- 60 questions per topic from 9 batch days; the questions of a day are correlated, so intervals resample whole days. One run, one sample of the models' answers.
- Replayed tools only (no news, no retriever); six confirmatory tests, no multiplicity correction. The questions were also seen by the live forecasters; no arm here was tuned on them.
- A replay result alone launches or switches off nothing; the live comparison decides.

Paid-call cost: US$0.45.
