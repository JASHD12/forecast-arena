# 0008. A new model is promoted only by a written rule

Status: accepted · Date: 2026-11-12 · Source: [`DECISIONS.md`](../project/DECISIONS.md)

## Context

Swapping in a model because it looked better on recent live questions is tuning on the record (integrity rule I8).

## Decision

The weekly job scores a candidate trained before a 28-day window on that window next to the current model; only if it is not worse is it refitted and promoted. Every version change is visible on the site.

## Consequences

Improvements arrive slowly and some good candidates are never promoted; that is the price of a clean record.

## Code and tests

- [`src/arena/ops/weekly.py`](../../src/arena/ops/weekly.py)
- [`tests/unit/test_weekly.py`](../../tests/unit/test_weekly.py)
