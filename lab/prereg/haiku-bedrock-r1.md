# Pre-registration: Claude Haiku 5.5 on Amazon Bedrock (EU profile) against the same model on the Anthropic API (haiku-bedrock-r1)

Experiment id: `haiku-bedrock-r1`. Registered 2026-12-04, **before any call to this model through Bedrock**.
Evaluation only (SPEC 17): nothing here changes a live forecaster, prompt, threshold or version (I4, I8). It runs only in the manually started workflow
`ergo-eval.yml` (its `model_id` input; the file keeps its name), keyless (GitHub OIDC), under a hard token cap, and its cost is counted in the AWS
column of `LAB_BUDGET.md`. The AWS account and the US$10 monthly cap are the owner's. Requested by the owner on 2026-12-04 after Amazon Ergo was refused
for the account ("not available for this account", HUMAN_TODO H76); `ergo-r1` stays registered and unrun, it is not edited or replaced.

## Why

The project's AWS path needs one model that actually answers. Claude Haiku 5.5 is the cheap model the live `llm_context` forecaster already uses through
the Anthropic API. The question here is narrow and operational, not a new model comparison: does the **same model through a second route** (Bedrock
Converse, EU geo profile `eu.anthropic.claude-haiku-5-5`, called from `eu-north-1`, routing inside the EU) forecast the same questions as well, parse as
reliably and cost about the same? A null or negative result is a result.

## Leakage rule (I3), fixed now

Claude Haiku 5.5 has a stated knowledge cutoff of **June 2026** (Bedrock model card read 2026-12-04, `docs/SOURCES.md`). Only golden items whose batch
day is **after 2026-06-30** count, in every arm. `power-2026-11a` and `replay-weather-attention-2026-11-25` qualify; `replay-crypto-markets-history` is
**not used**.

## Setup (frozen)

- **Sets and sample:** the seeded stratified sample of the two sets above (`--limit 24` per set, seed 0, the same items for every arm).
- **Arms:** `llm_context` with `eu.anthropic.claude-haiku-5-5` through Bedrock (temperature 0, 1,024 output tokens) against the same arm with
  `claude-haiku-5-5` through the Anthropic API (existing result files, same items, or a re-run through the Anthropic API under the Anthropic lab cap
  if the files do not cover the same items), the replayed `ml` probabilities and the base rate. The `agent` arm is not part of this registration.
- **Access:** Bedrock Converse API through `arena.llm.bedrock_converse`; credentials from the OIDC role of the GitHub environment `aws`.
- **Spend cap:** `--max-tokens 200000` per run by default (at most about US$0.10 at US$0.50 per million output tokens); the workflow never accepts more
  than 1,500,000. The price used for the cost column is the Anthropic list price (an assumption for a Bedrock geo profile, said in the result).

## Hypotheses (one run, no multiplicity correction)

- **H-HB1 (same quality):** Bedrock `llm_context` Brier minus Anthropic-API `llm_context` Brier has a paired day-block 95% interval inside
  (-0.01, +0.01).
- **H-HB2 (reliability):** parse failures at most 2% of answers and no access or throttling error in the Bedrock arm.
- **H-HB3 (cost, descriptive):** cost per 1,000 answered questions with the price table used, next to the AWS bill for the run when the owner has it.

## Decision rule (fixed now)

If H-HB1 and H-HB2 are met, Bedrock is recorded as a working second route for the AWS path (the optional Ask API may use this model if the owner
decides; nothing goes live from a result alone). Otherwise the result is published as it is. A model other than Haiku 5.5 needs its own registration.

## What this does not claim

No claim about Amazon Ergo (still blocked, H76). No claim that the Bedrock price equals the Anthropic list price. Outputs are not used to train any model.
