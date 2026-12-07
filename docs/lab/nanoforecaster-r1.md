# A tiny byte-level GPT trained from scratch on the yes/no questions (evaluation)

**EVALUATION: an experiment of the lab, not the live record (SPEC 17).**

Result file: `evals/results/lab-nanoforecaster-r1.json`, created 2026-12-07.

Why companies use it: the whole language-model pipeline at CPU scale, measured against the base rate

| Variant | Questions | Brier | Parameters |
|---|---|---|---|
| nano / size | 0 | - | 511616 |
| nano / test_oct | 186 | 0.2346 | - |
| base_rate / test_oct | 186 | 0.2255 | - |
| ml / test_oct | 186 | 0.1814 | - |
| qlora_1_5b / test_oct | 186 | 0.24 | - |
| nano minus base_rate / test_oct | 186 | 0.0091 [-0.0099, 0.0290] | - |
| nano / test_nov | 90 | 0.2631 | - |
| base_rate / test_nov | 90 | 0.203 | - |
| ml / test_nov | 90 | 0.1352 | - |
| qlora_1_5b / test_nov | 90 | 0.233 | - |
| nano minus base_rate / test_nov | 90 | 0.0601 [0.0287, 0.0888] | - |


- EVALUATION, not the live record (I4). One seed, one run; the test sets were scored once.
- H-NF1 on test_oct (nano beats the base rate, interval below 0): not met. Brier 0.2346 against 0.2255.
- H-NF2 on test_oct (nano does not beat ml): met.
- H-NF1 on test_nov (nano beats the base rate, interval below 0): not met. Brier 0.2631 against 0.2030.
- H-NF2 on test_nov (nano does not beat ml): met.

## What this does and does not show

- One seed, 640 bytes of context, a six-template power question set.
- Says nothing about larger models.

Paid-call cost: US$0.00.
