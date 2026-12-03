# 17 · Our own trained LLM forecaster (`llm_own`)

Research project, not advice.

## What it is
A small open model (Qwen3.5-4B, Apache-2.0) is adapted in three stages on free GPU notebooks the owner runs: **M** continued pre-training on domain text, **S** supervised training with a probability head, **R** optional reinforcement learning with the negative Brier score as reward. It then forecasts as an experimental forecaster, flag off until its pre-registered gate is read.

## How it works
- **Probability head.** The model is not asked to write a number. We read the logits of `YES` and `NO` after the prompt: `margin = logit(YES) - logit(NO)`, so `p_model = sigmoid(margin)`. One forward pass, no parse failures, fast on a CPU.
- **Residual analyst.** The prompt carries the `ml` probability, the base rate, the reference estimate and the peers' forecasts. The final forecast is `sigmoid(a*logit(p_model) + b*logit(p_ml) + c)`, with `a, b, c` fitted per topic on validation days only, so it can always fall back to `ml`.
- **Soft targets.** Target = `w_out*outcome + w_ml*p_ml (+ w_teacher*p_teacher)`. The outcome term stops it copying teacher errors.
- **No leakage.** Splits are by day blocks; the corpus and datasets refuse any item on or after their cut; the test sets are the three frozen replay sets.
- **Daily update.** Promote or keep: a new adapter is used only if its rolling-window Brier is not worse than the current one by more than 0.003; a drift alarm freezes promotion.

## The training data (`arena lab own-dataset`)
Rows are replayed mornings: the same prompt the live forecaster will see (question, `ml` probability, base rate, digested numbers, stored data), the outcome, and a weight that is higher where `ml` was wrong or near 50%. Power uses a walk-forward `ml` (refit every 91 days, only on earlier days); crypto and currencies use the unfitted production models. The three frozen comparison sets are the `test` file and their days never enter train or validation. Weather and attention have no replayable history (past DWD forecasts are not archived), which is stated, not hidden. Rows without an `ml` probability are dropped and counted, never filled.

## The teacher (optional arm)
Distilling from Claude, OpenAI or Gemini outputs is restricted by their terms and costs money, so the teacher is an open model whose licence has no output restriction: **Qwen3.5-9B** (Apache-2.0, revision pinned). It scores the same prompt the student sees, in one forward pass, and gives only a probability (no rationale text, so no room for hindsight). Its pre-training may contain real prices from before its release, so its labels are used only for rows after 2026-03-02. It is an ablation: kept only if it lowers validation Brier by at least 0.002; a 9B model reading the same numbers may add nothing, and that is reported.

## Why this way, and what was rejected
From-scratch pre-training (impossible at this budget); imitating Claude's reasoning text (the earlier fine-tune answered near 50%); training on Claude outputs (Anthropic's terms restrict it without authorisation, so the teacher is locked until the owner decides H62); a 4-bit export without measuring (the earlier export lost the gain).

## Ten questions an interviewer may ask
1. **Why not pre-train from scratch?** It needs thousands of GPUs; the honest scope is mid-training and post-training of an open model.
2. **Why a probability head instead of text?** One forward pass, no parse failures, and it trains directly on a proper scoring rule.
3. **Why the stacking layer?** It guarantees a fallback to `ml` and only adds value where the model has signal; it is fitted on validation only.
4. **How do you prevent leakage?** Day-block splits, cut checks in code, frozen test sets, and a planted-future test.
5. **Why is RL last?** The earlier lab showed little gain from preference training; RL on a text probability can worsen calibration, so gate R can discard it.
6. **Why is the Claude teacher locked?** Anthropic's usage terms restrict using outputs to train other models without authorisation; the owner decides (H62), the agent does not interpret the terms.
7. **How is it updated daily without tuning on the live record?** The algorithm, window and margin are frozen in the pre-registration; each day's adapter is a visible version.
8. **What would count as success?** Brier below `ml` with a day-block 95% interval entirely below zero on the test sets and no topic worse by more than 0.01.
9. **What if it fails?** The negative result is published and the flag stays off; that is a valid result.
10. **What does it cost?** Zero: free notebooks, CPU runner, no paid call.
11. **Why not distil from Claude, GPT or Gemini?** Their terms restrict training other models on their outputs and the calls cost money; an Apache-2.0 open model avoids both, and the owner decides on the closed ones.
