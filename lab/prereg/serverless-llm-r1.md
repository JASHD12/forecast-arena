# Pre-registration: our own open model served from AWS Lambda (serverless-llm-r1)

Experiment id: `serverless-llm-r1`. Registered 2026-12-04, **before any run of `arena lab lambda-bench`**.
Evaluation only (SPEC 17): nothing here changes a live forecaster or the ledger (I4, I8). The function has no
public URL, takes no visitor input and is invoked only by `llm-lambda-bench.yml` with the public golden
questions. No paid LLM API: the model is the pinned open model of `arena.llm.local` (Qwen2.5-1.5B-Instruct,
Q4_K_M GGUF, revision `91cad51`), baked into an arm64 Lambda container image. Requested by the owner on
2026-12-04 as a way to show serving our own model on AWS.

## Why

`serving-r2` measured llama.cpp on a GitHub runner, and `haiku-bedrock-r1` measured a managed model. This
asks what the same open model costs and how fast it answers when it runs as a function that scales to zero.

## Setup (frozen)

- **Function:** arm64 container image, 3,008 MB memory (see the amendment below), 300 s timeout, no reserved concurrency (see the amendment), no Function URL.
- **Questions:** the 24 of `evals/golden/power-2026-11a.jsonl`, the same prompt (`LLMContext`) and answer grammar
  as `vllm-serving-r1` and `serving-r2`, one request at a time, after one unrecorded warm-up call.
- **Recorded:** parse rate, p50 and p95 seconds per answer, Init Duration and model load seconds of the cold start,
  billed GB-seconds from Lambda's own REPORT lines, and the Brier score (descriptive only).
- **Cost:** billed GB-seconds times the Lambda price read from the AWS pricing page on 2026-12-04. The Arm rate did
  not render there, so the file uses the x86 rate and says that it is an upper bound. The free tier is ignored.

## Hypotheses (one run, no multiplicity correction)

- **H-SL1 (feasible):** the image builds, the function loads the model and answers 24 of 24 questions with a
  valid probability (parse rate 1.0). If it cannot run (image or memory limit, timeout), the result is
  `not_runnable` with the reason; nothing is estimated (I5).
- **H-SL2 (cost):** the computed upper-bound cost is under US$0.10 for the 24 answers and the run, and the file
  states cost per 1,000 answers next to the Bedrock Haiku figure of `haiku-bedrock-r1`.
- **H-SL3 (latency, descriptive):** p50 per answer and the cold start are reported next to the runner result of
  `serving-r2`. No threshold.

## Decision rule and limits

One benchmark run after the owner applies the stack; a repeat only after a change to the image. Nothing is
promoted. Limits: one model size, one memory setting, 24 questions, one region, one day of measurement; Lambda
CPU depends on memory and on shared hardware. A failed run is recorded as failed with its reason (I6).

## Amendment 2026-12-05 (before any run)
The setup first said 4,096 MB. The first apply was refused by Lambda: this account's memory limit is 3,008 MB
(`MemorySize ... less than or equal to 3008`), although the documentation lists 10,240 MB for accounts with
raised quotas. Memory is now 3,008 MB, about 1.7 vCPU instead of 2.3. No question was answered at 4,096 MB, so
nothing about the results has been seen. The recorded memory in the result file is the one actually used.

The same apply showed that this account's concurrency quota is 10, and Lambda refuses any reservation that would
leave fewer than 10 unreserved. The function therefore has no reserved concurrency. The benchmark sends one request
at a time, so it never runs more than one copy at once; cost stays bounded by the 300 s timeout, 24 questions and
the account budget.

