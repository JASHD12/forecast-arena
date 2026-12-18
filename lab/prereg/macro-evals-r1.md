# Pre-registration: recurring failure patterns of the live agents, found by clustering traces (macro-evals-r1)

Experiment id: `macro-evals-r1`. Registered 2026-12-05, **before the method was run on the live ledger**. Evaluation only (SPEC 17): it reads the public
ledger and changes nothing (I2, I4, I8). No model call, no cost. Idea from the OpenAI Cookbook entry "Macro Evals for Agentic Systems" (index read
2026-12-05; the page is read before anything beyond the idea is taken).

## Question

Do the stored traces of an agent forecaster fall into a few behaviour patterns (for example "no tool call, confident answer"), and does one pattern
account for a share of the total Brier loss that is larger than its share of the questions? A single average Brier hides this; a pattern is something
a prompt or tool change could target (through a new, pre-registered version, never by tuning on these questions, I8).

## Method (frozen as `macro-r1`)

- **Units:** every scored (resolved, not voided) forecast of one agent forecaster id (`agent`, or another `agent_*` id), joined with its trace line from
  `agent_traces/` (the compact tool trace and the spans of its model calls).
- **Behaviour features (no outcome in them):** tool calls made; failed tool calls; calls to `estimate_probability`; total tokens of its spans; whether a
  repair call happened; distance of the forecast from 0.5; distance from the `base_rate` forecast of the same question; domain (one column per domain).
  Features are standardised (mean 0, standard deviation 1; a constant feature stays 0).
- **Clustering:** k-means (scikit-learn), `random_state=0`, `n_init=10`, k from 2 to 6 chosen by the highest silhouette score (ties: the smaller k). Fewer
  than 30 units: no clustering is reported ("too few").
- **Reported per cluster (computed after the clustering, from outcomes):** size, mean Brier, share of the total Brier loss, share of the confident misses
  (forecast above 0.8 or below 0.2 and wrong), mean tool calls, failed-tool share, mean tokens, dominant domain, and a name made by code from the two
  features that differ most from the overall mean ("many tool calls, few tokens"). No language model names or judges a cluster.
- **Reference:** the same figures for all units together.

## Hypotheses (descriptive; no multiplicity claim)

- **H-MA1:** at least one cluster has a share of the total loss at least 1.25 times its share of the units. (Reported as yes or no with the numbers.)
- **H-MA2:** that cluster is not just one domain (its dominant domain holds under 90% of it), so it is a behaviour and not a topic.

## Limits

Clusters are descriptions of this sample, not causes; k-means finds groups even in noise (the silhouette score is reported next to every result);
the live record is a few weeks old; one forecaster per run; failed tools include tools without data for a topic. No cluster is used to change a live
forecaster. The first run on the live ledger is a read-only analysis with no decision rule beyond the two statements above.
