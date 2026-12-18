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
LAB_EXPERIMENT = "hub-space-r1"  # lab record `evals/results/lab-hub-space-r1.json`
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
    cold = raw.get("gpu_calls_before") == 0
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
            # The first call is a cold start only when the process had served no GPU call before
            # (prereg "Who and where": 0 means a cold start); otherwise it is reported as found
            # under its own name and the cold start stays unmeasured, never relabelled.
            "cold_start": round(seconds[0], 3) if cold else None,
            "first_call": round(seconds[0], 3),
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


def to_lab_result(result: Mapping[str, Any], prereg_sha256: str) -> Any:
    """The lab record of `hf-space-r1` (`evals/results/lab-hub-space-r1.json`), from which the card
    `docs/lab/hf-space-r1.md` and the lab index row are generated. Every figure is copied."""
    from arena.lab.results import LabResult

    lat = result["latency_seconds"]
    metrics: dict[str, dict[str, float | int | str | None]] = {}
    for arm in ("qlora_1_5b", "base_1_5b"):
        a = result["arms"][arm]
        metrics[f"{ARM_NAMES[arm]} ({arm})"] = {
            k: a.get(k)
            for k in (
                "n",
                "brier_loss",
                "verdict",
                "max_probability_diff",
                "margin_mean_abs_diff",
                "margin_correlation",
            )
        }
    metrics["GPU call, first of the run"] = {"first_call_s": lat["first_call"]}
    metrics["GPU call, the other 23"] = {
        "latency_p50_s": lat["warm"]["p50"],
        "latency_p95_s": lat["warm"]["p95"],
    }
    metrics["SQL tool, from outside"] = {
        "latency_p50_s": lat["sql"]["p50"],
        "latency_p95_s": lat["sql"]["p95"],
    }
    env = result.get("environment") or {}
    before = result.get("gpu_calls_before")
    sql_run = result.get("sql_run") or {}
    cold = (
        f"The cold start was not measured: the Space process had served {before} GPU calls "
        "before the run (the pre-registration counts only 0 as a cold start), so the first call "
        f"({lat['first_call']} s) is reported as the first call of the run, not as a cold start. "
        "The Space records the count, not what the earlier calls were; one full run of this check "
        "makes 25 (24 rows and one device read)."
        if lat.get("cold_start") is None
        else f"Cold start (first GPU call of a fresh process): {lat['cold_start']} s."
    )
    return LabResult(
        # not "hf-...": that prefix is the Hugging Face credit ledger, kept apart from the lab's
        experiment=LAB_EXPERIMENT,
        title="The Hugging Face Space's GPU replay checked against the recorded run",
        created_at=str(result["finished_at"]),
        why="A model served on new hardware (here ZeroGPU's shared, sliced GPUs; "
        "huggingface.co/docs/hub/spaces-zerogpu, read 2026-12-16) must first be shown to give "
        "the numbers it gave where it was evaluated.",
        prereg_sha256=prereg_sha256,
        artefacts={
            "result": "evals/results/hf-space-r1.json",
            "code_commit": str(result.get("code_commit")),
            "versions": "; ".join(f"{k} {v}" for k, v in env.items()),
        },
        metrics=metrics,
        notes=[
            f"Verdicts: {result['parity_verdict']}.",
            f"{result['n_rows']} frozen test rows of `lab-qlora-r1` (the smallest SHA-256 of the "
            "id), one GPU call each through the GPU tab's own path; recorded margins and Platt "
            "maps from the adapter repository's scores file, checked against its SHA-256 pin.",
            f"Run by {result.get('run_by')}, {result.get('started_at')} to "
            f"{result.get('finished_at')}; Space code commit `{result.get('code_commit')}`.",
            cold,
            f"SQL timings: {sql_run.get('calls')} calls of one fixed query, "
            f"{sql_run.get('where')}, from {sql_run.get('started_at')}.",
        ],
        limits=[
            "24 rows, one run: parity on these rows, not a new measurement of accuracy.",
            "Latency is one ZeroGPU slice (shared hardware) at one time of day; it is reported, "
            "not tested.",
            "Evaluation only: nothing launches or changes in the live record (I4, I8).",
        ],
        card="docs/lab/hf-space-r1.md",
    )
