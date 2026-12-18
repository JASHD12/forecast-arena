# How the local model's tokenizer reads our prompts (measurement)

**EVALUATION: an experiment of the lab, not the live record (SPEC 17).**

Result file: `evals/results/lab-tokenizer-study-r1.json`, created 2026-12-06.

Why companies use it: untrusted text must not become control tokens (idea from minbpe's allowed_special warning), and a number format can only help if the tokenizer merges digits

| Variant | Questions | Numbers checked | Control token in the prompt | Tokens per number | Numbers with one token per digit % | Numbers with merged digits |
|---|---|---|---|---|---|---|
| control tokens / before the sanitiser | 1 | - | yes | - | - | - |
| control tokens / after the sanitiser | 1 | - | no | - | - | - |
| numbers / our prompts | 6000 | 1690995 | - | 4.363 | 100.0 | 0 |


- Tokenizer of Qwen/Qwen2.5-1.5B-Instruct at revision 989aa7980e4cf806f80c7fef2b1adb7bc71aa306 (Apache-2.0); the GGUF model we run uses the same vocabulary.
- Every digit of every number is its own token, so a different number format (thousand separators, spaced digits) cannot change how the model sees a digit; the planned prompt-format experiment was therefore not run.

## What this does and does not show

- One tokenizer; the numbers are those of the 6,000 fine-tuning prompts.

Paid-call cost: US$0.00.
