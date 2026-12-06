# Learning path: Karpathy's lectures mapped to this project (T519)

For the owner. Each stop names the lecture or repository (all MIT licensed, read 2026-12-06), the file in this project that uses the
same idea, and one exercise of about 30 minutes. The goal is that you can explain, on a whiteboard, how the model of this project is
built from the ground up. Nothing here is a claim about results; the numbers are in the result files.

| # | Source | The idea | Where it lives here | Exercise |
|---|---|---|---|---|
| 1 | micrograd; lecture 1 (backprop) | A value remembers how it was computed; the chain rule runs backwards | the pinball loss gradient in `src/arena/lab/tsfm/train.py` (PyTorch does what micrograd does, on tensors) | `exercises/micrograd_value.py` |
| 2 | lecture 2 to 3 (bigram, MLP) | Predict the next item from the previous ones; a small MLP | `src/arena/forecasters/ml_power_torch.py` | Change `HIDDEN` and look at the pinball loss on validation days |
| 3 | lecture 4 and 6 (activations, normalisation) | Keep activations well scaled; normalise | the running mean and standard deviation in `running_scale` and the LayerNorm in `src/arena/lab/tsfm/model.py` | Remove the scaling and watch the loss (`tests/unit/test_tsfm.py` has a tiny training run you can copy) |
| 4 | lecture 7 and nanoGPT (GPT from scratch) | Causal self-attention, residual blocks, a training loop | `src/arena/lab/tsfm/model.py` (about 150 lines), `train.py` | `exercises/causal_attention.py` |
| 5 | lecture 8 and minbpe (tokenizer) | Byte-pair encoding; vocabulary size; special tokens are control tokens | `src/arena/llm/sanitize.py` (why untrusted text must not contain them), `src/arena/lab/tokenizer_study.py` | `exercises/bpe_step.py` |
| 6 | nanochat (stages, one size dial, report) | Pretrain, mid-train, post-train; `depth` sets the size; a report of every run | `src/arena/lab/tsfm/train.py` stages, `report.py`, the result `evals/results/lab-tsfm-own-r1.json` | Run `arena lab tsfm run --seeds 0` and read the result |
| 7 | autoresearch | A fixed evaluator, a fixed budget, keep or discard, a log of every run | `src/arena/lab/autoresearch.py`, `evals/autoresearch/results.tsv` | Add a value to `SPACE` in `src/arena/lab/tsfm/search.py` and read why the trial cap matters |
| 8 | llm.c | Check every fast implementation against a plain reference | `site_ts/tsfm.ts` against PyTorch in `tests/unit/test_tsfm_parity.py` | Change a weight by 1e-3 in the test and see it fail |

## What to be able to say

- Why a transformer over **day patches** and not hourly tokens: one patch is the unit of the decision (tomorrow's 24 prices).
- Why the scale is **causal** (running mean and deviation): position t must never see a later day.
- Why selection on validation and **one** test scoring: see `docs/explainers/25-own-transformer-and-autoresearch.md`.
- What was borrowed (structure, ideas, the Muon coefficients, cited) and what was written here.

## Done

Write your name and the date when the three exercises pass (`.venv/bin/pytest exercises -q`):

- [ ] Exercise 1 (micrograd value):
- [ ] Exercise 2 (causal attention):
- [ ] Exercise 3 (one BPE step):
