"""Splits, leakage guards and sample weights for `llm_own` training (T442, I3).

Examples are plain rows. A split is by whole batch days: no day appears in two splits, validation
days precede the test days, and every training row precedes the validation block. The guards are
functions so the notebooks and the tests call the same code.
"""

from __future__ import annotations

import random
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class Example:
    """One training or evaluation row (the prompt is built from the as-of data elsewhere)."""

    question_id: str
    domain: str
    template: str
    batch_date: date
    outcome: int
    p_ml: float
    base_rate: float | None = None


@dataclass(frozen=True)
class Splits:
    """Train, validation and test rows by whole days."""

    train: tuple[Example, ...]
    val: tuple[Example, ...]
    test: tuple[Example, ...]


def split_by_days(
    rows: Sequence[Example],
    *,
    val_start: date,
    test_start: date,
    test_days_excluded: frozenset[date] = frozenset(),
) -> Splits:
    """Train before `val_start`, validation from `val_start` up to `test_start`, test from then on.

    `test_days_excluded` are days of the frozen external test sets: they never enter train or
    validation (the comparison sets of all agents are never trained on).
    """
    if not val_start < test_start:
        raise ValueError("validation must start before the test block")
    train = [r for r in rows if r.batch_date < val_start and r.batch_date not in test_days_excluded]
    val = [
        r
        for r in rows
        if val_start <= r.batch_date < test_start and r.batch_date not in test_days_excluded
    ]
    test = [r for r in rows if r.batch_date >= test_start]
    s = Splits(tuple(train), tuple(val), tuple(test))
    assert_no_leak(s)
    return s


def assert_no_leak(s: Splits) -> None:
    """No day in two splits and the chronological order train < validation < test."""
    days = [{r.batch_date for r in part} for part in (s.train, s.val, s.test)]
    if (days[0] & days[1]) or (days[0] & days[2]) or (days[1] & days[2]):
        raise ValueError("a batch day appears in two splits")
    if s.train and s.val and max(days[0]) >= min(days[1]):
        raise ValueError("a training day is not before the validation block")
    if s.val and s.test and max(days[1]) >= min(days[2]):
        raise ValueError("a validation day is not before the test block")


def assert_before(rows: Sequence[Example], cut: date) -> None:
    """Every row is strictly before `cut` (corpus and mid-training data)."""
    late = [r.question_id for r in rows if r.batch_date >= cut]
    if late:
        raise ValueError(f"{len(late)} rows on or after the cut {cut}: {late[:3]}")


def hard_case_weight(p_ml: float, outcome: int, *, near: float = 0.15, boost: float = 2.0) -> float:
    """Up-weight the cases where an analyst can add value: `ml` wrong or close to 50%."""
    wrong = (p_ml >= 0.5) != bool(outcome)
    return boost if wrong or abs(p_ml - 0.5) < near else 1.0


def threshold_levels(quantile_values: Sequence[float], seed: int, k: int = 5) -> list[float]:
    """Up to `k` thresholds drawn from a model's own quantiles (threshold augmentation).

    The thresholds come from the model's distribution, not from the outcome, so the set is not
    chosen with hindsight; the seed makes it reproducible.
    """
    values = sorted({round(v, 6) for v in quantile_values})
    if len(values) <= k:
        return values
    rng = random.Random(seed)
    return sorted(rng.sample(values, k))
