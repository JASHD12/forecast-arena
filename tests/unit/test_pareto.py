# ruff: noqa: E501
"""T499: the cost-quality frontier from constructed points and from the committed runs."""

import json
from datetime import UTC, datetime
from pathlib import Path

from arena.lab import pareto as pa


def _p(variant: str, brier: float, cost: float, group: str = "g, n=10") -> pa.Point:
    return pa.Point(group, "sha", variant, "m", 10, 10, brier, cost, "f.json", "2026-12-01")


def test_dominated_points_are_off_the_frontier_and_ties_stay() -> None:
    a, b, c, d, e = (
        _p("cheap_bad", 0.30, 1.0),
        _p("mid", 0.20, 5.0),
        _p("dominated", 0.25, 6.0),
        _p("best", 0.15, 20.0),
        _p("tie_of_mid", 0.20, 5.0),
    )
    on = pa.frontier([a, b, c, d, e])
    assert on == {a, b, d, e}  # equal points do not dominate each other


def test_groups_are_never_mixed() -> None:
    easy = _p("cheap", 0.10, 1.0, group="easy, n=5")
    hard = _p("costly", 0.30, 9.0, group="hard, n=5")
    assert pa.frontier([easy, hard]) == {easy, hard}


def test_one_variant_on_two_models_keeps_both_points() -> None:
    a = pa.Point("g, n=10", "sha", "llm", "small", 10, 10, 0.2, 1.0, "f.json", "2026-12-01")
    b = pa.Point("g, n=10", "sha", "llm", "large", 10, 10, 0.1, 9.0, "f.json", "2026-12-01")
    res = pa.to_lab_result([a, b], [], datetime(2026, 12, 5, tzinfo=UTC))
    assert list(res.metrics) == ["g, n=10 / llm (small)", "g, n=10 / llm (large)"]
    svg = pa.scatter_svg([a, b], {a, b})
    assert "(small): 0.200" in svg and "(large): 0.100" in svg


def test_loading_keeps_the_newest_run_and_skips_points_without_cost(tmp_path: Path) -> None:
    def run(name: str, created: str, brier: float, cost: float | None) -> None:
        (tmp_path / name).write_text(
            json.dumps(
                {
                    "golden": "g.jsonl", "golden_sha256": "s", "n_items": 10, "created_at": created,
                    "metrics": {"agent": {"brier": brier, "answered": 10, "n": 10, "cost_usd": cost, "model": "m"}},
                }
            )
        )  # fmt: skip

    run("eval-1.json", "2026-12-01", 0.30, 0.10)
    run("eval-2.json", "2026-12-02", 0.20, 0.20)
    run("eval-3.json", "2026-12-03", 0.10, None)
    pts, skipped = pa.load_points(tmp_path)
    assert [(p.source, p.brier, p.cost_per_1k) for p in pts] == [("eval-2.json", 0.20, 20.0)]
    assert skipped == ["eval-3.json:agent"]


def test_result_and_svg_from_the_committed_runs() -> None:
    pts, skipped = pa.load_points(Path("evals/results"))
    assert pts
    res = pa.to_lab_result(pts, skipped, datetime(2026, 12, 5, tzinfo=UTC))
    assert len(res.metrics) == len(pts)
    assert any(m["on_frontier"] == "yes" for m in res.metrics.values())
    assert all("brier" in m and "cost_usd_per_1k_answered" in m for m in res.metrics.values())
    for svg in pa.card_extra(pts, pa.frontier(pts)).values():
        assert svg.startswith("<svg") and svg.rstrip().endswith("</svg>")
