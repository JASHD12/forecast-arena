"""Question page data chart (T131): one fixture context per domain."""

from datetime import date

import pytest
from factories import question

from arena.site.qchart import _label_spot, chart_data, nice_ticks, series_svg

DAYS = [f"2026-11-{d:02d}" for d in range(5, 12)]


def q_for(domain: str, template: str, **params):
    q = question(template=template)
    return q.model_copy(
        update={
            "domain": domain,
            "params": {**q.params, **params},
            "target_date": date(2026, 11, 13),
        }
    )


def check(cd, n_series=1, ref=True, observed=True):
    assert cd is not None and len(cd.series) == n_series
    assert all(len(pts) == len(DAYS) for _, pts in cd.series)
    assert (cd.reference is not None) == ref and (cd.observed is not None) == observed
    svg = str(series_svg(cd))
    assert svg.startswith("<svg") and 'role="img"' in svg and "<desc" in svg
    assert ("ref-line" in svg) == ref and ("qobs" in svg) == observed
    return svg


def test_power() -> None:
    ctx = {"daily": [{"day": d, "mean": 80 + i, "max": 120 + i} for i, d in enumerate(DAYS)]}
    cd = chart_data(q_for("power", "max_gt", stat="max"), ctx, 131.0)
    svg = check(cd)
    assert cd.series[0][0] == "max" and "observed on 2026-11-13" in svg


def test_weather_single_and_duel() -> None:
    rows = [{"day": d, "tmax": 10 + i, "precip": 0.0, "tmin": 2.0} for i, d in enumerate(DAYS)]
    cd = chart_data(q_for("weather", "tmax_gt"), {"observed_daily": rows, "station": "X"}, 14.2)
    check(cd)
    duel = chart_data(
        q_for("weather", "warmer_than", city_a="Berlin", city_b="Munich"),
        {"city_a": {"observed_daily": rows}, "city_b": {"observed_daily": rows}},
        1.0,
    )
    check(duel, n_series=2, ref=False, observed=False)
    assert [n for n, _ in duel.series] == ["Berlin", "Munich"]


def test_attention_markets_crypto() -> None:
    views = [{"day": d, "views": 1000 * (i + 1)} for i, d in enumerate(DAYS)]
    check(chart_data(q_for("attention", "views_ge"), {"daily_views": views}, 9000.0))
    fx = [{"day": d, "rate": 1.08 + i / 1000} for i, d in enumerate(DAYS)]
    check(
        chart_data(q_for("markets", "abs_move_gt"), {"fixings": fx}, 0.004),
        ref=False,
        observed=False,
    )
    px = [{"day": d, "price": 60000.0 + i} for i, d in enumerate(DAYS)]
    check(
        chart_data(q_for("crypto", "up"), {"daily_usd_00utc": px}, None), ref=False, observed=False
    )


def test_missing_values_and_unknown_domains() -> None:
    ctx = {"daily": [{"day": d, "mean": None if i == 2 else 80.0} for i, d in enumerate(DAYS)]}
    cd = chart_data(q_for("power", "mean_gt", stat="mean"), ctx, None)
    assert cd is not None and len(cd.series[0][1]) == len(DAYS) - 1  # nulls are skipped
    assert chart_data(q_for("toy", "x"), {}, None) is None


@pytest.mark.parametrize(
    ("lo", "hi", "expected"),
    [
        (240, 15700, [0, 5000, 10000, 15000, 20000]),  # page views never go below zero
        (-7.2, 3.9, [-10, -5, 0, 5]),  # temperatures may
        (80, 80, [70, 75, 80, 85, 90]),  # a flat series still gets an axis
        (0, 0, [0, 0.5, 1]),
        (1.083, 1.091, [1.082, 1.084, 1.086, 1.088, 1.09, 1.092]),
    ],
)
def test_axis_ticks_are_round_and_cover_the_data(lo, hi, expected) -> None:
    ticks = nice_ticks(lo, hi, 5)
    assert ticks[0] <= lo and ticks[-1] >= hi
    assert ticks == pytest.approx(expected)


def test_views_axis_has_no_negative_label() -> None:
    views = [{"day": d, "views": 240 + 15000 * (i == 3)} for i, d in enumerate(DAYS)]
    cd = chart_data(q_for("attention", "views_ge"), {"daily_views": views}, None)
    assert cd is not None
    svg = str(series_svg(cd))
    assert ">0</text>" in svg and ">-" not in svg and ">5 Nov</text>" in svg


def test_threshold_label_keeps_off_the_line() -> None:
    plot = (50.0, 600.0, 10.0, 210.0)
    above = [[(50.0, 90.0), (600.0, 90.0)]]  # a line just over the threshold
    assert _label_spot(above, 100.0, plot, 12)[1] > 100
    below = [[(50.0, 110.0), (600.0, 110.0)]]
    assert _label_spot(below, 100.0, plot, 12)[1] < 100
