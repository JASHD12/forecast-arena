# Pre-registration: retraining the power `ml` model on an AWS worker (aws-retrain-r1)

Experiment id: `aws-retrain-r1`. Registered 2026-12-04, **before any run of `arena lab aws-retrain`**.
Evaluation only (SPEC 17): nothing here changes a live forecaster, model, threshold or version (I4, I8). The
job writes a versioned artefact, its metrics and a card to a bucket and **promotes nothing**; the live champion
stays whatever the weekly job promoted. No LLM, no paid API, no account creation (S1, S2, S8). The cost is the
worker's run time; the owner's AWS cap applies. Requested by the owner on 2026-12-04 as a way to show training
a model on AWS.

## Why

The weekly job already refits and compares models on GitHub Actions. This experiment asks whether the same
training code runs on a spot-priced AWS worker at a cost small enough to matter, and whether it gives the same
answer as a local run on the same data. It is an operations and reproducibility check, not a model comparison.

## Setup (frozen)

- **Data:** public SMARD day-ahead prices through the project's own SMARD client, the same history window the
  live power domain loads. No visitor data, no other source.
- **Models:** the LightGBM challenger of `ml_power_lgbm` (tuned with Optuna, fixed seed 0, 10 trials, one fold)
  and the live-family champion of `ml_power`, both trained on days up to the cut.
- **Cut and window:** the last 28 days of history are held out; both models train on days before them.
- **Measure:** mean pinball loss of the daily-mean quantile forecasts over the held-out days (the same loss the
  tuner uses), plus training seconds and the cost per run computed from the AWS pricing page on the day of the run.

## Hypotheses (one run, no multiplicity correction)

- **H-AR1 (reproducibility):** a second run with the same seed on the same data gives the same two losses and
  the same candidate version. (Unit-tested offline; the cloud run is checked against a local run.)
- **H-AR2 (operations):** the run finishes in under 30 minutes on the smallest task size and its computed cost is
  under US$0.10.
- **H-AR3 (descriptive):** the candidate's loss is reported next to the champion's. No threshold: 28 days is too
  little to claim a difference, and nothing is promoted either way.

## Decision rule and limits

Nothing is launched or replaced. One run per month at most, started by the owner's schedule or by hand.
Limits: 28 held-out days, one seed, one data window, a different machine from the weekly job. A failed run
(source outage, too little history) is recorded as a failure with its reason; nothing is filled in (I6).
