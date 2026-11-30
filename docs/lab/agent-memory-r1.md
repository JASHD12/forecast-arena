# Does an agent that remembers its own track record forecast better? (walk-forward replay)

**EVALUATION: an experiment of the lab, not the live record (SPEC 17).**

Result file: `evals/results/lab-agent-memory-r1.json`, created 2026-11-30T16:05:35.339797+00:00.

Why companies use it: An agent that can see how its earlier forecasts of this kind of question compared with how they resolved might correct its own habits; whether it does, and whether it uses the memory at all, is the test.

| Variant | Questions | Brier | Log score | ECE | US$ per 1,000 |
|---|---|---|---|---|---|
| agent / all | 330 | 0.1727 | 0.5118 | 0.0634 | - |
| agent_skills / all | 330 | 0.1531 | 0.4577 | 0.0558 | - |
| agent_memory / all | 330 | 0.156 | 0.4647 | 0.0663 | - |
| ml (replayed model) / all | 330 | 0.1603 | 0.4784 | 0.0517 | - |
| base_rate / all | 330 | 0.244 | 0.6798 | 0.0639 | - |
| agent / electricity | 90 | 0.1358 | 0.4295 | 0.0999 | - |
| agent_skills / electricity | 90 | 0.1266 | 0.4057 | 0.0903 | - |
| agent_memory / electricity | 90 | 0.1299 | 0.4125 | 0.087 | - |
| ml (replayed model) / electricity | 90 | 0.1352 | 0.4376 | 0.1741 | - |
| base_rate / electricity | 90 | 0.203 | 0.588 | 0.0564 | - |
| agent / weather | 60 | 0.1224 | 0.3913 | 0.1088 | - |
| agent_skills / weather | 60 | 0.0722 | 0.2624 | 0.0685 | - |
| agent_memory / weather | 60 | 0.0787 | 0.2798 | 0.0817 | - |
| ml (replayed model) / weather | 60 | 0.0765 | 0.2574 | 0.0517 | - |
| base_rate / weather | 60 | 0.2762 | 0.7546 | 0.1706 | - |
| agent / attention | 60 | 0.1134 | 0.3661 | 0.0468 | - |
| agent_skills / attention | 60 | 0.0817 | 0.2638 | 0.0673 | - |
| agent_memory / attention | 60 | 0.09 | 0.2824 | 0.0487 | - |
| ml (replayed model) / attention | 60 | 0.0999 | 0.3252 | 0.0389 | - |
| base_rate / attention | 60 | 0.25 | 0.6931 | 0.0167 | - |
| agent / crypto | 60 | 0.2385 | 0.6689 | 0.1188 | - |
| agent_skills / crypto | 60 | 0.2288 | 0.6482 | 0.11 | - |
| agent_memory / crypto | 60 | 0.2327 | 0.6572 | 0.118 | - |
| ml (replayed model) / crypto | 60 | 0.2308 | 0.6533 | 0.1146 | - |
| base_rate / crypto | 60 | 0.2593 | 0.7119 | 0.1312 | - |
| agent / currencies | 60 | 0.2721 | 0.7444 | 0.1192 | - |
| agent_skills / currencies | 60 | 0.2694 | 0.7344 | 0.1125 | - |
| agent_memory / currencies | 60 | 0.2617 | 0.7178 | 0.1032 | - |
| ml (replayed model) / currencies | 60 | 0.2719 | 0.7386 | 0.0909 | - |
| base_rate / currencies | 60 | 0.252 | 0.6971 | 0.058 | - |
| agent / cost | 330 | - | - | - | 0.6673 |
| agent_skills / cost | 330 | - | - | - | 1.2531 |
| agent_memory / cost | 330 | - | - | - | 1.2816 |
| agent_memory / recall | 132 | - | - | - | - |

- agent_memory (all) minus agent_skills (all): Brier difference +0.0029, 95% interval [-0.0037, +0.0092] over 330 questions (interval includes zero).
- agent_memory (all) minus agent (all): Brier difference -0.0168, 95% interval [-0.0302, -0.0031] over 330 questions (interval excludes zero).
- agent_memory (all) minus ml (all): Brier difference -0.0043, 95% interval [-0.0181, +0.0090] over 330 questions (interval includes zero).
- agent_memory (all) minus base_rate (all): Brier difference -0.0880, 95% interval [-0.1169, -0.0534] over 330 questions (interval excludes zero).
- agent_skills (all) minus agent (all): Brier difference -0.0197, 95% interval [-0.0336, -0.0037] over 330 questions (interval excludes zero).
- agent_memory (electricity) minus agent_skills (electricity): Brier difference +0.0033, 95% interval [-0.0090, +0.0146] over 90 questions (interval includes zero).
- agent_memory (electricity) minus agent (electricity): Brier difference -0.0059, 95% interval [-0.0255, +0.0158] over 90 questions (interval includes zero).
- agent_memory (electricity) minus ml (electricity): Brier difference -0.0053, 95% interval [-0.0376, +0.0307] over 90 questions (interval includes zero).
- agent_memory (electricity) minus base_rate (electricity): Brier difference -0.0731, 95% interval [-0.1135, -0.0269] over 90 questions (interval excludes zero).
- agent_skills (electricity) minus agent (electricity): Brier difference -0.0092, 95% interval [-0.0311, +0.0135] over 90 questions (interval includes zero).
- agent_memory (weather) minus agent_skills (weather): Brier difference +0.0064, 95% interval [-0.0074, +0.0209] over 60 questions (interval includes zero).
- agent_memory (weather) minus agent (weather): Brier difference -0.0437, 95% interval [-0.0828, -0.0039] over 60 questions (interval excludes zero).
- agent_memory (weather) minus ml (weather): Brier difference +0.0022, 95% interval [-0.0116, +0.0140] over 60 questions (interval includes zero).
- agent_memory (weather) minus base_rate (weather): Brier difference -0.1975, 95% interval [-0.3035, -0.0935] over 60 questions (interval excludes zero).
- agent_skills (weather) minus agent (weather): Brier difference -0.0502, 95% interval [-0.0914, -0.0078] over 60 questions (interval excludes zero).
- agent_memory (attention) minus agent_skills (attention): Brier difference +0.0083, 95% interval [-0.0098, +0.0283] over 60 questions (interval includes zero).
- agent_memory (attention) minus agent (attention): Brier difference -0.0234, 95% interval [-0.0606, +0.0081] over 60 questions (interval includes zero).
- agent_memory (attention) minus ml (attention): Brier difference -0.0098, 95% interval [-0.0511, +0.0329] over 60 questions (interval includes zero).
- agent_memory (attention) minus base_rate (attention): Brier difference -0.1600, 95% interval [-0.1857, -0.1370] over 60 questions (interval excludes zero).
- agent_skills (attention) minus agent (attention): Brier difference -0.0317, 95% interval [-0.0687, +0.0015] over 60 questions (interval includes zero).
- agent_memory (crypto) minus agent_skills (crypto): Brier difference +0.0039, 95% interval [-0.0052, +0.0130] over 60 questions (interval includes zero).
- agent_memory (crypto) minus agent (crypto): Brier difference -0.0058, 95% interval [-0.0168, +0.0052] over 60 questions (interval includes zero).
- agent_memory (crypto) minus ml (crypto): Brier difference +0.0019, 95% interval [-0.0090, +0.0119] over 60 questions (interval includes zero).
- agent_memory (crypto) minus base_rate (crypto): Brier difference -0.0267, 95% interval [-0.0480, -0.0039] over 60 questions (interval excludes zero).
- agent_skills (crypto) minus agent (crypto): Brier difference -0.0097, 95% interval [-0.0173, -0.0020] over 60 questions (interval excludes zero).
- agent_memory (currencies) minus agent_skills (currencies): Brier difference -0.0076, 95% interval [-0.0281, +0.0104] over 60 questions (interval includes zero).
- agent_memory (currencies) minus agent (currencies): Brier difference -0.0104, 95% interval [-0.0352, +0.0107] over 60 questions (interval includes zero).
- agent_memory (currencies) minus ml (currencies): Brier difference -0.0102, 95% interval [-0.0280, +0.0063] over 60 questions (interval includes zero).
- agent_memory (currencies) minus base_rate (currencies): Brier difference +0.0097, 95% interval [-0.0194, +0.0366] over 60 questions (interval includes zero).
- agent_skills (currencies) minus agent (currencies): Brier difference -0.0027, 95% interval [-0.0332, +0.0257] over 60 questions (interval includes zero).

- Runs: power eval-20261130T155844 on power-2026-11a.jsonl (90 questions); weather-attention eval-20261130T160535 on replay-weather-attention-2026-11-25.jsonl (120 questions); crypto-markets eval-20261130T160433 on replay-crypto-markets-history.jsonl (120 questions); walk-forward replays, labelled evaluation, never the live record.
- The memory starts with the outcomes of golden questions outside the sample and gains each scored item with the arm's own answer; a recall returns only cases whose answer arrived before the forecast time. The replay has no news backend and no retriever; the replayed `ml` is a reference, not an arm.
- Versions: agent `claude-haiku-5-5|prompt-v1-c431eac3ad4a|tools-4|out-1024`; agent_skills `claude-haiku-5-5|prompt-v1-03d70e91e0e5|tools-4|out-1024|quant-r2|skills-r2-9fd4d88f`; agent_memory `claude-haiku-5-5|prompt-v1-8e10e15e6fbe|tools-4|out-1024|quant-r2|skills-r2-9fd4d88f|memory-r1`.
- Skips per arm (all runs): agent 0; agent_skills 0; agent_memory 0. Tokens used 7,973,527.
- Paired differences are Brier(first) minus Brier(second) with day-block 95% intervals on the questions every arm answered; negative means the first is better. The pooled block is `all`.

## What this does and does not show

- 330 questions from three frozen sets over one model and one regime; two confirmatory tests without multiplicity correction; effects of about 0.005 Brier cannot be separated from zero.
- The first days of each set have little memory by design; the calibration card reads a pattern only from enough earlier forecasts of the same kind.
- A replay result alone launches or switches off nothing.

Paid-call cost: US$1.06.
