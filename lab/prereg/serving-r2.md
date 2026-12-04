# Pre-registration: serving the same questions on more inference engines (serving-r2)

Experiment id: `serving-r2`. Registered 2026-12-04, **before any run of `arena lab serve-bench`**.
Evaluation only (SPEC 17): nothing here changes a live forecaster, prompt, threshold or version (I4, I8).
No paid API and no account are used (S1, S2, S8). Extends `vllm-serving-r1`; the live open models stay on llama.cpp.
Engine flags are from the official documentation read on 2026-12-04 (`docs/SOURCES.md`, "Serving engines").

## Why

r1 compared vLLM with llama.cpp on a CPU runner (about 8.8 times the throughput at 16 concurrent requests, cold start exactly at its limit) and did not try llama.cpp's own server mode. This round adds the engines a reader would ask about, and a new open model, and says plainly which ones cannot run on the hardware at hand.

## Setup (frozen)

- **Questions and contract:** the same seeded stratified 24 questions of `evals/golden/power-2026-11a.jsonl`, the `llm_context` prompts and the SPEC 9.2 answer contract, as r1. A parse failure is counted, never filled in (I6).
- **Arms and hardware** (each arm states its hardware in its result; an arm that cannot start records `not_runnable` with the reason and nothing is estimated, I5):
  1. `llamacpp-server`: `llama-server` (continuous batching, 4 slots, prompt cache on by default) with the r1 GGUF, GitHub CPU runner, concurrency 1, 4 and 16.
  2. `sglang`: only if its documentation states a CPU path for the runner at the time of the run (the pages read on 2026-12-04 list `cpu` as a device but target NVIDIA GPUs); otherwise run by the owner on the Colab GPU of H73.
  3. `vllm`, `trtllm`: GPU arms run by the owner on Colab (H73). TensorRT-LLM lists A100 and not T4 or L4 as supported; on an unsupported GPU the result is `not_runnable`.
  4. `litertlm-qwen4-35b-a3b`: LiteRT-LM serving `litert-community/Qwen4-35B-A3B` (`litert-lm serve`, CPU backend, then one recorded GPU attempt) in the Colab notebook of T487 (H75). Model-card minimums: 32 GB RAM for CPU, 24 GB for a GPU; the notebook measures RAM and GPU first and stops with `not_runnable` below them. It is a different, much larger model than the other arms: it is compared on usability (below), not on speed against the 1.5B model.
- **Decoding:** as stated per arm in the result; LiteRT-LM documents no seed or sampling option, so its determinism is measured (H-LR2), not assumed.

## Measures

Requests per second and output tokens per second per batch, median and 95th percentile latency, the share of parsed answers, the Brier score (descriptive), the cold start, the agreement of two repeats at concurrency 1, and the measured hardware (RAM, CPUs, GPUs).

## Hypotheses (one run per arm, no multiplicity correction)

- **H-R2-1 (`llamacpp-server`):** at 4 concurrent requests it answers at least 1.5 times as many requests per second as llama.cpp one at a time (r1: 0.035 a second).
- **H-R2-2 (every arm that runs):** parse rate at least 90 percent.
- **H-LR1 (`litertlm`):** parse rate at least 90 percent on the 24 questions.
- **H-LR2 (`litertlm`):** two repeats at concurrency 1 agree (|p1 - p2| ≤ 0.02) on at least 90 percent of the questions.
- **H-R2-3 (guard, descriptive):** Brier score reported per arm; for `litertlm` only on questions resolved after 2026-12-04, because the model's training cutoff is not stated (I3). Contaminated questions are reported separately, never mixed in.
- Cold start and latency are reported with no threshold.

## Decision rule and limits

Nothing is launched or replaced. Limits: one run per arm, 24 questions, different hardware per arm (never compared as if equal), a larger model in the LiteRT-LM arm, no quality claim from 24 questions. Negative and `not_runnable` results are published with the result files.

## Cost

None: no paid API. Colab usage is the owner's decision (H73, H75); the agent never pays or signs up.
