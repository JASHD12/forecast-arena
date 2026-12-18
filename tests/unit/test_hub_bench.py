"""T563: the pre-registered check hf-space-r1 (row rule, parity, latency, failures)."""

from __future__ import annotations

import hashlib
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

import pytest

from arena.hub.bench import BRIER_LIMIT, bench_rows, finalize, nearest_rank
from arena.hub.replay import Row

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import space_bench  # noqa: E402

MAPS = {"base_1_5b": (0.2, 0.0), "qlora_1_5b": (1.5, -0.1)}


def _sig(x: float) -> float:
    return 1 / (1 + math.exp(-x))


def test_the_rows_are_the_pre_registered_ones() -> None:
    table = re.findall(
        r"^\| \d+ \| `([^`]+)` \|", (ROOT / "lab/prereg/hf-space-r1.md").read_text(), re.M
    )
    assert len(table) == 24
    assert space_bench.frozen_ids() == table
    assert "power-max_gt-DE_LU-2026-10-02-v1" not in table, (
        "the row seen in T562 is disclosed, not in the set"
    )


def test_bench_rows_take_the_smallest_hashes() -> None:
    rows = [Row(f"id{i}", "test_oct", "d", "t", "s", "u", 0, 0.5) for i in range(40)]
    picked = [r.id for r in bench_rows(rows, 5)]
    assert (
        picked
        == sorted((r.id for r in rows), key=lambda i: hashlib.sha256(i.encode()).hexdigest())[:5]
    )


def test_nearest_rank() -> None:
    v = [5.0, 1.0, 4.0, 2.0, 3.0]
    assert (
        nearest_rank(v, 50) == 3.0 and nearest_rank(v, 95) == 5.0 and nearest_rank([7.0], 95) == 7.0
    )
    with pytest.raises(ValueError):
        nearest_rank([], 50)


def _scores(ids: list[str]) -> list[dict[str, Any]]:
    out = []
    for arm, (a, b) in MAPS.items():
        for i, m in enumerate((-1.0, 0.5, 2.0)):
            out.append(
                {
                    "id": f"v{i}",
                    "split": "val",
                    "variant": arm,
                    "margin": m,
                    "p": _sig(a * m + b),
                    "outcome": 1,
                }
            )
        for k, i in enumerate(ids):
            m = (k % 7) - 3.0
            out.append(
                {
                    "id": i,
                    "split": "test_oct",
                    "variant": arm,
                    "margin": m,
                    "p": _sig(a * m + b),
                    "outcome": k % 2,
                }
            )
    return out


def _raw(ids: list[str], scores: list[dict[str, Any]], shift: float = 0.0) -> dict[str, Any]:
    rec = {(s["variant"], s["id"]): s["margin"] for s in scores}
    return {
        "code_commit": "abc",
        "gpu_calls_before": 0,
        "rows": [
            {
                "id": i,
                "seconds": 9.0 if k == 0 else 1.0 + k / 100,
                "margins": {arm: rec[(arm, i)] + shift for arm in MAPS},
            }
            for k, i in enumerate(ids)
        ],
    }


SQL = {"seconds": [0.8] + [0.2 + k / 100 for k in range(19)], "url": "u", "query": "q", "calls": 20}


def test_identical_margins_meet_both_and_latency_is_reported() -> None:
    ids = [f"q{k}" for k in range(24)]
    scores = _scores(ids)
    res = finalize(_raw(ids, scores), SQL, scores, ids)
    for arm in MAPS:
        assert res["arms"][arm]["verdict"] == "met" and res["arms"][arm]["brier_loss"] == 0
        assert res["arms"][arm]["n"] == 24
    lat = res["latency_seconds"]
    assert lat["cold_start"] == 9.0 and lat["warm"]["p50"] == 1.12 and lat["warm"]["p95"] == 1.22
    assert lat["first_call"] == 9.0
    assert lat["sql_first_call"] == 0.8 and lat["sql"]["p95"] == 0.38  # 19th of 20
    assert (
        res["parity_verdict"].startswith("adapter met (Brier loss 0")
        and "base met" in res["parity_verdict"]
    )
    assert res["brier_limit"] == BRIER_LIMIT


def test_a_process_that_served_gpu_calls_before_has_no_cold_start() -> None:
    """Prereg "Who and where": only `gpu_calls_before == 0` is a cold start. Otherwise the first
    call is reported as `first_call` and the cold start stays empty (hf-space-r1 found 25)."""
    ids = [f"q{k}" for k in range(24)]
    scores = _scores(ids)
    for before in (25, None):
        raw = {**_raw(ids, scores), "gpu_calls_before": before}
        lat = finalize(raw, SQL, scores, ids)["latency_seconds"]
        assert lat["cold_start"] is None and lat["first_call"] == 9.0
        assert lat["warm"]["p50"] == 1.12


def test_a_worse_space_is_not_met() -> None:
    """The loss is one-sided, as pre-registered: only a worse Brier score fails."""
    ids = [f"q{k}" for k in range(24)]
    scores = _scores(ids)
    raw = _raw(ids, scores)
    outcome = {s["id"]: s["outcome"] for s in scores}
    for r in raw["rows"]:  # every margin pushed toward the wrong answer
        r["margins"] = {a: m + (-3.0 if outcome[r["id"]] else 3.0) for a, m in r["margins"].items()}
    res = finalize(raw, SQL, scores, ids)
    assert res["arms"]["qlora_1_5b"]["verdict"] == "not met"
    assert "adapter not met" in res["parity_verdict"]


def test_a_failed_row_leaves_both_undecided_and_is_never_filled() -> None:
    ids = [f"q{k}" for k in range(24)]
    scores = _scores(ids)
    raw = _raw(ids, scores)
    raw["rows"][3] = {"id": ids[3], "seconds": 30.0, "error": "ZeroGPUQuotaExceeded: x"}
    res = finalize(raw, SQL, scores, ids)
    assert {a["verdict"] for a in res["arms"].values()} == {"not decided"}
    assert res["failed"] == [{"id": ids[3], "error": "ZeroGPUQuotaExceeded: x"}]
    assert "not decided (1 of 24 failed)" in res["parity_verdict"]


def test_rows_out_of_order_are_refused() -> None:
    ids = [f"q{k}" for k in range(24)]
    scores = _scores(ids)
    with pytest.raises(ValueError, match="pre-registered rows"):
        finalize(_raw(ids, scores), SQL, scores, list(reversed(ids)))


def test_sql_timing_and_the_scores_pin(tmp_path: Path) -> None:
    ticks = iter([0.0, 0.5, 1.0, 1.25])
    calls: list[str] = []
    secs = space_bench.time_sql(calls.append, calls=2, clock=lambda: next(ticks))
    assert secs == [0.5, 0.25] and calls == [space_bench.SQL_QUERY] * 2
    bad = tmp_path / "scores.jsonl"
    bad.write_text(json.dumps({"id": "x"}) + "\n")
    with pytest.raises(SystemExit, match="SHA-256"):
        space_bench.pinned_scores(path=bad)


def test_the_lab_record_copies_the_result() -> None:
    """T563: the card and the lab index row are generated from this record."""
    from arena.hub.bench import to_lab_result

    ids = [f"q{k}" for k in range(24)]
    scores = _scores(ids)
    res = finalize(
        {**_raw(ids, scores), "gpu_calls_before": 25, "finished_at": "2026-12-17T23:49:58+00:00"},
        SQL,
        scores,
        ids,
    )
    lab = to_lab_result(res, "0" * 64)
    assert lab.experiment == "hub-space-r1" and lab.card == "docs/lab/hf-space-r1.md"
    assert lab.metrics["adapter (qlora_1_5b)"]["verdict"] == "met"
    assert lab.metrics["GPU call, first of the run"]["first_call_s"] == 9.0
    assert any("cold start was not measured" in n and "25 GPU calls" in n for n in lab.notes)
    assert lab.cost_usd == 0.0
