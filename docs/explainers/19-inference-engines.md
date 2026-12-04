# Explainer 19 · Inference engines: paged KV, prefix caching and the simulator

Phase: Part 8 of the backlog (T477 to T479, T487). Owner request 2026-12-04, from the post "Building an LLM inference engine" (Eason Huang, 2026-11-20, https://easonhuang.dev/blog/llm_inference_engine). The post builds a small engine for one 0.6B model in ten steps; its benchmark numbers are the author's own single runs and are background only. Nothing here touches the live record (I4, I8).

## What was built

- `arena.lab.engine_sim`: a deterministic **simulation, not a measurement**. A block allocator (paged KV cache), a token-budget scheduler (decodes first, then chunked prefill) and three prefix-cache policies: none, `hash_chain` (vLLM style: only full blocks, each keyed by its parent block's key and its own tokens) and `radix` (SGLang style: the longest shared prefix at token granularity). It counts tokens and blocks; it never times anything.
- `arena lab engine-sim`: runs it on the project's real `llm_context` prompts (system prompt plus the filled user prompt of 24 golden questions), with a stated proxy tokenizer (4 characters per token) and an assumed 100 output tokens. Result: `evals/results/engine-sim-r1.json`.

## What it says on our prompts (simulation)

The prompts share a long system prompt and the same template, so a prefix cache could skip about 19 percent (hash chain, 16-token blocks) to 20 percent (radix) of the prompt tokens of the 24-question batch. The block counts show a cost: a cache that keeps shared blocks alive holds more memory than no cache at all, and this model never evicts. These are token counts, not seconds: whether the saving matters depends on the engine, the hardware and how prefill compares with decode (the measured vLLM run on a CPU runner, `docs/lab/vllm-serving-r1.md`, is dominated by decode).

## How the ten optimisations of the post map to this project

1. Static batching: not used; the live job sends one request at a time to llama.cpp.
2. KV cache: always on in llama.cpp and vLLM.
3. Continuous batching: the reason vLLM served 16 concurrent requests at 0.31 requests a second against 0.035 sequential on llama.cpp (vllm-serving-r1).
4. Chunked prefill with a token budget: modelled in the simulator (`token_budget`).
5. FlashAttention: an engine kernel; not modelled.
6. Paged KV cache: modelled (`BlockAllocator`).
7. Prefix caching: modelled in two styles; our shared system prompt is the case it helps.
8. CUDA graphs, 9. overlap scheduling, 10. `torch.compile`: GPU launch-overhead optimisations; not modelled and not testable on the CPU runner.

## What was rejected

A timing model (it would invent numbers, I5); eviction policies (a study of its own); a GPU simulator.

## Ten questions an interviewer may ask

1. **Why simulate instead of measure?** CPU runners cannot show GPU effects, and a simulation of token counts is exact and free; it says what could be saved, not what is.
2. **What is paged KV cache?** The cache is a pool of fixed-size blocks; a sequence owns a list of them, so memory is not fragmented and prefixes can be shared by reference counting.
3. **How does vLLM's prefix cache differ from SGLang's?** vLLM keys full blocks by a hash chain; SGLang keeps a radix tree and matches at token level, so a prefix that ends mid-block still counts (the simulator shows 6 versus 4 tokens saved in its test).
4. **Why are decodes scheduled before prefill?** They are one token each and keep time to next token low; prefill takes the remaining token budget in chunks.
5. **What does chunked prefill fix?** A long prompt no longer blocks every decode for its whole duration.
6. **What does the proxy tokenizer cost in accuracy?** Token counts are approximate (4 characters per token); hit rates depend on where real token boundaries fall.
7. **Why does the cached case use more blocks?** The cache holds the shared blocks after their requests finish; a real engine evicts them when the pool is full, which this model does not do.
8. **Does a 20 percent prefill saving mean 20 percent faster?** No; it depends on how much of the time is prefill, which is small for our 100-token answers.
9. **Could this change a forecast?** No; nothing here is a forecaster. A serving engine change would be a model-version change measured by the pre-registered serving study (T479).
10. **What would you do next?** Pre-register the serving comparison across engines (`lab/prereg/serving-r2.md`), run what a CPU runner can run, and leave GPU engines (TensorRT-LLM) to the owner's Colab runs.
