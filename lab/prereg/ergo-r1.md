# Pre-registration: Amazon Ergo on Amazon Bedrock against the current Claude forecaster (ergo-r1)

Experiment id: `ergo-r1`. Registered 2026-12-03, **before any call to Amazon Ergo**.
Evaluation only (SPEC 17): nothing here changes a live forecaster, prompt, threshold or version (I4, I8). It runs only in the manually started workflow
`ergo-eval.yml`, keyless (GitHub OIDC), under a hard token cap, and its cost is counted in its own AWS column of `LAB_BUDGET.md`, not mixed with the
Anthropic spend. The AWS account and the US$10 monthly cap are the owner's (HUMAN_TODO H65).

## Why

Amazon Ergo-1.0 (Amazon Frontier Model Research; Bedrock model card read 2026-12-03, `docs/SOURCES.md`) is a 1.1-trillion-parameter mixture-of-experts model
with 55 billion active parameters, priced at US$1.00 per million input and US$3.00 per million output tokens (global profile). The project's question is
its own: can a second model family, reached through a second cloud, forecast the same daily questions as well as the current Claude forecaster, at what
cost per question, and does it parse as reliably? A null or negative result is a result.

## Leakage rule (I3), fixed now

Ergo's stated knowledge cutoff is **May 2026**. Only golden items whose batch day is **after 2026-05-31** count, in every arm. `power-2026-11a` and
`replay-weather-attention-2026-11-25` qualify. `replay-crypto-markets-history` is **not used** (it includes items before the cutoff). A model that was
trained on the answer would look skilled for the wrong reason.

## Setup (frozen)

- **Sets and sample:** the seeded stratified sample of the two sets above (`--limit 24` per set, seed 0, the same items for every arm).
- **Arms:** `llm_context` and `agent` with Ergo (`global.amazon.ergo-1.0`, reasoning effort `low`, temperature 0, 1,024 output tokens), against the same
  two arms with the Claude model of the earlier replays (existing result files, same items), the replayed `ml` probabilities and the base rate.
- **Access:** Bedrock Converse API through `arena.llm.bedrock_converse`; credentials from the OIDC role of the GitHub environment `aws`.
- **Spend cap:** `--max-tokens 200000` per run by default; the workflow never accepts more than 1,500,000 (at most US$4.50 at the output price). The
  estimate is read from the first run's token use before any larger run.

## Hypotheses (one run, no multiplicity correction)

- **H-E1 (non-inferiority and cost):** Ergo `llm_context` Brier minus Claude `llm_context` Brier is below +0.005 (upper end of the paired day-block 95%
  interval below +0.005) **and** the cost per 1,000 answered questions is lower.
- **H-E2:** Ergo `agent` Brier minus `ml` Brier has a paired day-block 95% interval entirely below zero.
- **H-E3:** parse failures at most 2% of answers in the Ergo arms.

## Decision rule (fixed now)

Ergo becomes an experimental forecaster `llm_ergo` (flag off, outside the headline board and the ensemble, SPEC L1) only if **H-E1 and H-E3** are met, and
it goes live only by the owner's decision. Otherwise the result is published and Ergo stays a lab arm. A result alone launches nothing.

## What this does not claim

Ergo's outputs are **not used to train any model** until the AWS Service Terms have been read for that use (open item in H62's list). The downloadable
open weights (`Amazon-FMR/Ergo`) are out of scope: 1.1 trillion parameters fit no free or US$10 hardware, and the page names no licence for the weights.
Bedrock batch inference for the `llm_context` arm is a planned cost saver (T466) and is not part of this registration until its input format is verified.
