"""T521: the Lab page's five featured lines come from result files and skip missing ones."""

from __future__ import annotations

from pathlib import Path

from arena.lab.results import load_lab_results
from arena.site.featured import featured_five

EVALS = Path(__file__).resolve().parents[2] / "evals" / "results"


def test_featured_lines_come_from_the_committed_results() -> None:
    rows = featured_five(load_lab_results(EVALS))
    names = [r["experiment"] for r in rows]
    assert "decision-value-r1" in names and "sql-analyst-r1" in names
    dv = next(r for r in rows if r["experiment"] == "decision-value-r1")
    assert "EUR" in dv["line"] and "backtest" in dv["line"]
    assert all(r["line"] and r["title"] for r in rows)


def test_a_missing_result_is_left_out() -> None:
    assert featured_five([]) == []
