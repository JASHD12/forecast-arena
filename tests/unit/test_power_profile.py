"""Hourly profile model: grouping into days, leakage, shapes, determinism, baselines."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

import numpy as np

from arena.backtest import power_profile as pp
from arena.sources.smard import Point, berlin_day_hours


def synthetic_days(first: date, n: int, seed: int = 1) -> dict[date, list[float]]:
    rng = np.random.default_rng(seed)
    out = {}
    for i in range(n):
        d = first + timedelta(days=i)
        base = 60 + 20 * np.sin(2 * np.pi * i / 365)
        shape = 25 * np.sin(2 * np.pi * (np.arange(24) - 6) / 24)
        out[d] = list(base + shape + rng.normal(0, 4, 24))
    return out


def test_days_from_points_drops_clock_change_days_and_counts_them() -> None:
    pts = []
    for d in (date(2026, 3, 28), date(2026, 3, 29), date(2026, 3, 30), date(2026, 10, 25)):
        pts += [Point(h, 50.0) for h in berlin_day_hours(d)]
    days, odd = pp.days_from_points(pts)
    assert sorted(days) == [date(2026, 3, 28), date(2026, 3, 30)]
    assert odd == 2


def test_incomplete_day_is_skipped() -> None:
    hours = list(berlin_day_hours(date(2026, 5, 4)))
    pts = [Point(h, 1.0) for h in hours[:-1]] + [Point(hours[-1], None)]
    assert pp.days_from_points(pts) == ({}, 0)


def test_features_use_only_days_up_to_the_day_before_the_target() -> None:
    days = synthetic_days(date(2025, 1, 1), 40)
    t = date(2025, 2, 10)
    base = pp.features(days, t, 5)
    assert base is not None
    changed = {d: list(v) for d, v in days.items()}
    changed[t] = [999.0] * 24  # the target day's own prices must not matter
    changed[t + timedelta(days=1)] = [999.0] * 24
    assert pp.features(changed, t, 5) == base
    del changed[t - timedelta(days=1)]
    assert pp.features(changed, t, 5) is None


def test_fit_predict_shapes_sorted_and_deterministic() -> None:
    days = synthetic_days(date(2024, 1, 1), 200)
    until = date(2024, 6, 1)
    a = pp.fit(days, until, params={"n_estimators": 20})
    b = pp.fit(days, until, params={"n_estimators": 20})
    t = until + timedelta(days=2)
    qa, qb = a.predict(days, t), b.predict(days, t)
    assert qa is not None and qb is not None
    assert qa.shape == (24, 13)
    assert (np.diff(qa, axis=1) >= 0).all()
    assert np.array_equal(qa, qb)


def test_fit_refuses_a_short_history() -> None:
    days = synthetic_days(date(2024, 1, 1), 40)
    try:
        pp.fit(days, date(2024, 2, 1))
    except ValueError:
        return
    raise AssertionError("expected ValueError")


def test_baselines_and_pinball() -> None:
    days = synthetic_days(date(2025, 1, 1), 40)
    t = date(2025, 2, 5)
    base = pp.baselines(days, t)
    assert base is not None
    assert base["persistence"] == days[t - timedelta(days=1)]
    assert base["last_week"] == days[t - timedelta(days=7)]
    y = np.asarray(days[t])
    q = np.tile(y[:, None], (1, 13))
    assert pp.pinball(y, q) == 0.0
    assert pp.pinball(y, q + 10) > 0.0
    assert datetime(2026, 1, 1, tzinfo=UTC).year == 2026
