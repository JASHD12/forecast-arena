# Recurring behaviour patterns of the agent, and what they cost

**EVALUATION: an experiment of the lab, not the live record (SPEC 17).**

Result file: `evals/results/lab-macro-evals-r1.json`, created 2026-12-05T17:33:39.348656+00:00.

Why companies use it: Grouping per-question signals into recurring failure patterns is how teams find what to fix in an agent, rather than reading single traces. (openai-cookbook-macro-evals)

| Variant | Questions | Brier | Share of Brier loss % | Tool calls per question | Failed tool calls % | Tokens per question |
|---|---|---|---|---|---|---|
| agent / all | 218 | 0.178765 | 100.0 | 0.349 | - | - |
| agent / cluster 0: mostly crypto, low dist from half | 27 | 0.268926 | 18.63 | 0.37 | 0.0 | 5550.8 |
| agent / cluster 1: mostly power, little weather | 51 | 0.192308 | 25.17 | 0.216 | 0.0 | 4647.9 |
| agent / cluster 2: mostly weather, little power | 50 | 0.12555 | 16.11 | 0.62 | 0.0 | 5493.4 |
| agent / cluster 3: mostly markets, low dist from half | 38 | 0.259755 | 25.33 | 0.395 | 0.0 | 5045.9 |
| agent / cluster 4: high tool errors, mostly attention | 6 | 0.151567 | 2.33 | 1.0 | 100.0 | 6576.8 |
| agent / cluster 5: mostly attention, high dist from half | 46 | 0.105313 | 12.43 | 0.065 | 0.0 | 3556.8 |


- k=6 chosen by silhouette 0.479 (seed 0); silhouette near 0 means weak structure.
- H-MA1 (a cluster carries at least 1.25 times its share of the units as loss): yes: cluster 0 (12% of units, 19% of loss); cluster 3 (17% of units, 25% of loss)
- H-MA2 (dominant domain under 90% of that cluster): cluster 0: no (crypto 100%); cluster 3: no (markets 100%)

## What this does and does not show

- Clusters describe this sample; they are not causes, and k-means finds groups even in noise.
- Failed tools include tools without data for a topic. No cluster is used to change a live forecaster (I8).

Paid-call cost: US$0.00.
