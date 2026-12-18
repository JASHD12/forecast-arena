# 26. Judging a new policy from old logs (ope-r1)

## What it is
A forecast-selection policy (which forecaster to trust for which question family) can be judged from logs of another policy, without running it live. The lab study `ope-r1` does this with inverse-propensity weighting (IPS), self-normalised IPS (SNIPS), a direct model (DM) and a doubly robust estimator (DR), and checks each against the true value, which the ledger gives because every arm answers every question. It also runs a contextual bandit (disjoint LinUCB). It is an evaluation, not the live record (I4). Numbers: `evals/results/lab-ope-r1.json`, card `docs/lab/ope-r1.md`.

## How it works
1. Only questions answered by base_rate, persistence and ml count. The first half of the days fits the target policy (best arm per domain); the second half is the evaluation set.
2. A simulated logging policy picks one arm uniformly at random per question and reveals only that arm's Brier loss. The estimators see only that.
3. IPS reweights the observed loss by 1/propensity. SNIPS divides by the sum of weights. DM fits a reward model. DR uses the reward model and corrects it with IPS residuals; the reward model is cross-fitted in two folds so it never scores its own training rows (amended in the prereg before the registered run).
4. Because the ledger holds all arms, the true value of the target policy is known (0.1492 mean Brier) and bias and RMSE are measured.

## Why this way, and what was rejected
Real logging policies are rarely uniform; we chose a uniform simulator so the propensity is known exactly and the check is clean. Not built: a live bandit that changes what is published (I8).

## What the result says
DR (RMSE 0.0124) and SNIPS (0.0127) beat IPS (0.0167), as registered. DM had the lowest RMSE (0.0118): with only three arms and a simple reward model the direct model is already good, so DR's advantage is not shown here. LinUCB beat uniform random by 0.057 Brier but not the best single arm (ml alone 0.138 vs 0.147), because it must explore.

## Ten questions
1. Why is IPS unbiased? Expectation of loss/propensity under the logging policy equals the new policy's value, if propensities are positive.
2. Why is its variance high? Weights 1/propensity are large for rare actions.
3. What does SNIPS trade? A small bias for lower variance.
4. Why is DR called doubly robust? It is consistent if either the reward model or the propensities are right.
5. Why cross-fit? A reward model scored on its own training rows makes DR collapse into DM.
6. Why could we validate here when companies usually cannot? All arms answer every question, so the truth is known.
7. Why did DM win on RMSE? Three arms, smooth reward; its bias is small.
8. Why is LinUCB worse than ml alone? Exploration costs loss on a short record.
9. What would a real deployment need? Logged propensities, and overlap between old and new policy.
10. What stops this from tuning the live record? Evaluation only; any live change is a new flag-off version (I8).
