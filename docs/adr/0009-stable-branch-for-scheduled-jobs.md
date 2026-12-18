# 0009. Scheduled jobs run from a `stable` branch

Status: accepted · Date: 2026-11-12 · Source: [`DECISIONS.md`](../project/DECISIONS.md)

## Context

A broken commit on `main` must not break the next morning's forecasts.

## Decision

Scheduled workflows check out `stable`. `promote.yml` fast-forwards `stable` to a commit of `main` only after CI is green for it.

## Consequences

A change reaches the live jobs only after CI; a red CI run delays it (2026-11-21: the CI time limit was raised so promotion is not skipped).

## Code and tests

- [`.github/workflows/promote.yml`](../../.github/workflows/promote.yml)
