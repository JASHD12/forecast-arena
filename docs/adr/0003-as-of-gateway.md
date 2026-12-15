# 0003. All forecaster data goes through an as-of gateway

Status: accepted · Date: 2026-11-12 · Source: [`DECISIONS.md`](../project/DECISIONS.md)

## Context

Look-ahead leakage is the most common way a forecasting result is wrong: a feature that was published after the forecast time.

## Decision

Forecasters see data only through `AsOfStore` (`domains/base.py`), which indexes values by the time they became available and returns nothing from after the as-of time (integrity rule I3).

## Consequences

A source that publishes late (for example SMARD's next-day generation forecast, decision of 2026-12-03) simply cannot be used; that idea was closed rather than bent.

## Code and tests

- [`src/arena/domains/base.py`](../../src/arena/domains/base.py)
- [`tests/unit/test_domain_base.py`](../../tests/unit/test_domain_base.py)
- [`tests/unit/test_audit_boundaries.py`](../../tests/unit/test_audit_boundaries.py)
