# 0011. Experiments are pre-registered before they run

Status: accepted · Date: 2026-11-21 · Source: [`DECISIONS.md`](../project/DECISIONS.md)

## Context

With many experiments, some will look good by chance; choosing the rule after the result is p-hacking.

## Decision

Each lab experiment has a pre-registration in `lab/prereg/` (hypothesis, data, metric, decision rule) committed before the run. Results are published whichever way they fall, and many are negative.

## Consequences

Fewer, slower experiments; negative results stay on the site.

## Code and tests

- [`lab/prereg/agent-committee.md`](../../lab/prereg/agent-committee.md)
- [`src/arena/lab/results.py`](../../src/arena/lab/results.py)
