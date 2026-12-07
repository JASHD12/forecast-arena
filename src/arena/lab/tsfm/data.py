"""Windows of consecutive complete days for the day-patch transformer (T514)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date, timedelta

import numpy as np

from arena.calendar_de import is_holiday


def calendar(d: date) -> tuple[int, int, int]:
    """(weekday, month - 1, holiday) of a day."""
    return d.weekday(), d.month - 1, int(is_holiday(d))


def window_starts(
    days: Mapping[date, Sequence[float]], length: int, last_target: date
) -> list[date]:
    """Start days of every run of `length` consecutive complete days whose last day is
    on or before `last_target`."""
    out = []
    for s in sorted(days):
        end = s + timedelta(days=length - 1)
        if end > last_target:
            break
        if all(s + timedelta(days=i) in days for i in range(length)):
            out.append(s)
    return out


def make_window(
    days: Mapping[date, Sequence[float]], start: date, n_in: int
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Inputs (n_in, 24), targets (n_in, 24) = the next day of each input day, and the
    calendar (n_in, 3) of the target days."""
    ds = [start + timedelta(days=i) for i in range(n_in + 1)]
    arr = np.asarray([days[d] for d in ds], dtype=np.float32)
    cal = np.asarray([calendar(d) for d in ds[1:]], dtype=np.int64)
    return arr[:-1], arr[1:], cal


def batch(
    days: Mapping[date, Sequence[float]], starts: Sequence[date], n_in: int
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Stack windows into arrays (b, n_in, 24), (b, n_in, 24), (b, n_in, 3)."""
    parts = [make_window(days, s, n_in) for s in starts]
    return (
        np.stack([p[0] for p in parts]),
        np.stack([p[1] for p in parts]),
        np.stack([p[2] for p in parts]),
    )


def context_for(
    days: Mapping[date, Sequence[float]], target: date, n_in: int
) -> tuple[np.ndarray, np.ndarray] | None:
    """The `n_in` days before `target` and the calendar of the days they predict (the last
    one is `target` itself); None when a day is missing."""
    ds = [target - timedelta(days=n_in - i) for i in range(n_in)]
    if any(d not in days for d in ds):
        return None
    x = np.asarray([days[d] for d in ds], dtype=np.float32)
    cal = np.asarray([calendar(d + timedelta(days=1)) for d in ds], dtype=np.int64)
    return x, cal
