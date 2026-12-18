# Pre-registration: vLLM against llama.cpp for serving an open model on a CPU runner (vllm-serving-r1)

Experiment id: `vllm-serving-r1`. Registered 2026-12-01, **before any run of this benchmark**.
Evaluation only (SPEC 17): nothing here changes a live forecaster, prompt, threshold or version (I4, I8). It costs no money (no API call, no account;
S1, S2, S8) and runs only in the manually started workflow `vllm-bench.yml`.

## Why

The live open models (`llm_local`, `llm_local_ft`) run one question at a time through llama.cpp on the runner CPU (33 s per question in the fine-tuning
card). vLLM is a widely used open-source inference server (continuous batching, an OpenAI-compatible API) with an x86 CPU backend. The question is the
project's own: on identical hardware, does serving the same open model behind vLLM answer more questions per second than the live setup, and are its
answers as usable? A null or negative result is a result.

## Setup (frozen)

- **Questions:** the seeded stratified 24-question sample (`sample(items, 24)`, seed 0) of `evals/golden/power-2026-11a.jsonl`, the `llm_context`
  prompts and answer contract, greedy decoding, `max_tokens` as in `llm_local`.
- **Backend `llama`:** the live model, `LlamaCppLLM` over the pinned Q4_K_M GGUF (`qwen2.5-1.5b-instruct-q4_k_m@91cad51`), one request at a time (as the
  live job runs it); llama.cpp's own server mode is not tried (stated limit).
- **Backend `vllm`:** `vllm serve Qwen/Qwen2.5-1.5B-Instruct --revision 989aa7980e4cf806f80c7fef2b1adb7bc71aa306 --dtype bfloat16`, vLLM 0.34.0 (x86 CPU
  wheel), called through the existing OpenAI-compatible client at 1, 4 and 16 concurrent requests. The server is started and stopped inside the job.
- **Hardware:** one GitHub-hosted Linux runner (CPU only); no GPU.

## Measures

Requests per second and output tokens per second over each whole batch, per-request latency (median and 95th percentile), the share of questions that
return a parsed answer, the Brier score of the answers (descriptive: the two models differ in precision, bf16 against Q4_K_M), and the vLLM cold start
(process start to a healthy `/health`).

## Hypotheses (one run, no multiplicity correction)

- **H-S1:** vLLM at 16 concurrent requests answers at least 2 times as many requests per second as llama.cpp at one request at a time.
- **H-S2:** the share of questions with a parsed answer is at least as high on vLLM (at one request at a time) as on llama.cpp.
- **H-S3:** the vLLM cold start is under 120 seconds (model already in the Hub cache of the job).
- **H-S4 (guard, descriptive):** the Brier score of vLLM's answers is at most 0.01 worse than llama.cpp's on the same questions.

## Decision rule and limits

The result launches nothing and replaces nothing: the live open models stay on llama.cpp. Limits: one CPU runner (a few vCPUs), 24 questions, one run;
no GPU numbers; the two models differ in precision; LoRA serving on the CPU backend is not covered (the docs do not state it). All numbers are
published with the result file, negative ones included.

## Cost

None: no paid API, no account. Runner minutes only (job timeout 150 minutes; set from 60 after the first attempts showed that llama.cpp alone needs about 15 minutes for the 24 questions on the 4-vCPU runner; no vLLM result had been seen).
