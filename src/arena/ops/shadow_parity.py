"""Parity of a shadow run on another cloud with the sealed ledger batch (T471).

The shadow job re-computes deterministic forecasters from the stored morning inputs and writes its
forecasts to an object store; this module only compares them with the ledger. A mismatch is a
finding about reproducibility, never a reason to change a ledger record (I2). Pure functions,
no network.
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Mapping
from typing import Any

DEFAULT_TOLERANCE = 1e-9


def parse_jsonl(text: str) -> list[dict[str, Any]]:
    """The rows of a JSON-lines document."""
    return [json.loads(line) for line in text.splitlines() if line.strip()]


def _index(
    rows: Iterable[Mapping[str, Any]], forecasters: set[str] | None
) -> dict[tuple[str, str], float]:
    out: dict[tuple[str, str], float] = {}
    for r in rows:
        if r.get("probability") is None:
            continue  # a recorded skip
        f = str(r["forecaster_id"])
        if forecasters is not None and f not in forecasters:
            continue
        out[(str(r["question_id"]), f)] = float(r["probability"])
    return out


def compare(
    ledger_rows: Iterable[Mapping[str, Any]],
    shadow_rows: Iterable[Mapping[str, Any]],
    forecasters: set[str] | None = None,
    tolerance: float = DEFAULT_TOLERANCE,
) -> dict[str, Any]:
    """Per (question, forecaster) pair: matching, differing, and present on one side only."""
    a, b = _index(ledger_rows, forecasters), _index(shadow_rows, forecasters)
    both = sorted(set(a) & set(b))
    differ = [
        {"question_id": q, "forecaster_id": f, "ledger": a[(q, f)], "shadow": b[(q, f)]}
        for q, f in both
        if abs(a[(q, f)] - b[(q, f)]) > tolerance
    ]
    return {
        "compared": len(both),
        "matching": len(both) - len(differ),
        "differing": differ,
        "only_in_ledger": [list(k) for k in sorted(set(a) - set(b))],
        "only_in_shadow": [list(k) for k in sorted(set(b) - set(a))],
        "tolerance": tolerance,
        "identical": not differ and not (set(a) ^ set(b)),
    }
