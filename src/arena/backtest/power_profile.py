"""Hourly price-profile model (`power_profile`): 13 quantiles for each hour of tomorrow.

Evaluation only (flag-off, never in the ledger; `lab/prereg/decision-value-r1.md`). Features use
only what is known at the lock of day B (09:30 UTC) for target day D = B + 1: the day-ahead
prices of day B and earlier (the prices of D are published after the auction, later than the
lock) plus the calendar. One LightGBM quantile model per level with the hour as a feature
(the `ml_power_lgbm` recipe). Berlin days with 23 or 25 hours are left out (two a year).
"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import numpy as np

from arena.calendar_de import is_holiday
from arena.decision.value import LEVELS
from arena.sources.smard import Point, berlin_day_hours, parse_chunk

HISTORY_DAYS = 7
Days = Mapping[date, Sequence[float]]


def load_cached_days(cache_dir: Path, filter_id: int = 4169) -> tuple[dict[date, list[float]], int]:
    """Complete 24-hour Berlin days from the on-disk SMARD cache, and the number of complete
    23/25-hour days that were left out."""
    points: dict[Any, float | None] = {}
    for path in sorted((cache_dir / "smard" / str(filter_id)).glob("hour_*.json")):
        body = path.read_text(encoding="utf-8").split("\n", 1)[1]
        for p in parse_chunk(json.loads(body)):
            points[p.start] = p.value
    return days_from_points([Point(k, v) for k, v in points.items()])


def days_from_points(points: Sequence[Point]) -> tuple[dict[date, list[float]], int]:
    """Group hourly points into complete Berlin days (24 hours only)."""
    by_start = {p.start: p.value for p in points}
    seen = sorted({p.start.astimezone(berlin_tz()).date() for p in points})
    days: dict[date, list[float]] = {}
    odd = 0
    for d in seen:
        hours = berlin_day_hours(d)
        vals = [by_start.get(h) for h in hours]
        if any(v is None for v in vals):
            continue
        if len(hours) != 24:
            odd += 1
            continue
        days[d] = [float(v) for v in vals if v is not None]
    return days, odd


def berlin_tz() -> Any:
    from arena.sources.smard import BERLIN

    return BERLIN


def features(days: Days, target: date, hour: int) -> list[float] | None:
    """Feature row for hour `hour` of `target`, as known at the lock of day `target - 1`."""
    b = target - timedelta(days=1)
    need = [b - timedelta(days=k) for k in range(HISTORY_DAYS)] + [target - timedelta(days=7)]
    if any(d not in days for d in need):
        return None
    last = days[b]
    same_hour = [days[b - timedelta(days=k)][hour] for k in range(HISTORY_DAYS)]
    return [
        float(hour),
        float(target.weekday()),
        float(target.month),
        float(is_holiday(target)),
        float(is_holiday(b)),
        last[hour],
        days[target - timedelta(days=7)][hour],
        float(np.mean(same_hour)),
        float(np.mean(last)),
        float(max(last)),
        float(min(last)),
        float(last[hour] - np.mean(last)),
    ]


def build_rows(days: Days, targets: Sequence[date]) -> tuple[np.ndarray, np.ndarray, list[date]]:
    """Design matrix and targets (24 rows per usable target day)."""
    x: list[list[float]] = []
    y: list[float] = []
    used: list[date] = []
    for t in targets:
        if t not in days:
            continue
        rows = [features(days, t, h) for h in range(24)]
        if any(r is None for r in rows):
            continue
        x.extend(r for r in rows if r is not None)
        y.extend(days[t])
        used.append(t)
    return np.asarray(x, float), np.asarray(y, float), used


class ProfileModel:
    """A fitted set of 13 quantile regressors; `predict` returns sorted (24, 13) quantiles."""

    def __init__(self, models: list[Any], trained_until: date) -> None:
        self.models = models
        self.trained_until = trained_until

    def predict(self, days: Days, target: date) -> np.ndarray | None:
        rows = [features(days, target, h) for h in range(24)]
        if any(r is None for r in rows):
            return None
        x = np.asarray(rows, float)
        q = np.column_stack([m.predict(x) for m in self.models])
        return np.sort(q, axis=1)  # rearrangement: quantiles never cross


def fit(
    days: Days,
    trained_until: date,
    *,
    first: date | None = None,
    seed: int = 0,
    params: dict[str, Any] | None = None,
) -> ProfileModel:
    """Fit on target days in [first, trained_until] (all known by the lock of the next day)."""
    from arena.forecasters.ml_power_lgbm import DEFAULT_PARAMS, fit_quantiles_lgbm

    start = first or min(days)
    targets = [start + timedelta(days=i) for i in range((trained_until - start).days + 1)]
    x, y, _ = build_rows(days, targets)
    if len(y) < 24 * 60:
        raise ValueError("too little history to fit the profile model")
    models = fit_quantiles_lgbm(x, y, {**DEFAULT_PARAMS, **(params or {})}, seed)
    return ProfileModel(models, trained_until)


def baselines(days: Days, target: date) -> dict[str, list[float]] | None:
    """The three baseline profiles (I7): yesterday, the same weekday last week, and the
    mean profile of the last 28 days."""
    b = target - timedelta(days=1)
    last28 = [b - timedelta(days=k) for k in range(28)]
    if b not in days or target - timedelta(days=7) not in days:
        return None
    have = [d for d in last28 if d in days]
    if len(have) < 20:
        return None
    return {
        "persistence": list(days[b]),
        "last_week": list(days[target - timedelta(days=7)]),
        "climatology": [float(np.mean([days[d][h] for d in have])) for h in range(24)],
    }


def pinball(y: np.ndarray, q: np.ndarray) -> float:
    """Mean pinball loss over hours and the 13 levels (y: (24,), q: (24, 13))."""
    tau = np.asarray(LEVELS)[None, :]
    d = y[:, None] - q
    return float(np.mean(np.maximum(tau * d, (tau - 1) * d)))
