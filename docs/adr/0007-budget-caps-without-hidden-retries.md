# 0007. LLM spend has hard daily caps and no hidden retries

Status: accepted · Date: 2026-11-12 · Source: [`DECISIONS.md`](../project/DECISIONS.md)

## Context

Real LLM calls cost money and a retry loop can multiply the cost silently.

## Decision

A budget guard sums tokens per day across run manifests and refuses a call that would pass the cap; the forecaster then records a skip. Production adapters disable hidden retries; an explicit retry reserves the allowance for every possible attempt (audit repairs, 2026-11-15).

## Consequences

Some forecasts are skipped on expensive days; the cap is shown on the LLM page.

## Code and tests

- [`src/arena/llm/budget.py`](../../src/arena/llm/budget.py)
- [`tests/unit/test_budget.py`](../../tests/unit/test_budget.py)
