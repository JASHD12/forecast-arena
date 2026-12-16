# Pre-registration: open-weights models through Hugging Face Inference Providers against Claude Haiku 5.5 (hf-open-r1)

Experiment id: `hf-open-r1`. Registered 2026-12-16, **before any call to these models**.
Evaluation only (SPEC 17): nothing here changes a live forecaster, prompt, threshold or version (I4, I8). It runs only in the manually started workflow
`hf-open-eval.yml` (T588), with the repository secret `ARENA_HF_INFERENCE_TOKEN` sent to `router.huggingface.co` only, under a hard cap of **US$0.80**,
paid from the US$2 monthly compute credit of the owner's Hugging Face PRO plan with automatic recharge off (H101; `CLAUDE.md` approval 11). The cost is
counted against that credit (`hf-*.json` results, `arena.hub.open_eval.check_hf_budget`), not against the US$6.50 lab limit.

## Why

Hiring managers for ML roles ask whether a team can pick an open-weights model and know what it costs in quality against a closed one. The project can
answer that on its own frozen questions: three open-licence models, chosen by a rule written before any call, against the Claude model that the live
`llm_context` forecaster uses, on exactly the same questions. A null or negative result is a result.

## Selection rule (applied once, 2026-12-16; inputs saved in `lab/prereg/hf-open-r1-candidates.json`)

1. From `GET https://router.huggingface.co/v1/models` (public, read 2026-12-16): text in and text out; reasoning not mandatory; at least one provider with
   status `live` and a context of at least 16,384 tokens; on the cheapest such provider (by output price, then input price, then name) at most
   US$0.30 per million input and US$1.00 per million output tokens.
2. From `GET https://huggingface.co/api/models/<id>`: licence `apache-2.0` or `mit`; the repository last changed **before 2026-11-01**, the first batch
   day of the earliest golden set used (so the weights cannot have been trained on an answer); a parameter count is published.
3. Not a model made for another job: no id containing `Coder`, `Guard`, `VL`, `Vision` or `UI-TARS`.
4. Order by parameter count, largest first; keep the first model of each maker (the part of the id before `/`); take the first three.

Result (frozen; the router call names the provider with `model:provider`):

| Model | Provider | Licence | Parameters | Hub commit | USD per 1M in / out | Extra request field |
|---|---|---|---|---|---|---|
| `deepseek-ai/DeepSeek-V4.1-Flash` | relace | MIT | 763,205,315,794 | `314113f8a7dadb388215396ba5fbee2c610a04d6` | 0.15 / 0.20 | `reasoning_effort: none` (listed by the provider) |
| `Qwen/Qwen3-235B-A22B-Instruct-2507` | deepinfra | Apache-2.0 | 235,093,634,560 | `ac9c66cc9b46af7306746a9250f23d47083d689e` | 0.09 / 0.55 | none (no reasoning mode) |
| `zai-org/GLM-4.7-Flash` | cloudflare | MIT | 31,221,488,576 | `7dd20894a642a0aa287e9827cb1a1f7f91386b67` | 0.0605 / 0.40 | none (reasoning on by default; its off switch is not documented in the listing, so it is left as served) |

The router serves the provider's deployment; the Hub commit records what existed at selection, not a revision the provider is bound to. If a provider
no longer serves a model when the run starts, that model is recorded as `not_runnable` with the router's answer; no substitute is picked.

## Setup (frozen)

- **Questions:** exactly the questions of the two Claude Haiku 5.5 `llm_context` comparator runs, read from their committed result files (pinned by
  SHA-256 in `arena.hub.open_eval.COMPARATORS`): `power-2026-11a.jsonl`, all 90 questions (`eval-20261129T105754.json`), and
  `replay-weather-attention-2026-11-25.jsonl`, the 120 questions of `eval-20261129T110756.json`. 210 questions per model, 630 calls at most.
- **Arm:** `llm_context` with the live prompt files, temperature 0, at most 4,096 output tokens (the comparator used 1,024 without thinking; the larger
  cap only keeps a reasoning model from being cut off; truncations are counted as parse failures).
- **Order:** sets in the order above, models in the table's order, questions in golden-file order; one shared US$0.80 cap. A call the cap cannot cover
  becomes a `budget_exhausted` skip and is never replaced by a number (I6); skipped questions leave the paired comparisons.
- **Comparator:** the Haiku `llm_context` probabilities in the two files above. Base rate: the golden items' own base rate.

## Hypotheses (Holm correction over the three models, per hypothesis)

- **H-O1 (non-inferiority):** for a model, its Brier minus Haiku's Brier on the questions both answered has the upper end of the paired day-block
  bootstrap 95% interval (10,000 resamples, seed 0, both sets pooled, day = batch day within set) below **+0.010**.
- **H-O2 (skill):** the model's Brier minus the base rate's Brier has a paired day-block interval entirely below zero.
- **H-O3 (reliability):** parse failures and refusals at most 2% of the model's calls.
- **Cost:** dollars per 1,000 answered questions, from the usage the router reports, against Haiku's at its list price on the same questions. Reported,
  not tested.

## Decision rule (fixed now)

No model goes live from this result. A model meeting H-O1 and H-O3 is named on the Lab page as a candidate for a later, separately pre-registered live
arm (experimental, outside the headline board, SPEC L1); that needs the owner's decision. Otherwise the result is published as found.

## What this does not claim

One run, two sets, 210 questions: the intervals are wide. The open models are reached through third-party providers whose deployment (quantisation,
serving stack) is theirs and may change. The outputs are not used to train any model. Nothing here is advice.
