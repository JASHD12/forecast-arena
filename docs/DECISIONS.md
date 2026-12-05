
## 2026-12-04 · Serverless llama.cpp on Lambda is an evaluation arm (T495)
Context: the owner asked for our own model served on AWS without an EU data-protection review. Decision: the pinned open model runs in an arm64 Lambda container, reached only by a manual workflow with the public golden questions (no Function URL, no API Gateway, no visitor input). Memory 3,008 MB (the account's Lambda limit; 4,096 failed on the first apply, 2026-12-05), no reserved concurrency (this account has a quota of 10, so Lambda refuses a reservation) with cost bounded by no public URL, a 300 s timeout and sequential calls. Cost is computed from billed GB-seconds at the x86 price, an upper bound. Alternatives: SageMaker endpoint (hourly cost, GPU quota), Fargate service (always-on, load balancer): rejected. Switch `enable_llm_lambda` is false by default.

## 2026-12-05 · The serverless image is built without native CPU flags (T495)
Context: the first benchmark call failed with `Runtime.ExitError ... illegal instruction`: llama.cpp had been compiled with `-march=native` on the GitHub arm runner and Lambda runs on a different Graviton generation. Decision: `CMAKE_ARGS=-DGGML_NATIVE=OFF` in `Dockerfile.llm_lambda` (generic arm64 with NEON; somewhat slower than a native build). Nothing was learned about answers or Brier before this change (0 of 24 were answered), so it is a build fix, not tuning on the result (I8). The failed run is kept as the first not_runnable record in the workflow log.


## 2026-12-05 · HTTP client: HTTP-date Retry-After, optional jitter (T485, part)
Context: review B4 item 21. Decision: `HttpClient` also reads a `Retry-After` given as an HTTP date and can add up to `jitter` of the wait; `jitter` defaults to 0.0 so no existing wait changes. Alternatives: switch to a pooled client (new dependency, not done); jitter on by default (would change every retry time without a measured need). Left open: keep-alive.
