"""Promote-or-keep and the drift alarm of the daily `llm_own` update (T442, SPEC rule fixed in
`lab/prereg/llm-own-r1.md`): the margin, the window and the alarm length are frozen there."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

MARGIN = 0.003  # a candidate is promoted unless it is worse than the current one by more
WINDOW_DAYS = 14
ALARM_DAYS = 7


@dataclass(frozen=True)
class Decision:
    """Whether the candidate adapter replaces the current one, and why."""

    promote: bool
    reason: str


def decide(
    current_brier: float | None, candidate_brier: float | None, margin: float = MARGIN
) -> Decision:
    """Promote the candidate unless its rolling-window Brier is worse by more than `margin`."""
    if candidate_brier is None:
        return Decision(False, "no candidate score: keep the current adapter")
    if current_brier is None:
        return Decision(True, "no current adapter: the candidate is the first")
    if candidate_brier - current_brier > margin:
        return Decision(
            False,
            f"candidate worse by {candidate_brier - current_brier:.4f} "
            f"(more than {margin:g}): keep",
        )
    return Decision(True, f"candidate within {margin:g} of or better than the current one: promote")


def version_name(day: date, revision: str = "r1") -> str:
    """The visible daily version: `llm_own-r1-dYYYYMMDD`."""
    return f"llm_own-{revision}-d{day:%Y%m%d}"


def drift_alarm(
    own_daily: Sequence[float], ml_daily: Sequence[float], days: int = ALARM_DAYS
) -> bool:
    """True when the last `days` daily Briers of `llm_own` are all worse than `ml`'s."""
    if len(own_daily) < days or len(ml_daily) < days:
        return False
    return all(o > m for o, m in zip(own_daily[-days:], ml_daily[-days:], strict=True))
