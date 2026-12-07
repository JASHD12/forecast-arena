# 25. A transformer from scratch, a capped search, and a browser forward pass (tsfm-own-r1, autoresearch-r1)

## What it is
A small decoder-only transformer, written in plain PyTorch in the style of nanoGPT, that forecasts tomorrow's 24 German day-ahead prices as 13 quantiles per hour. It is trained on a CPU in three stages named as in nanochat (pretrain, mid-train, post-train), tuned by an autoresearch-style search under a trial cap fixed in advance, priced in euros through the same decision layer as the LightGBM model, and its forward pass also runs in the browser in plain TypeScript. Everything is an evaluation (I4); no live forecaster changes (I8). Results: `evals/results/lab-tsfm-own-r1.json`, `lab-autoresearch-r1.json`, `lab-tokenizer-study-r1.json`; cards under `docs/lab/`.

## How it works
1. **Model** (`src/arena/lab/tsfm/model.py`): one token is one day (24 prices, scaled by a causal running mean and standard deviation). Causal self-attention, pre-LayerNorm blocks, a 13-quantile head sorted so quantiles never cross. One dial, `depth`: width 64 x depth, heads = depth. The default has 446,520 parameters.
2. **Stages** (`train.py`): pretrain on next-day prediction (14 days of context), mid-train with 21 days and calendar features, post-train on the last day only. The checkpoint is chosen on validation days only (2025-06-01 to 2025-10-31); the test year (2025-11-01 to 2026-10-31) is scored once.
3. **Result** (three seeds, 320 test days): pinball 7.262 against 8.299 for LightGBM, so the transformer is better on the registered loss, but its 80% range covers only 71.9% of hours (LightGBM 79.8%). In euros it is a tie: for the battery the difference is -1.0 EUR a year with an interval that includes zero. Seeds differ by about +/-3 EUR a year, so no seed can be called better.
4. **Autoresearch loop** (`autoresearch.py`, `tsfm/search.py`): fixed evaluator, fixed step budget per trial (600/300/300 steps), a seeded random search over 216 configurations with a cap of 30 trials, keep-or-discard against the best so far, every trial logged in `evals/autoresearch/results.tsv` (7 kept, 0 crashed), and a single test scoring of the best configuration. The search found a validation gain of 0.321 pinball, but on the test year the best configuration was no better than the default (gain -0.031, interval [-0.290, 0.227]). H-AR1 is not met. The gap between the two gains is the selection optimism the prereg asked us to report.
5. **Muon** (`tsfm/muon.py`): our own implementation of the published Newton-Schulz orthogonalised-momentum update for matrix weights, hybrid with AdamW for the rest, tested against a hand-computed step. No code was copied.
6. **Browser** (`site_ts/tsfm.ts`): a 200-line forward pass (matmul, layer norm, attention, GELU, quantile head) reading a float32 weight file from this site; it matches PyTorch to 1e-4 on fixed inputs, the same idea as llm.c checking C against PyTorch. No network request leaves the site.
7. **Tokenizer study** (`tokenizer_study.py`): the real Qwen tokenizer splits every digit into its own token, and untrusted text containing control strings such as `<|im_start|>` is neutralised before it reaches the local model (`arena.llm.sanitize`, T513).

## Why this way, and what was rejected
- A search by an LLM agent that edits code and commits (the original autoresearch) was rejected: no autonomous agents (S9), no git resets (S5). A seeded search over a declared space gives the same loop with a reproducible log.
- A step budget instead of wall-clock time, so a trial means the same on any machine.
- Paid GPU pretraining of an LLM (nanochat) is a costed proposal only; the owner chose free-only.

## Ten questions
1. Why did the transformer win pinball but not euros? Pinball rewards the whole distribution; the plans use a mean plus a spread and only the ranking of hours, where both models are about equally good.
2. Why is its 80% coverage low? Quantile heads trained briefly on one series are overconfident; a calibration step is the obvious next experiment (not tuned on the test year).
3. What does "selection optimism" mean here? The best of 30 trials looked 0.32 better on validation days and 0.03 worse on the test year.
4. Why a cap of 30 trials? Each extra trial increases the chance of fitting validation noise; the cap was fixed before the run.
5. Why score the test year only once? A second look turns the test year into a validation set; the code raises an error on a second call.
6. Why a step budget? Wall-clock budgets make results depend on the machine.
7. What is Muon? An optimiser that orthogonalises the update of each weight matrix with a few Newton-Schulz steps.
8. How do you know the browser model is the same model? Parity test against PyTorch on fixed inputs, below 1e-4.
9. Is this a foundation model? No: one series, 446k parameters; no claim against Chronos or TimesFM.
10. What would you do next? Calibrate the quantiles on validation days, add the other cached series to the corpus, and register a new version before any live use.
