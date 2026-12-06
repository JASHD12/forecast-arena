# Pre-registration: off-policy evaluation and a contextual bandit on the live record (ope-r1)

Experiment id: `ope-r1`. Registered 2026-12-06, **before the first run**. An **evaluation** of methods that choose a forecaster for
each question and of the estimators that judge such a choice from logged feedback. It writes nothing to the ledger and changes no live
forecaster (I8). It extends the replay of `bandit` (Hedge, full feedback) to the setting of experimentation platforms: **bandit
feedback**, where only the chosen forecaster's score is seen.

## Questions

- **OPE-1 (estimators).** If a log was collected by choosing a forecaster at random, how well do IPS, self-normalised IPS (SNIPS), a
  direct model (DM) and a doubly robust estimator (DR) recover the true value of another selection policy? The truth is known here
  because every forecaster answered every question (full information), so the estimators can be checked against it.
- **OPE-2 (policy).** Does a contextual bandit (disjoint LinUCB, context = question domain) that sees only the chosen forecaster's
  Brier score choose better than always using one forecaster, walking forward over the batch days of the record?

## Data (fixed now)

The public ledger (branch `ledger`) as read by `arena.scoring.core.load` on the day of the run. Arms: the forecasters that answered
**every** question of the compared set among `base_rate`, `persistence` and `ml` (so the arm set is the same for all questions).
Loss = Brier score. Context = the domain (power, weather, attention, crypto, markets), one-hot, plus an intercept. Questions are
ordered by batch day and then by id; the number of questions, days and forecasters is reported. The record is short (a few weeks), so
every interval is wide; this is a mechanism and estimator check.

## OPE-1 design

Fit the target policy pi1 (for each domain, the arm with the lowest mean Brier) on the **first half of the batch days**. On the
questions of the **second half** simulate 500 logs by choosing an arm uniformly at random (propensity 1/3, seed 0 to 499) and
recording only the chosen arm's loss. Estimate the value of pi1 (mean Brier, lower is better) with IPS, SNIPS, DM and DR (reward
model: mean logged loss per domain and arm; arm mean where a cell is empty). Report for each estimator the mean error against the
true value (bias), the root mean square error, and the true value.

## OPE-2 design

Walk forward over all questions in order with LinUCB (alpha = 0.5, ridge 1.0), updating only with the chosen arm's loss. Compare the
mean Brier of LinUCB with: the best single arm in hindsight (a reference nobody can play), each single arm, the equal mean of the
arms' probabilities (a full-information reference), and uniform random choice (mean over the 500 seeds). Paired differences use
day-block bootstrap intervals (`arena.scoring.stats.day_block_bootstrap`).

## Decision rule and claims

H-OPE1: DR has a smaller RMSE than IPS. H-OPE2: SNIPS has a smaller RMSE than IPS. H-OPE3: LinUCB has a lower mean Brier than uniform
random choice with an interval that excludes 0. Each may fail; all are published. Not claimed: that LinUCB beats the best forecaster
in hindsight, or that any estimate holds beyond this short record.

## Amendment, same day, before the registered run

A first exploratory pass over the code on the real record (no result file written) showed that DR and DM were numerically identical:
the reward model was fitted on the very log it corrects, so the correction term sums to zero. The reward model is now **2-fold
cross-fitted** (each half of the log is predicted by a model fitted on the other half). Nothing else changed.
