# Pre-registration: our own trained LLM forecaster, `llm_own` (llm-own-r1)

Experiment id: `llm-own-r1`. Registered 2026-12-03, **before any training run, any teacher label and any test-split scoring**. Evaluation first (SPEC 17): nothing here changes a live forecaster, prompt, threshold or version; `llm_own` is a new experimental forecaster whose flag stays off until the owner decides (HUMAN_TODO H60). Compute: free GPU notebooks run by the owner (H59); no paid call (S8); no outcome of a validation or test date reaches training (I3).

## Why
The classical `ml` model wins on the numeric topics; the one LLM that beat it in a pre-registered replay (`agent_analyst`) starts from the ML forecast and changes it only for evidence; learned combinations beat averages (stacking card); the earlier fine-tune answered near 50% and lost its gain in 4-bit export; a memory offered as a tool was not used. So `llm_own` is designed as a **learned analyst**: it is shown the best available numbers in the prompt and learns, from outcomes, when and how far to move away from them, with a probability head trained directly on a proper scoring rule.

## Model and settings (frozen after the Step 0 and S0 runs, before training)
- Base: `Qwen/Qwen3.5-4B` (Apache-2.0, verified 2026-12-03, `docs/SOURCES.md`; revision pinned in `lab/artefacts/llm_own.json`). Fallback only on a failed hard requirement (licence, GGUF load, runner time): Qwen3-4B-Thinking-2507, then Qwen3-1.7B, each with its own Step 0, recorded in DECISIONS.
- Scoring mode, frozen after S0 on the validation split: (1) probability head from the YES/NO logits (the `llm_ft.py` method), (2) thinking off with a JSON answer, (3) capped thinking then JSON. The head is the default and the only mode with no parse failures; another mode needs a validation Brier better by at least 0.005 and a runner time inside the budget.
- Runner budget: at most 45 seconds per question on the 4-vCPU GitHub runner (15 sampled questions in the morning job, inside the 15-minute experimental guard). The export precision is the most accurate of Q4_K_M, Q5_K_M, Q6_K and Q8_0 inside this budget.

## Data and splits (day blocks; no day appears in two splits)
- **Pool:** (a) history replay from the project's domain code with as-of contexts of past mornings (electricity from the SMARD history, DWD observations, ECB fixings, CoinGecko and Wikimedia history), with up to 5 thresholds per question day at the quantiles 0.1 to 0.9 of the `ml` model's own distribution (threshold augmentation, fixed seed); (b) resolved live questions up to the training cut.
- **Test (scored once, never trained on):** the three frozen replay sets used for all agent comparisons: `evals/golden/power-2026-11a.jsonl` (90), `evals/golden/replay-weather-attention-2026-11-25.jsonl` (60 weather and 60 attention, the Tier C subset) and `evals/golden/replay-crypto-markets-history.jsonl` (60 crypto and 60 currencies, seed 0); their days are excluded from every other split. After the first live day, the live record from the training cut on is a second, forward test.
- **Validation:** a block of days before the test days, used for every choice (mode, export, calibration, mixture weights, ablations). **Train:** all earlier days. Splits are written to `lab/data/own/splits.json` with a hash, before training.

## Stages and gates (each gate is a pre-registered stop rule)
- **M (mid-training, owner notebook):** LoRA continued pre-training on rendered contexts, question texts, rules and the project's methods text from days before the training cut only. Gate M: held-out domain perplexity falls, and a fixed general sanity set (a few hundred instruction items) does not fall by more than 3 percentage points.
- **S (SFT with a probability head):** targets are soft: `w_out * outcome + w_ml * p_ml (+ w_teacher * p_teacher only if H62 allows)`, with the weight grid {0.5, 0.7, 0.9, 1.0} on the outcome and the rest on `ml` (and the teacher), chosen on validation; rationales (auxiliary text task) are written by code from as-of facts only, never from the outcome. Gate S: validation Brier below the untuned base model.
- **R (RL, Brier reward):** GRPO-style with reward = minus Brier plus a format reward and a small length penalty, on the hard cases (where `ml` was wrong or within 0.15 of 50%), after S works. Gate R: validation Brier below the SFT model and calibration (ECE) not worse; otherwise RL is discarded.
- **Stacking layer (always last):** `p = sigmoid(a * logit(p_model) + b * logit(p_ml) + c)`, one set per topic, fitted on validation only, then a per-topic Platt map; the model can fall back to `ml` and the layer is what is shipped.

## Ablations (each kept only if it lowers validation Brier by at least 0.002; table in the card, kept or dropped)
`ml` probability in the prompt; peer forecasts in the prompt; pre-digested numbers (standard-deviation distance, `ml` CDF at the threshold, trend and volatility, weekday and holiday flags, seasonal norm); similar resolved cases and the memory calibration card in the prompt (no tool); as-of news for attention and crypto; one shared adapter against five topic adapters; hard-case up-weighting and the sharpness check (share of forecasts outside 0.3 to 0.7, log score); mixture of teachers against the outcome alone; Q8 against Q4 export; two or three prompt paraphrases averaged in logit space.

## Hypotheses (test split, paired day-block 95% intervals, pooled over the 330 questions; per-topic tables descriptive)
- **H-O1 (primary):** Brier(`llm_own`) minus Brier(`ml`): interval entirely below zero, and no topic worse than `ml` by more than 0.01.
- **H-O2:** Brier(`llm_own`) minus Brier(`agent_analyst`) below zero (the best current LLM), interval entirely below zero.
- **H-O3:** Brier(`llm_own`) minus Brier(untuned Qwen3.5-4B, same prompt) entirely below zero (training helped).
- **H-O4:** `llm_own` not worse than the base rate on any topic, and at least 15% of its forecasts outside 0.3 to 0.7 (it is decisive).
- **H-O5 (cost and time):** at most 45 s per question on the runner and no parse failures in the head mode.
Reference arms: `ml`, `agent_analyst`, `agent_skills`, the stacker, `llm_local_ft`, the base rate, untuned Qwen3.5-4B. No multiplicity correction (stated). Negative results are published.

## Daily update (S5), frozen before the first live day
After the evening resolve, the questions resolved since the last update (resolutions recorded before the update starts) join a recency-weighted replay buffer; the stacking layer and the calibration maps are refitted on a rolling window of the last 14 resolved days (cheap); a small LoRA step on CPU runs only if a timing run showed it fits, else the adapter is updated weekly by the owner (H61). A candidate adapter is **promoted only if its rolling-window Brier is not worse than the current one by more than 0.003** (promote-or-keep, `own_promote.py`); every promoted day is a visible version `llm_own-r1-dYYYYMMDD` (I8: the rule, margin and window are fixed here; nothing is changed by hand because of a live result). A drift alarm (rolling Brier worse than `ml` for 7 consecutive days) opens one incident and freezes promotion until a human looks.

## Decision rule
The flag goes on only if H-O1 or (H-O2 and H-O3) hold together with H-O4 and H-O5, and the owner agrees (H60); otherwise the result is published and the forecaster stays off (or the owner overrides, recorded in DECISIONS). Going live adds `llm_own` to the pre-registered live comparison at 30 official days (`lab/prereg/live-agents-comparison.md`) as a new arm registered before its first live day. Replays alone never switch anything on (I8).

## Teacher rule
No Claude output is used for training until the owner has decided H62 (Anthropic's Usage Policy and Commercial Terms restrict training on outputs without prior authorization; quotes in SOURCES). Without it, the teacher is `ml` plus the real outcomes, and rationales are code-written from as-of data. With it, only Claude Haiku 5.5 forecasts resolved before the training cut are used, with their model and prompt version recorded per row.

## Limits
One model family, one regime, a few weeks of live data; the history replay is not the live record; the 4B model may not beat `ml` on numeric topics (a valid, published result); free GPU sessions limit training length (stages checkpoint and resume); the architecture is new (hybrid linear attention) and its training kernels on a T4 are checked in the notebooks' first cell.

## Amendment 2026-12-03: open-model teacher arm (written before any teacher run)
- **Teacher:** `Qwen/Qwen3.5-9B` at revision `c202236235762e1c871ad0ccb60c8ee5ba337b9a`, Apache-2.0 (SOURCES, 2026-12-03), run in 4-bit on the owner's free GPU, thinking off. It scores `margin = logit(YES) - logit(NO)` on exactly the student's prompt and template (one forward pass, no text, no rationale); `p_teacher = sigmoid(margin)`.
- **Leakage rule:** the teacher's pre-training may contain real prices and outcomes. The card states no knowledge cutoff, so the cutoff is set conservatively to the release, **2026-03-02**: teacher probabilities are used only for rows whose batch day is after it; earlier rows get `w_teacher = 0`. Test rows are never scored by the teacher.
- **Grid and rule:** `w_teacher` in {0, 0.2, 0.3} (with `w_out` from the existing grid and the rest on `ml`), chosen on validation. The arm is kept only if it lowers validation Brier by at least 0.002, like every other ablation; teacher Brier and calibration on validation are reported descriptively whatever they show. If the licence or revision check fails at run time, the arm is dropped; no other teacher is substituted.
- **Not changed:** the Claude teacher stays locked (H62); hypotheses H-O1 to H-O5, the splits and the decision rule are unchanged.
