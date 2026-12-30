"""T654: the evidence pages say what the record says, and never more."""

from __future__ import annotations

from datetime import date

from arena.scoring.findings import CONTRADICTED, SUPPORTED, Comparison, Finding
from arena.scoring.stats import Interval
from arena.site.evidence_view import finding_views, retrain_grid, run_rows


def _c(a: str, b: str, n: int, lo: float, hi: float) -> Comparison:
    return Comparison(a, b, n, Interval((lo + hi) / 2, lo, hi, n, 30))


def test_a_status_that_rests_on_a_few_questions_says_so() -> None:
    few, much = _c("llm_plain", "base_rate", 5, -0.2, -0.1), _c("ml", "base_rate", 48, -0.1, 0.1)
    (view,) = finding_views([Finding("H3", "x", CONTRADICTED, [few, much])], ["ml"])
    assert view["status"] == CONTRADICTED  # the status is copied, not judged again
    assert view["thin"] and view["thin_n"] == 5 and view["shown"] == 1 and len(view["rows"]) == 2
    assert view["sentence"].startswith("0 of 1 forecasters scored better") and "1 with" in str(view)
    big = _c("agent", "base_rate", 40, -0.2, -0.1)
    (view,) = finding_views([Finding("H3", "x", CONTRADICTED, [few, big])], [])
    assert not view["thin"]


def test_what_speaks_against_a_hypothesis_is_always_in_the_chart() -> None:
    wins = [_c("ensemble", f"f{i}", 90, -0.2, -0.1) for i in range(8)]
    loss = _c("ensemble", "ml", 90, 0.1, 0.2)
    (view,) = finding_views([Finding("H4", "x", CONTRADICTED, [*wins, loss])], [])
    assert view["shown"] == 5 and "Ensemble against ML model" in str(view["svg"])
    (view,) = finding_views([Finding("H1", "x", SUPPORTED, wins[:2])], [])
    assert view["sentence"] == "Ensemble scored better in 2 of 2 comparisons."


def test_runs_have_titles_and_their_lowest_score() -> None:
    run = {"golden": "replay-weather-attention-2026-11-25.jsonl", "metrics": {
        "agent": {"brier": 0.2}, "ml": {"brier": 0.1}, "llm_plain": {"brier": None}}}  # fmt: skip
    (row,) = run_rows([run])
    assert row["topic"] == "Weather and Wikipedia" and row["best"] == "ML model"


def test_the_retraining_grid_keeps_every_decision() -> None:
    day = [date(2026, 11, d).isoformat() for d in (15, 22)]
    rows = [{"day": day[1], "domain": "power", "promoted": None},
            {"day": day[0], "domain": "power", "promoted": "v1"},
            {"day": day[1], "domain": "attention", "promoted": None}]  # fmt: skip
    grid = retrain_grid(rows)
    assert grid["weeks"] == day and grid["promoted"] == 1 and grid["decisions"] == 3
    assert [c is None for c in grid["rows"][0]["cells"]] == [True, False]  # no attention decision
