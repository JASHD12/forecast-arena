"""The daily update of `llm_own` (T445): rolling scores, promote-or-keep and the drift alarm.

The rule, margin, window and alarm length are frozen in `lab/prereg/llm-own-r1.md`. This module
only *reads* the ledger (I2) and decides; the candidate adapter is trained elsewhere (a CPU step if
a timing run showed it fits, else the owner's weekly notebook, HUMAN_TODO H61). The dry run
prints what the decision would be and writes nothing.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import asdict, dataclass
from datetime import date, timedelta

from arena.lab.own_promote import ALARM_DAYS, WINDOW_DAYS, Decision, decide, drift_alarm
from arena.scoring.core import Record


def daily_briers(rec: Record, forecaster_id: str) -> dict[date, float]:
    """Mean Brier of a forecaster per batch day over resolved, non-voided questions."""
    sums: dict[date, list[float]] = defaultdict(list)
    for s in rec.scored:
        if s.forecaster_id == forecaster_id:
            sums[s.batch_date].append((s.probability - s.outcome) ** 2)
    return {d: sum(v) / len(v) for d, v in sums.items()}


def window_brier(daily: dict[date, float], today: date, days: int = WINDOW_DAYS) -> float | None:
    """Mean of the daily Briers over the last `days` days before `today` (None if empty)."""
    vals = [v for d, v in daily.items() if today - timedelta(days=days) <= d < today]
    return sum(vals) / len(vals) if vals else None


@dataclass(frozen=True)
class UpdateReport:
    """What the daily step found and decided."""

    day: str
    own_window_brier: float | None
    ml_window_brier: float | None
    candidate_brier: float | None
    decision: Decision
    drift_alarm: bool


def report(
    rec: Record, today: date, candidate_brier: float | None = None, forecaster_id: str = "llm_own"
) -> UpdateReport:
    """Decide for `today` from the ledger: promote-or-keep and the drift alarm."""
    own, ml = daily_briers(rec, forecaster_id), daily_briers(rec, "ml")
    cur = window_brier(own, today)
    common = sorted(set(own) & set(ml))[-ALARM_DAYS:]
    alarm = drift_alarm([own[d] for d in common], [ml[d] for d in common])
    return UpdateReport(
        today.isoformat(),
        cur,
        window_brier(ml, today),
        candidate_brier,
        decide(cur, candidate_brier),
        alarm,
    )


def as_dict(r: UpdateReport) -> dict[str, object]:
    """JSON-ready form of a report."""
    return asdict(r)
