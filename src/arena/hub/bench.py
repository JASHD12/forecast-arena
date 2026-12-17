"""The Space's pre-registered parity and latency check (T563; `lab/prereg/hf-space-r1.md`).

The Space runs the frozen rows through its GPU path and writes a raw file; `scripts/space_bench.py`
times the SQL tool from outside. `finalize` turns both, with the recorded scores of `lab-qlora-r1`,
into the result: per-arm parity with the code of `arena lab ft-parity` and latency percentiles.
A failed row is kept as a failure, never filled in (I6), and leaves both parity verdicts undecided.
"""

from __future__ import annotations

import hashlib
import math
from collections.abc import Iterable, Mapping, Sequence
from typing import Any

from arena.forecasters.own.ft_runtime import calibrated
from arena.hub.replay import ARMS, Row, platt_from_scores
from arena.lab.ft_parity import compare

RUN = "hf-space-r1"
N_ROWS = 24
BRIER_LIMIT = 0.005
SQL_CALLS = 20
SQL_QUERY = (
    "SELECT forecaster_id, count(*) AS forecasts FROM forecasts "
    "GROUP BY ALL ORDER BY forecasts DESC"
)
LABEL = "Evaluation of the Space's replay, not the live record. Research project, not advice."
ARM_NAMES = {"qlora_1_5b": "adapter", "base_1_5b": "base"}


def bench_rows(rows: Iterable[Row], n: int = N_ROWS) -> list[Row]:
    """The frozen rows: the `n` smallest SHA-256 of the id (UTF-8, hex order)."""
    return sorted(rows, key=lambda r: hashlib.sha256(r.id.encode("utf-8")).hexdigest())[:n]


def nearest_rank(values: Sequence[float], q: float) -> float:
    """The q-th percentile by the nearest-rank method (q in (0, 100])."""
    if not values:
        raise ValueError("no values")
    ordered = sorted(values)
    rank = max(1, math.ceil(q / 100 * len(ordered)))
    return ordered[rank - 1]


def _latency(seconds: Sequence[float]) -> dict[str, float]:
    return {"p50": round(nearest_rank(seconds, 50), 3), "p95": round(nearest_rank(seconds, 95), 3)}


def finalize(
    raw: Mapping[str, Any],
    sql: Mapping[str, Any],
    scores: Sequence[Mapping[str, Any]],
    expected_ids: Sequence[str],
) -> dict[str, Any]:
    """The result of `hf-space-r1` from the Space's raw file, the SQL timings and the record."""
    got = [str(r["id"]) for r in raw["rows"]]
    if got != list(expected_ids):
        raise ValueError("the raw file does not hold the pre-registered rows in their order")
    failed = [r for r in raw["rows"] if "error" in r]
    seconds = [float(r["seconds"]) for r in raw["rows"]]
    recorded = {
        (str(s["variant"]), str(s["id"])): {"margin": float(s["margin"]), "outcome": s["outcome"]}
        for s in scores
    }
    arms: dict[str, Any] = {}
    for arm in ARMS:
        if failed:
            arms[arm] = {"verdict": "not decided", "reason": f"{len(failed)} of {len(got)} failed"}
            continue
        platt = platt_from_scores(scores, arm)
        space = {str(r["id"]): float(r["margins"][arm]) for r in raw["rows"]}
        colab = {i: recorded[(arm, i)] for i in got}
        stats = compare(space, colab, platt)
        diffs = [
            abs(calibrated(space[i], platt) - calibrated(colab[i]["margin"], platt)) for i in got
        ]
        arms[arm] = {
            **stats,
            "max_probability_diff": round(max(diffs), 4),
            "verdict": "met" if stats["brier_loss"] < BRIER_LIMIT else "not met",
        }
    sql_seconds = [float(s) for s in sql["seconds"]]
    result = {
        "schema": 1,
        "run": RUN,
        "prereg": "lab/prereg/hf-space-r1.md",
        "label": LABEL,
        "run_by": raw.get("run_by", "the owner, signed in, from the Space's GPU tab"),
        "code_commit": raw.get("code_commit"),
        "environment": raw.get("environment"),
        "gpu_calls_before": raw.get("gpu_calls_before"),
        "started_at": raw.get("started_at"),
        "finished_at": raw.get("finished_at"),
        "n_rows": len(got),
        "failed": [{"id": r["id"], "error": r["error"]} for r in failed],
        "brier_limit": BRIER_LIMIT,
        "arms": arms,
        "latency_seconds": {
            "cold_start": round(seconds[0], 3),
            "warm": _latency(seconds[1:]),
            "sql_first_call": round(sql_seconds[0], 3),
            "sql": _latency(sql_seconds),
        },
        "sql_run": {k: sql.get(k) for k in ("url", "query", "calls", "started_at", "where")},
    }
    result["parity_verdict"] = parity_sentence(arms)
    return result


def parity_sentence(arms: Mapping[str, Mapping[str, Any]]) -> str:
    """One line for the Space and the card, e.g. 'adapter met (Brier loss 0.0012); base met (0)'."""
    parts = []
    for arm in ("qlora_1_5b", "base_1_5b"):
        a = arms[arm]
        if a["verdict"] == "not decided":
            parts.append(f"{ARM_NAMES[arm]} not decided ({a['reason']})")
        else:
            parts.append(
                f"{ARM_NAMES[arm]} {a['verdict']} (Brier loss {a['brier_loss']} on {a['n']} rows, "
                f"limit {BRIER_LIMIT})"
            )
    return "; ".join(parts)
