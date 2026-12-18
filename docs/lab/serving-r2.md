# Serving the same questions on more engines: the llama.cpp server arm (serving-r2)

**EVALUATION: an experiment of the lab, not the live record (SPEC 17).**

Result file: `evals/results/serving-r2-llamacpp.json` (run 2026-12-05 by `serve-bench.yml`, GitHub runner: 4 vCPUs of an AMD EPYC 9V74, 15.6 GB RAM, no GPU). Pre-registration: `lab/prereg/serving-r2.md`. Only this arm was run; vLLM, SGLang, TensorRT-LLM and LiteRT-LM are still pending (owner Colab runs, H73, H75; SGLang's docs target NVIDIA GPUs, so it was not tried on the CPU runner).

| Concurrency | Answered of 24 | Requests per second | Output tokens per second | p50 latency (s) | p95 latency (s) | Brier (descriptive) |
|---|---|---|---|---|---|---|
| 1 | 23 | 0.0212 | 3.106 | 49.5 | 56.1 | 0.2168 |
| 4 | 23 | 0.1345 | 21.377 | 23.1 | 33.8 | 0.2480 |
| 16 | 24 | 0.1671 | 21.685 | 82.7 | 100.6 | 0.2574 |

- Model: `qwen2.5-1.5b-instruct-q4_k_m@91cad51`, the same file as the live open model, served by `llama-server` (Homebrew), greedy decoding, the `llm_context` prompts on the 24 frozen questions of `power-2026-11a.jsonl`.
- Cold start (process start to a healthy server): 2.0 s. Two repeats at concurrency 1 agree (|p1 - p2| at most 0.02) on 24 of 24 questions.

## Verdicts on the pre-registered hypotheses

- **H-R2-1 (4 concurrent requests give at least 1.5 times the requests per second of llama.cpp one at a time, r1: 0.035):** supported. 0.1345 / 0.035 = 3.8; against this server at concurrency 1 the ratio is 6.3.
- **H-R2-2 (parse rate at least 90 percent):** supported for this arm: 23 of 24 (95.8%) at concurrency 1.
- **H-R2-3 (Brier, descriptive):** reported above; the Brier values are not compared as a test of accuracy.

## What this does and does not show

- One run, 24 questions, one 4-vCPU CPU runner: no quality claim. The Brier differences between concurrency levels come from batching changing the decoding path of identical prompts, not from a different model.
- Throughput stops improving between 4 and 16 concurrent requests (0.1345 to 0.1671 requests per second) while the median latency more than triples (23 to 83 s): four cores are saturated.
- The first attempt of the workflow (an earlier run the same day) recorded an empty result because the model file was not downloaded; that is fixed (the workflow installs `huggingface-hub`, fails on an empty model path, and the command now writes `not_runnable` when nothing answers). The failed attempt was not committed.
- Evaluation only: nothing launches or changes in the live record (I4, I8).

Paid-call cost: US$0.00.
