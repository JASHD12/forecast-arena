# 0004. Compare on a common question set with a day-block bootstrap

Status: accepted · Date: 2026-11-12 · Source: [`DECISIONS.md`](../project/DECISIONS.md)

## Context

Forecasters answer different questions (late starts, skips). Comparing averages over different questions is cherry-picking. Questions on the same day are correlated, so a plain bootstrap gives intervals that are too narrow.

## Decision

The headline board uses only questions every member of `COMMON_GROUP` answered. Intervals come from resampling whole days (`day_block_bootstrap`), and differences are paired per question.

## Consequences

Intervals are wide for weeks; the board says "too early to tell" until 30 days and 300 common forecasts. The site chart uses the same group (T570).

## Code and tests

- [`src/arena/scoring/boards.py`](../../src/arena/scoring/boards.py)
- [`src/arena/scoring/stats.py`](../../src/arena/scoring/stats.py)
- [`tests/unit/test_boards.py`](../../tests/unit/test_boards.py)
- [`tests/unit/test_stats.py`](../../tests/unit/test_stats.py)
