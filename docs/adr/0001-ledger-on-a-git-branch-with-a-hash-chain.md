# 0001. The ledger is a git branch with a hash chain

Status: accepted · Date: 2026-11-12 · Source: [`DECISIONS.md`](../project/DECISIONS.md)

## Context

Forecasts must be provably written before the answer existed, by anyone, without trusting the project's own servers. A database would need a trusted operator; a file store alone can be rewritten silently.

## Decision

Every record is a JSON file on the `ledger` branch. Each day is sealed with `sha256(prev + "\n" + sorted "path:sha256" lines + "\n")`; the genesis value is 64 zeros and empty days are sealed too, so the chain has no gaps. Git history adds a second, public timestamp.

## Consequences

Anyone can run `arena verify` to recompute the chain. Corrections are new records, never edits (integrity rule I2). Reads are slower than a database; a day's files are small, so this does not matter at 25 questions a day.

## Code and tests

- [`src/arena/ledger/store.py`](../../src/arena/ledger/store.py)
- [`src/arena/ledger/seal.py`](../../src/arena/ledger/seal.py)
- [`src/arena/ledger/verify.py`](../../src/arena/ledger/verify.py)
- [`tests/unit/test_ledger_seal_verify.py`](../../tests/unit/test_ledger_seal_verify.py)
