# 15 · Serving an open model with vLLM, measured against the live llama.cpp setup

## What it is
A free, pre-registered benchmark (`lab/prereg/vllm-serving-r1.md`, card `docs/lab/vllm-serving-r1.md`). The same `llm_context` prompts, on the same 24 frozen questions, run through two serving setups on one CPU runner: the live one (llama.cpp, one question at a time) and a vLLM server (continuous batching behind an OpenAI-compatible API) at 1, 4 and 16 concurrent requests. It is evaluation only: the live open models stay on llama.cpp.

## How it works
- `arena.llm.vllm_server.VllmServer` starts `vllm serve` inside the job, waits for `/health`, records the cold start and always stops the process (no daemon is left behind). The arena talks to it with the same `OpenAICompatibleLLM` client it already uses for any OpenAI-compatible provider.
- `arena lab vllm-bench` measures requests per second, output tokens per second, latency percentiles, the share of answers that parse, and the Brier score (descriptive: bf16 against Q4_K_M). The result is a labelled `LabResult`.
- vLLM is installed only in the manual workflow `vllm-bench.yml` (pinned 0.34.0, x86 CPU build from the per-version wheel index), never in `make check`; tests use fake processes.

## What it showed (numbers are in the card and `numbers.md`)
Concurrency is where vLLM helps: at one request at a time it was about as fast as llama.cpp, at 16 concurrent requests it answered several times more requests per second, with higher latency per request. Its answers parsed as well, and the cold start landed at the 120-second rule, a hair over it.

## Why this design, and what was rejected
- **CPU, not GPU:** the project has no GPU and a GPU run needs an account and spend (S2); the comparison is of serving strategies on identical hardware, which is honest but not what a GPU server would show.
- **Evaluation only:** the daily job answers one question at a time per forecaster, so batching would not pay there today, and a heavy dependency in the live path is risk without a measured benefit.
- **Rejected:** LoRA serving (the CPU docs do not state it), replacing llama.cpp live, a GPU benchmark on rented hardware.

## The ten questions an interviewer is most likely to ask
1. **What is vLLM and why use it?** An inference server whose continuous batching and paged KV cache keep the hardware busy when many requests arrive at once; it exposes an OpenAI-compatible API.
2. **What did you measure and against what?** Throughput, latency percentiles, parse rate and Brier on the same 24 questions, against the live llama.cpp setup, on the same CPU runner.
3. **Did it win?** On throughput at 16 concurrent requests, clearly; at one request at a time, about even. The cold-start rule was missed by a hair. The result file has the exact numbers.
4. **Why does batching help so much on CPU?** Decoding is memory-bound: serving several sequences in one pass reuses the same weights read from memory, so tokens per second rise with concurrency until compute saturates.
5. **Why not switch the live models to vLLM?** The live job asks one question at a time per forecaster, so the gain would not appear; it would add a heavy dependency and a failure mode to the daily run. A switch needs a design that answers several questions at once and a new pre-registration.
6. **Is the comparison fair?** Same prompts and questions and hardware, but different precision (bf16 against 4-bit) and llama.cpp measured sequentially, as the live job runs it; both are stated limits, and the Brier comparison is descriptive.
7. **How did you keep the benchmark honest?** Pre-registered rules before any run, one result file validated against a schema, the failed first attempts documented, and no rule changed after seeing numbers (only the job timeout, before any vLLM measurement).
8. **What went wrong on the way?** The docs' wheel URL returned 404, then the server binary was not on the PATH, then CPU requests exceeded a default 60-second client timeout; each was fixed and recorded, and the run stopped at three attempts by rule.
9. **How would a GPU change the picture?** Absolute numbers would rise by orders of magnitude and the gap at concurrency would widen; quantised serving and LoRA adapters would become relevant. It would need the owner's account and spend, so it is a documented possibility, not a result.
10. **What would you do next?** Decide whether any forecaster could batch questions (the agents make several sequential calls, so it is not obvious), and only then test vLLM in the live design.
