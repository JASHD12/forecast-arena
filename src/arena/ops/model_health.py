"""Model health from the ledger: probability drift, Brier change and calibration gap (T524).

Compares each forecaster's resolved forecasts of the last `recent_days` batch days with its own
earlier ones. Informational and warn-only: it never fails a run and changes no forecaster (I8).
Every figure is computed from the scored ledger records by this code (I5).
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date, timedelta

import numpy as np

from arena.scoring.core import Scored

PSI_WARN = 0.25  # the usual "major shift" limit of the population stability index
BRIER_WARN = 0.05  # worsening of the mean Brier score that is flagged
MIN_N = 30  # fewer resolved forecasts in either window: no verdict
BINS = 10


def psi(reference: Sequence[float], current: Sequence[float], bins: int = BINS) -> float:
    """Population stability index of two probability samples (equal-width bins on 0 to 1).

    0 means the same distribution; above 0.25 is conventionally a major shift."""
    if not reference or not current:
        raise ValueError("both samples need values")
    edges = np.linspace(0.0, 1.0, bins + 1)
    eps = 1e-4

    def share(x: Sequence[float]) -> np.ndarray:
        h, _ = np.histogram(np.clip(np.asarray(x, dtype=float), 0.0, 1.0), bins=edges)
        s = h / max(len(x), 1)
        floored: np.ndarray = np.maximum(s, eps)
        return floored

    a, b = share(reference), share(current)
    return float(np.sum((b - a) * np.log(b / a)))


@dataclass(frozen=True)
class HealthRow:
    """One forecaster's health against its own history."""

    forecaster_id: str
    n_ref: int
    n_recent: int
    brier_ref: float | None
    brier_recent: float | None
    brier_change: float | None
    psi: float | None
    gap_recent: float | None  # mean forecast minus observed rate in the recent window
    status: str  # "ok" | "warn" | "too few"
    reasons: tuple[str, ...]


def _brier(rows: Iterable[Scored]) -> float:
    return float(np.mean([(r.probability - r.outcome) ** 2 for r in rows]))


def model_health(
    scored: Sequence[Scored],
    forecasters: Iterable[str],
    today: date,
    recent_days: int = 14,
) -> list[HealthRow]:
    """Health rows for the given forecasters, as of `today` (recent window ends yesterday)."""
    cut = today - timedelta(days=recent_days)
    by: dict[str, list[Scored]] = defaultdict(list)
    for s in scored:
        by[s.forecaster_id].append(s)
    out: list[HealthRow] = []
    for fid in forecasters:
        rows = by.get(fid, [])
        ref = [r for r in rows if r.batch_date < cut]
        cur = [r for r in rows if cut <= r.batch_date < today]
        if len(ref) < MIN_N or len(cur) < MIN_N:
            out.append(
                HealthRow(fid, len(ref), len(cur), None, None, None, None, None, "too few", ())
            )
            continue
        b0, b1 = _brier(ref), _brier(cur)
        p = psi([r.probability for r in ref], [r.probability for r in cur])
        gap = float(np.mean([r.probability for r in cur]) - np.mean([r.outcome for r in cur]))
        reasons = []
        if p > PSI_WARN:
            reasons.append(f"probabilities shifted (PSI {p:.2f} > {PSI_WARN})")
        if b1 - b0 > BRIER_WARN:
            reasons.append(f"Brier worsened by {b1 - b0:.3f}")
        out.append(
            HealthRow(
                fid,
                len(ref),
                len(cur),
                round(b0, 4),
                round(b1, 4),
                round(b1 - b0, 4),
                round(p, 3),
                round(gap, 3),
                "warn" if reasons else "ok",
                tuple(reasons),
            )
        )
    return out
