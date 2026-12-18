# Serving an open model with vLLM against llama.cpp (CPU runner)

**EVALUATION: an experiment of the lab, not the live record (SPEC 17).**

Result file: `evals/results/lab-vllm-serving-r1.json`, created 2026-11-30T19:52:27.418811+00:00.

Why companies use it: vLLM is a widely used open-source inference server (continuous batching, an OpenAI-compatible API); whether it beats the one-question-at-a-time llama.cpp setup on a CPU runner is the test. (vllm-docs)

| Variant | Questions | Brier |
|---|---|---|
| llama / c1 | 24 | 0.2498 |
| vllm / c1 | 24 | 0.2321 |
| vllm / c4 | 24 | 0.2321 |
| vllm / c16 | 24 | 0.2321 |
| vllm / startup | - | - |


- 24 frozen questions of `power-2026-11a.jsonl`, the `llm_context` prompts and answer contract, greedy decoding; llama.cpp one request at a time (as in the live job), vLLM at 1, 4, 16 concurrent requests.
- Throughput is requests answered per wall-clock second over the whole batch; latency percentiles are per request; the cold start is the time from process start to the first healthy answer of `/health`.
- Versions: vllm `0.34.0+cpu`; llama-cpp-python `0.3.36`; vllm model `Qwen/Qwen2.5-1.5B-Instruct@989aa79`; llama model `qwen2.5-1.5b-instruct-q4_k_m@91cad51`.

## What this does and does not show

- One CPU runner (a few vCPUs, no GPU): absolute numbers are small and not what a GPU server would show; the comparison is of serving strategies on identical hardware.
- The models differ in precision (bf16 in vLLM, Q4_K_M in llama.cpp), so Brier scores are descriptive, not a test of accuracy.
- llama.cpp is measured sequentially because the live job runs it that way; its own server mode was not tried.
- Evaluation only: nothing launches or changes in the live record (I4, I8).

Paid-call cost: US$0.00.
