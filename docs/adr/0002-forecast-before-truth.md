# 0002. A forecast written after the lock is invalid

Status: accepted · Date: 2026-11-12 · Source: [`DECISIONS.md`](../project/DECISIONS.md)

## Context

A forecasting record means nothing if a forecast could be written once the answer is known.

## Decision

Each batch has a lock time (09:30 UTC, `LOCK` in `ops/jobs.py`). A forecast written after its question's lock is never stored; the miss is recorded instead (integrity rule I1). Late scheduled runs are not retried into the past.

## Consequences

Some days are lost when a scheduler starts late (2026-11-24). That loss is shown on the status page instead of being hidden.

## Code and tests

- [`src/arena/ops/jobs.py`](../../src/arena/ops/jobs.py)
- [`tests/unit/test_jobs.py`](../../tests/unit/test_jobs.py)
