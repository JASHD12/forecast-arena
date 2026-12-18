"""T430/T433: pure helpers of the selector study and the estimate replay."""

from __future__ import annotations

from datetime import date, timedelta
from types import SimpleNamespace

import pytest

from arena.lab import selector as sel
from arena.lab import selector_study as ss
from arena.lab.estimates_eval import _variable, realised


def _row(i: int, ml: float, other: float, y: int) -> sel.Replayed:
    return sel.Replayed(
        f"q{i}", date(2026, 12, 1) + timedelta(days=i), "power", "above", y,
        {"ml": ml, "select": other, "blend": other, "equal_mean": ml, "base_rate": 0.5}, None,
    )  # fmt: skip


ROWS = [_row(i, 0.6, 0.8, i % 2) for i in range(12)]


def test_summary_counts_and_scores_one_arm() -> None:
    s = ss._summary(ROWS, "ml")
    assert s["n"] == 12 and 0 < s["brier"] < 1 and 0 <= s["ece"] <= 1
    assert ss._summary(ROWS, "missing") == {"n": 0}


def test_paired_needs_two_rows_and_reports_the_interval() -> None:
    assert ss._paired(ROWS[:1], "select", "ml") is None
    r = ss._paired(ROWS, "select", "ml")
    assert r is not None and r["n"] == 12 and r["lo"] <= r["diff"] <= r["hi"]


def test_verdicts_follow_the_interval_and_none_means_no_data() -> None:
    assert ss.verdicts([], {})["H-SEL1"]["met"] is None
    pr = {"pool": "p1", "scope": "official", "a": "select", "b": "ml", "hi": -0.01}
    tables = {"p1/official": {"select": {"ece": 0.05}, "ml": {"ece": 0.06}}}
    v = ss.verdicts([pr], tables)
    assert v["H-SEL1"]["met"] is True
    assert v["H-SEL4"]["met"] is True
    worse = ss.verdicts(
        [{**pr, "hi": 0.2}], {"p1/official": {"select": {"ece": 0.5}, "ml": {"ece": 0.01}}}
    )
    assert worse["H-SEL1"]["met"] is False and worse["H-SEL4"]["met"] is False


def _res(**kw):
    return SimpleNamespace(
        observed_value=kw.get("obs"), evidence=SimpleNamespace(values_used=kw.get("used", {}))
    )


def test_realised_value_per_distribution_kind() -> None:
    q = SimpleNamespace(domain="crypto", template="above")
    t = {"kind": "student_t_return"}
    assert realised(q, t, _res(used={"p0": 100.0, "p1": 110.0})) == pytest.approx(0.0953, abs=1e-4)
    assert realised(q, t, _res(used={"f0": 1.0, "f1": 1.0})) == pytest.approx(0.0)
    assert realised(q, t, _res(used={})) is None
    n = {"kind": "normal"}
    assert realised(q, n, _res(obs=7.5)) == 7.5
    assert realised(q, n, _res(obs=None)) is None


def test_variable_names() -> None:
    assert (
        _variable(SimpleNamespace(domain="crypto", template="x"), {"kind": "student_t_return"})
        == "price"
    )
    assert (
        _variable(SimpleNamespace(domain="markets", template="x"), {"kind": "student_t_return"})
        == "rate"
    )
    assert (
        _variable(
            SimpleNamespace(domain="power", template="t"), {"kind": "quantiles", "stat": "mean"}
        )
        == "mean"
    )
    assert _variable(SimpleNamespace(domain="power", template="t"), {"kind": "quantiles"}) == "t"
