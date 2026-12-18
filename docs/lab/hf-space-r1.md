# The Hugging Face Space's GPU replay checked against the recorded run

**EVALUATION: an experiment of the lab, not the live record (SPEC 17).**

Result file: `evals/results/lab-hub-space-r1.json`, created 2026-12-17T23:49:58+00:00.

Why companies use it: A model served on new hardware (here ZeroGPU's shared, sliced GPUs; huggingface.co/docs/hub/spaces-zerogpu, read 2026-12-16) must first be shown to give the numbers it gave where it was evaluated.

| Variant | Questions | Brier loss against the record | Verdict (limit 0.005) | Largest probability difference | Mean margin difference | Margin correlation | First call (s) | p50 (s) | p95 (s) |
|---|---|---|---|---|---|---|---|---|---|
| adapter (qlora_1_5b) | 24 | 0.0007 | met | 0.0051 | 0.0042 | 0.999 | - | - | - |
| base (base_1_5b) | 24 | 0.0 | met | 0.0009 | 0.0137 | 0.9989 | - | - | - |
| GPU call, first of the run | - | - | - | - | - | - | 3.78 | - | - |
| GPU call, the other 23 | - | - | - | - | - | - | - | 0.441 | 0.599 |
| SQL tool, from outside | - | - | - | - | - | - | - | 0.758 | 0.952 |


- Verdicts: adapter met (Brier loss 0.0007 on 24 rows, limit 0.005); base met (Brier loss 0.0 on 24 rows, limit 0.005).
- 24 frozen test rows of `lab-qlora-r1` (the smallest SHA-256 of the id), one GPU call each through the GPU tab's own path; recorded margins and Platt maps from the adapter repository's scores file, checked against its SHA-256 pin.
- Run by the owner, signed in, from the Space's GPU tab, 2026-12-17T23:49:43+00:00 to 2026-12-17T23:49:58+00:00; Space code commit `011d52db4195d1dedac3a91945acc9588c474fd3`.
- The cold start was not measured: the Space process had served 25 GPU calls before the run (the pre-registration counts only 0 as a cold start), so the first call (3.78 s) is reported as the first call of the run, not as a cold start. The Space records the count, not what the earlier calls were; one full run of this check makes 25 (24 rows and one device read).
- SQL timings: 20 calls of one fixed query, agent cloud container (Anthropic), signed out, from 2026-12-17T01:01:39+00:00.

## What this does and does not show

- 24 rows, one run: parity on these rows, not a new measurement of accuracy.
- Latency is one ZeroGPU slice (shared hardware) at one time of day; it is reported, not tested.
- Evaluation only: nothing launches or changes in the live record (I4, I8).

Paid-call cost: US$0.00.
