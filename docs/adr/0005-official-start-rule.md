# 0005. The official record starts after five clean days

Status: accepted · Date: 2026-11-13 · Source: [`DECISIONS.md`](../project/DECISIONS.md)

## Context

A record that starts whenever results look good is itself cherry-picked.

## Decision

The official start is the day after the first five consecutive clean days (morning run succeeded, health reports passed, day sealed), never before a configured not-before date. It is written once to `meta/official_start.json`. The record started on 2026-11-23.

## Consequences

Days before the start are shown as rehearsal and never enter official scores.

## Code and tests

- [`src/arena/ops/official.py`](../../src/arena/ops/official.py)
- [`tests/unit/test_official.py`](../../tests/unit/test_official.py)
