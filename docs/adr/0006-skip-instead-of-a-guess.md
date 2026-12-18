# 0006. A failed forecaster records a skip, never 0.5

Status: accepted · Date: 2026-11-12 · Source: [`DECISIONS.md`](../project/DECISIONS.md)

## Context

Filling a failure with 0.5 or another guess changes the score of a forecaster in a way nobody can see.

## Decision

When a forecaster fails (bad model output, missing model, budget exhausted) it writes a skip with a reason (integrity rule I6). Skips are counted and shown; the common set drops skipped questions for every forecaster.

## Consequences

Coverage becomes a visible metric of its own; an agent that skips often cannot hide it.

## Code and tests

- [`src/arena/forecasters/registry.py`](../../src/arena/forecasters/registry.py)
- [`tests/unit/test_llm_forecasters.py`](../../tests/unit/test_llm_forecasters.py)
