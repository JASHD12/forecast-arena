# 0012. Code written by AI coding agents under written rules

Status: accepted · Date: 2026-11-12 · Source: [`DECISIONS.md`](../project/DECISIONS.md)

## Context

One person cannot write 48,000 lines of tested code in weeks, but unreviewed AI output is not trustworthy.

## Decision

The owner wrote the specification, the integrity rules and the decisions; AI coding agents wrote the code one task at a time under `AGENTS.md`, with tests, a "done when" check per task and CI before the next task.

## Consequences

The owner must be able to explain every part; the explainers and `docs/HOW_THIS_WAS_BUILT.md` exist for that.

## Code and tests

- [`AGENTS.md`](../../AGENTS.md)
- [`docs/HOW_THIS_WAS_BUILT.md`](../../docs/HOW_THIS_WAS_BUILT.md)
