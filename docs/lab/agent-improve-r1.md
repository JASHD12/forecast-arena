# A gated improvement loop for the agent forecaster's system prompt

**EVALUATION: an experiment of the lab, not the live record (SPEC 17).**

Result file: `evals/results/lab-agent-improve-r1.json`, created 2026-12-05T19:46:28.674580+00:00.

Why companies use it: Companies close the loop from traces to a changed agent; here a change is accepted only if it beats the current prompt on questions it was not found on. (openai-agent-improvement-loop)

| Variant | Questions | Brier |
|---|---|---|
| train_current | 90 | 0.2016211111111111 |
| validation_current | 90 | 0.13410111111111112 |
| test_current | 0 | - |
| test_candidate | 0 | - |

- validation iteration 1: invalid_proposal.
- validation iteration 2: invalid_proposal.
- validation iteration 3 (v10): rejected; candidate minus current Brier +0.0041, 95% interval [-0.0049, +0.0131] over 90 questions (interval includes zero). Brier difference +0.0041 is not at most -0.005. interval upper bound +0.0131 is not below 0.005.

- No proposed prompt passed the validation gate; the test set was not used. (no candidate passed the gate)
- iterations: 3; invalid proposals: 2; stop: no candidate passed the gate
- Evaluation on frozen sets, not a live score (I4). The live agent is unchanged (I8).

## What this does and does not show

- 90 validation questions over 15 days cannot resolve small effects; the gate is conservative.
- Up to three candidates are looked at on the same validation set; the test set is a different topic family.
- One model, replayed tools only (no news, Wikipedia or retrieval); provider sampling noise remains.

Paid-call cost: US$0.18.
