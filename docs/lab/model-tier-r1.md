# Does a model that costs more forecast better? (replay)

**EVALUATION: an experiment of the lab, not the live record (SPEC 17).**

Result file: `evals/results/lab-model-tier-r1.json`, created 2026-12-31T02:04:25.390044+00:00.

Why companies use it: Teams choose between a cheap and an expensive model of the same family every day; the price differs by a factor of 80 here. (anthropic-pricing)

| Variant | Questions | Brier | Log score | ECE | US$ per 1,000 |
|---|---|---|---|---|---|
| haiku-5.5 / all | 420 | 0.1732 | 0.5128 | 0.0558 | 0.4627 |
| sonnet-5.6 / all | 420 | 0.1623 | 0.4732 | 0.0514 | 8.2926 |
| opus-5.6 / all | 420 | 0.1499 | 0.4451 | 0.0552 | 15.3873 |
| fable-5.2 / all | 420 | 0.1529 | 0.4564 | 0.0626 | 24.5545 |
| ml / all | 420 | 0.1707 | 0.5135 | 0.0682 | - |
| base_rate / all | 420 | 0.2531 | 0.7033 | 0.0557 | - |
| haiku-5.5 / attention | 90 | 0.0783 | 0.2684 | 0.083 | - |
| sonnet-5.6 / attention | 90 | 0.0611 | 0.2 | 0.0362 | - |
| opus-5.6 / attention | 90 | 0.0517 | 0.18 | 0.05 | - |
| fable-5.2 / attention | 90 | 0.0601 | 0.2164 | 0.0751 | - |
| ml / attention | 90 | 0.1276 | 0.4337 | 0.0782 | - |
| base_rate / attention | 90 | 0.25 | 0.6931 | 0.0778 | - |
| haiku-5.5 / crypto | 90 | 0.2436 | 0.6823 | 0.0763 | - |
| sonnet-5.6 / crypto | 90 | 0.2493 | 0.6989 | 0.0103 | - |
| opus-5.6 / crypto | 90 | 0.2404 | 0.6747 | 0.0412 | - |
| fable-5.2 / crypto | 90 | 0.2428 | 0.6815 | 0.116 | - |
| ml / crypto | 90 | 0.2394 | 0.6725 | 0.0742 | - |
| base_rate / crypto | 90 | 0.2495 | 0.6921 | 0.0436 | - |
| haiku-5.5 / markets | 66 | 0.2489 | 0.6916 | 0.0353 | - |
| sonnet-5.6 / markets | 66 | 0.2656 | 0.731 | 0.0795 | - |
| opus-5.6 / markets | 66 | 0.2504 | 0.6944 | 0.0781 | - |
| fable-5.2 / markets | 66 | 0.2503 | 0.6937 | 0.0317 | - |
| ml / markets | 66 | 0.2467 | 0.6863 | 0.0339 | - |
| base_rate / markets | 66 | 0.2537 | 0.7007 | 0.0413 | - |
| haiku-5.5 / power | 84 | 0.183 | 0.5463 | 0.1126 | - |
| sonnet-5.6 / power | 84 | 0.1748 | 0.5178 | 0.1178 | - |
| opus-5.6 / power | 84 | 0.1404 | 0.4399 | 0.0831 | - |
| fable-5.2 / power | 84 | 0.1413 | 0.4396 | 0.0685 | - |
| ml / power | 84 | 0.1605 | 0.5005 | 0.1446 | - |
| base_rate / power | 84 | 0.2624 | 0.7342 | 0.2002 | - |
| haiku-5.5 / weather | 90 | 0.1331 | 0.4255 | 0.1709 | - |
| sonnet-5.6 / weather | 90 | 0.089 | 0.2899 | 0.0952 | - |
| opus-5.6 / weather | 90 | 0.0927 | 0.3024 | 0.0713 | - |
| fable-5.2 / weather | 90 | 0.0955 | 0.3128 | 0.0744 | - |
| ml / weather | 90 | 0.0987 | 0.3198 | 0.0658 | - |
| base_rate / weather | 90 | 0.2508 | 0.6975 | 0.082 | - |
| haiku-5.5 / cost | 420 | - | - | - | 0.4627 |
| sonnet-5.6 / cost | 420 | - | - | - | 8.2926 |
| opus-5.6 / cost | 420 | - | - | - | 15.3873 |
| fable-5.2 / cost | 420 | - | - | - | 24.5545 |

- fable-5.2 minus haiku-5.5: Brier difference -0.0203, 95% interval [-0.0296, -0.0099] over 420 questions (interval excludes zero; Holm-adjusted p 0.003: supported: fable-5.2 is better).
- opus-5.6 minus haiku-5.5: Brier difference -0.0234, 95% interval [-0.0366, -0.0092] over 420 questions (interval excludes zero; Holm-adjusted p 0.017: supported: opus-5.6 is better).
- sonnet-5.6 minus haiku-5.5: Brier difference -0.0109, 95% interval [-0.0290, +0.0065] over 420 questions (interval includes zero; Holm-adjusted p 0.149: no difference shown).
- haiku-5.5 minus ml: Brier difference +0.0026, 95% interval [-0.0116, +0.0175] over 420 questions (interval includes zero; Holm-adjusted p 0.855: no difference shown).
- sonnet-5.6 minus ml: Brier difference -0.0084, 95% interval [-0.0258, +0.0086] over 420 questions (interval includes zero; Holm-adjusted p 0.855: no difference shown).
- opus-5.6 minus ml: Brier difference -0.0208, 95% interval [-0.0349, -0.0065] over 420 questions (interval excludes zero; Holm-adjusted p 0.093: no difference shown).
- fable-5.2 minus ml: Brier difference -0.0177, 95% interval [-0.0286, -0.0064] over 420 questions (interval excludes zero; Holm-adjusted p 0.093: no difference shown).

- 420 questions that every compared arm answered, of the 420 in the first read-out; a replay, labelled evaluation, never the live record.
- `ml` is the live forecast of each morning, read from the ledger.
- Versions: haiku-5.5 `claude-haiku-5-5|prompt-v1-b60acd4b5b85|out-4096`; sonnet-5.6 `claude-sonnet-5-6|prompt-v1-b60acd4b5b85|out-4096`; opus-5.6 `claude-opus-5-6|prompt-v1-b60acd4b5b85|out-4096`; fable-5.2 `claude-fable-5-2|prompt-v1-b60acd4b5b85|out-4096`.
- Paired differences are Brier(first) minus Brier(second) with day-block 95% intervals; `supported` also needs a Holm-adjusted p-value below 0.05 in its family.

## What this does and does not show

- 420 questions from 30 days separate two forecasters only when they differ by about 0.014 Brier; a smaller gain would not show.
- One prompt, low effort, no tools and no search: other settings may differ.
- A replay result alone changes no live forecaster.

Paid-call cost: US$20.45.
