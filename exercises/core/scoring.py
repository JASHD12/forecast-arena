"""Exercise 2 (T551): Brier score, a day-block bootstrap and a reliability table. Write it yourself.

The project's version is `src/arena/scoring/core.py` and `stats.py` (read them after you finish).

- `brier(p, y)`: mean of (clip(p, 0.01, 0.99) - y) ** 2 over lists of equal length.
- `paired_day_bootstrap(days, a, b, y, replicates=2000, seed=0)`: the mean of the per-question
  differences brier_term(a) - brier_term(b) and a 95% percentile interval, where each replicate
  resamples whole *days* with replacement (all questions of a drawn day come along). Return
  (mean, low, high).
- `reliability(p, y, bins=10)`: equal-width bins on [0, 1] (p == 1.0 goes in the last bin); for
  each non-empty bin return (mean predicted p, observed frequency of y == 1, count), in bin order.

Interview angle: why resample days and not questions? What does a reliability table show that the
Brier score hides?
"""

from __future__ import annotations

from collections.abc import Hashable, Sequence


def brier(p: Sequence[float], y: Sequence[int]) -> float:
    raise NotImplementedError


def paired_day_bootstrap(
    days: Sequence[Hashable],
    a: Sequence[float],
    b: Sequence[float],
    y: Sequence[int],
    replicates: int = 2000,
    seed: int = 0,
) -> tuple[float, float, float]:
    raise NotImplementedError


def reliability(
    p: Sequence[float], y: Sequence[int], bins: int = 10
) -> list[tuple[float, float, int]]:
    raise NotImplementedError
