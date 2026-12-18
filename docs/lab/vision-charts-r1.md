# Do models forecast better when they can see a chart of the data? (replay)

**EVALUATION: an experiment of the lab, not the live record (SPEC 17).**

Result file: `evals/results/lab-vision-charts-r1.json`, created 2026-11-29T11:07:56.150914+00:00.

Why companies use it: Letting a model look at a chart of the same data it already reads as numbers is the simplest multimodal forecaster; whether it helps, and whether the model reads the picture at all, is the test. (anthropic-vision)

| Variant | Questions | Brier | Log score | ECE | US$ per 1,000 |
|---|---|---|---|---|---|
| llm_context / all | 330 | 0.1737 | 0.5102 | 0.0625 | - |
| llm_vision / all | 330 | 0.1719 | 0.5057 | 0.0744 | - |
| llm_vision_only / all | 330 | 0.1994 | 0.574 | 0.0504 | - |
| agent / all | 330 | 0.1668 | 0.4922 | 0.0769 | - |
| agent_vision / all | 330 | 0.1663 | 0.4924 | 0.0509 | - |
| ml (replayed model) / all | 330 | 0.1603 | 0.4784 | 0.0517 | - |
| base_rate / all | 330 | 0.244 | 0.6798 | 0.0639 | - |
| llm_context / electricity | 90 | 0.1359 | 0.4304 | 0.093 | - |
| llm_vision / electricity | 90 | 0.1294 | 0.4149 | 0.093 | - |
| llm_vision_only / electricity | 90 | 0.1419 | 0.4471 | 0.1116 | - |
| agent / electricity | 90 | 0.1277 | 0.4095 | 0.1042 | - |
| agent_vision / electricity | 90 | 0.1343 | 0.4242 | 0.0998 | - |
| ml (replayed model) / electricity | 90 | 0.1352 | 0.4376 | 0.1741 | - |
| base_rate / electricity | 90 | 0.203 | 0.588 | 0.0564 | - |
| llm_context / weather | 60 | 0.1404 | 0.4333 | 0.1123 | - |
| llm_vision / weather | 60 | 0.1655 | 0.4959 | 0.1553 | - |
| llm_vision_only / weather | 60 | 0.2953 | 0.813 | 0.17 | - |
| agent / weather | 60 | 0.1304 | 0.406 | 0.098 | - |
| agent_vision / weather | 60 | 0.1183 | 0.3903 | 0.1 | - |
| ml (replayed model) / weather | 60 | 0.0765 | 0.2574 | 0.0517 | - |
| base_rate / weather | 60 | 0.2762 | 0.7546 | 0.1706 | - |
| llm_context / attention | 60 | 0.0978 | 0.3111 | 0.0633 | - |
| llm_vision / attention | 60 | 0.0794 | 0.2617 | 0.0728 | - |
| llm_vision_only / attention | 60 | 0.0757 | 0.2557 | 0.0978 | - |
| agent / attention | 60 | 0.0975 | 0.3065 | 0.0702 | - |
| agent_vision / attention | 60 | 0.0848 | 0.2733 | 0.0858 | - |
| ml (replayed model) / attention | 60 | 0.0999 | 0.3252 | 0.0389 | - |
| base_rate / attention | 60 | 0.25 | 0.6931 | 0.0167 | - |
| llm_context / crypto | 60 | 0.2335 | 0.6589 | 0.1043 | - |
| llm_vision / crypto | 60 | 0.2265 | 0.6441 | 0.099 | - |
| llm_vision_only / crypto | 60 | 0.2275 | 0.6462 | 0.0765 | - |
| agent / crypto | 60 | 0.2371 | 0.6653 | 0.1217 | - |
| agent_vision / crypto | 60 | 0.237 | 0.6653 | 0.1267 | - |
| ml (replayed model) / crypto | 60 | 0.2308 | 0.6533 | 0.1146 | - |
| base_rate / crypto | 60 | 0.2593 | 0.7119 | 0.1312 | - |
| llm_context / currencies | 60 | 0.2799 | 0.7572 | 0.099 | - |
| llm_vision / currencies | 60 | 0.2797 | 0.7576 | 0.1703 | - |
| llm_vision_only / currencies | 60 | 0.2854 | 0.7712 | 0.1532 | - |
| agent / currencies | 60 | 0.2608 | 0.715 | 0.134 | - |
| agent_vision / currencies | 60 | 0.2731 | 0.7431 | 0.125 | - |
| ml (replayed model) / currencies | 60 | 0.2719 | 0.7386 | 0.0909 | - |
| base_rate / currencies | 60 | 0.252 | 0.6971 | 0.058 | - |
| llm_context / cost | 330 | - | - | - | 0.4662 |
| llm_vision / cost | 330 | - | - | - | 0.486 |
| llm_vision_only / cost | 330 | - | - | - | 0.3439 |
| agent / cost | 330 | - | - | - | 0.6572 |
| agent_vision / cost | 330 | - | - | - | 0.6961 |
| agent_vision / charts | 330 | - | - | - | - |

- llm_vision (all) minus llm_context (all): Brier difference -0.0019, 95% interval [-0.0117, +0.0083] over 330 questions (interval includes zero).
- agent_vision (all) minus agent (all): Brier difference -0.0005, 95% interval [-0.0102, +0.0083] over 330 questions (interval includes zero).
- llm_vision_only (all) minus base_rate (all): Brier difference -0.0446, 95% interval [-0.0601, -0.0248] over 330 questions (interval excludes zero).
- llm_vision_only (all) minus llm_context (all): Brier difference +0.0257, 95% interval [+0.0060, +0.0458] over 330 questions (interval excludes zero).
- llm_vision (all) minus ml (all): Brier difference +0.0115, 95% interval [-0.0084, +0.0302] over 330 questions (interval includes zero).
- agent_vision (all) minus ml (all): Brier difference +0.0060, 95% interval [-0.0133, +0.0257] over 330 questions (interval includes zero).
- llm_vision (all) minus base_rate (all): Brier difference -0.0721, 95% interval [-0.0950, -0.0437] over 330 questions (interval excludes zero).
- agent_vision (all) minus base_rate (all): Brier difference -0.0777, 95% interval [-0.1060, -0.0454] over 330 questions (interval excludes zero).
- llm_vision (electricity) minus llm_context (electricity): Brier difference -0.0065, 95% interval [-0.0160, +0.0019] over 90 questions (interval includes zero).
- agent_vision (electricity) minus agent (electricity): Brier difference +0.0067, 95% interval [-0.0024, +0.0156] over 90 questions (interval includes zero).
- llm_vision_only (electricity) minus base_rate (electricity): Brier difference -0.0611, 95% interval [-0.0903, -0.0277] over 90 questions (interval excludes zero).
- llm_vision_only (electricity) minus llm_context (electricity): Brier difference +0.0060, 95% interval [-0.0139, +0.0266] over 90 questions (interval includes zero).
- llm_vision (electricity) minus ml (electricity): Brier difference -0.0057, 95% interval [-0.0485, +0.0401] over 90 questions (interval includes zero).
- agent_vision (electricity) minus ml (electricity): Brier difference -0.0008, 95% interval [-0.0471, +0.0437] over 90 questions (interval includes zero).
- llm_vision (electricity) minus base_rate (electricity): Brier difference -0.0735, 95% interval [-0.1093, -0.0350] over 90 questions (interval excludes zero).
- agent_vision (electricity) minus base_rate (electricity): Brier difference -0.0686, 95% interval [-0.1047, -0.0319] over 90 questions (interval excludes zero).
- llm_vision (weather) minus llm_context (weather): Brier difference +0.0251, 95% interval [-0.0039, +0.0626] over 60 questions (interval includes zero).
- agent_vision (weather) minus agent (weather): Brier difference -0.0121, 95% interval [-0.0340, +0.0067] over 60 questions (interval includes zero).
- llm_vision_only (weather) minus base_rate (weather): Brier difference +0.0192, 95% interval [-0.0259, +0.0687] over 60 questions (interval includes zero).
- llm_vision_only (weather) minus llm_context (weather): Brier difference +0.1549, 95% interval [+0.0829, +0.2266] over 60 questions (interval excludes zero).
- llm_vision (weather) minus ml (weather): Brier difference +0.0890, 95% interval [+0.0387, +0.1364] over 60 questions (interval excludes zero).
- agent_vision (weather) minus ml (weather): Brier difference +0.0419, 95% interval [+0.0029, +0.0821] over 60 questions (interval excludes zero).
- llm_vision (weather) minus base_rate (weather): Brier difference -0.1107, 95% interval [-0.1794, -0.0424] over 60 questions (interval excludes zero).
- agent_vision (weather) minus base_rate (weather): Brier difference -0.1578, 95% interval [-0.2641, -0.0649] over 60 questions (interval excludes zero).
- llm_vision (attention) minus llm_context (attention): Brier difference -0.0184, 95% interval [-0.0544, +0.0152] over 60 questions (interval includes zero).
- agent_vision (attention) minus agent (attention): Brier difference -0.0127, 95% interval [-0.0441, +0.0105] over 60 questions (interval includes zero).
- llm_vision_only (attention) minus base_rate (attention): Brier difference -0.1743, 95% interval [-0.2022, -0.1439] over 60 questions (interval excludes zero).
- llm_vision_only (attention) minus llm_context (attention): Brier difference -0.0221, 95% interval [-0.0608, +0.0131] over 60 questions (interval includes zero).
- llm_vision (attention) minus ml (attention): Brier difference -0.0205, 95% interval [-0.0571, +0.0169] over 60 questions (interval includes zero).
- agent_vision (attention) minus ml (attention): Brier difference -0.0151, 95% interval [-0.0606, +0.0305] over 60 questions (interval includes zero).
- llm_vision (attention) minus base_rate (attention): Brier difference -0.1706, 95% interval [-0.1953, -0.1446] over 60 questions (interval excludes zero).
- agent_vision (attention) minus base_rate (attention): Brier difference -0.1652, 95% interval [-0.1866, -0.1471] over 60 questions (interval excludes zero).
- llm_vision (crypto) minus llm_context (crypto): Brier difference -0.0070, 95% interval [-0.0178, +0.0032] over 60 questions (interval includes zero).
- agent_vision (crypto) minus agent (crypto): Brier difference -0.0002, 95% interval [-0.0129, +0.0127] over 60 questions (interval includes zero).
- llm_vision_only (crypto) minus base_rate (crypto): Brier difference -0.0318, 95% interval [-0.0553, -0.0077] over 60 questions (interval excludes zero).
- llm_vision_only (crypto) minus llm_context (crypto): Brier difference -0.0060, 95% interval [-0.0235, +0.0104] over 60 questions (interval includes zero).
- llm_vision (crypto) minus ml (crypto): Brier difference -0.0042, 95% interval [-0.0180, +0.0088] over 60 questions (interval includes zero).
- agent_vision (crypto) minus ml (crypto): Brier difference +0.0062, 95% interval [-0.0069, +0.0201] over 60 questions (interval includes zero).
- llm_vision (crypto) minus base_rate (crypto): Brier difference -0.0328, 95% interval [-0.0562, -0.0073] over 60 questions (interval excludes zero).
- agent_vision (crypto) minus base_rate (crypto): Brier difference -0.0224, 95% interval [-0.0437, -0.0002] over 60 questions (interval excludes zero).
- llm_vision (currencies) minus llm_context (currencies): Brier difference -0.0003, 95% interval [-0.0136, +0.0145] over 60 questions (interval includes zero).
- agent_vision (currencies) minus agent (currencies): Brier difference +0.0123, 95% interval [-0.0030, +0.0286] over 60 questions (interval includes zero).
- llm_vision_only (currencies) minus base_rate (currencies): Brier difference +0.0335, 95% interval [-0.0138, +0.0810] over 60 questions (interval includes zero).
- llm_vision_only (currencies) minus llm_context (currencies): Brier difference +0.0055, 95% interval [-0.0165, +0.0301] over 60 questions (interval includes zero).
- llm_vision (currencies) minus ml (currencies): Brier difference +0.0078, 95% interval [-0.0110, +0.0261] over 60 questions (interval includes zero).
- agent_vision (currencies) minus ml (currencies): Brier difference +0.0012, 95% interval [-0.0177, +0.0192] over 60 questions (interval includes zero).
- llm_vision (currencies) minus base_rate (currencies): Brier difference +0.0277, 95% interval [-0.0154, +0.0677] over 60 questions (interval includes zero).
- agent_vision (currencies) minus base_rate (currencies): Brier difference +0.0211, 95% interval [-0.0157, +0.0569] over 60 questions (interval includes zero).

- Runs: power eval-20261129T105754 on power-2026-11a.jsonl (90 questions); weather-attention eval-20261129T110756 on replay-weather-attention-2026-11-25.jsonl (120 questions); crypto-markets eval-20261129T110108 on replay-crypto-markets-history.jsonl (120 questions); replays, labelled evaluation, never the live record.
- Charts are drawn from the stored as-of context (renderer `chart-r1`); `llm_vision_only` sees the chart, the question and the rule and no numbers. The replay has no news backend and no retriever; the replayed `ml` is a reference, not an arm.
- Versions: llm_context `claude-haiku-5-5|prompt-v1-b60acd4b5b85|out-1024`; llm_vision `claude-haiku-5-5|prompt-v1-5a5c9a3e1bd5|out-1024|vision-r1|render-chart-r1-pillow13.0.0`; llm_vision_only `claude-haiku-5-5|prompt-v1-274522c19352|out-1024|vision-r1|render-chart-r1-pillow13.0.0`; agent `claude-haiku-5-5|prompt-v1-c431eac3ad4a|tools-4|out-1024`; agent_vision `claude-haiku-5-5|prompt-v1-ee754f4ffe14|tools-4|out-1024|agent-vision-r1|render-chart-r1-pillow13.0.0`.
- Skips per arm (all runs): llm_context 0; llm_vision 0; llm_vision_only 0; agent 0; agent_vision 0. Tokens used 5,173,637.
- Paired differences are Brier(first) minus Brier(second) with day-block 95% intervals on the questions every arm answered; negative means the first is better. The pooled block is `all`; a batch day of one set is a block of its own.

## What this does and does not show

- 330 questions from three frozen sets over one model, one chart style and one regime; four confirmatory tests without multiplicity correction; effects of about 0.005 Brier cannot be separated from zero.
- Replayed tools only; the questions were seen by the live forecasters but no arm or chart was tuned on them.
- A replay result alone launches or switches off nothing.

Paid-call cost: US$0.87.
