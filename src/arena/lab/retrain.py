"""Monthly retrain rule for the fine-tuned model (T281b), as fixed in `lab/prereg/qlora-retrain.md`.

Only the rule is code here: when a retrain is due, which days train, validate and hold out, and
whether the candidate replaces the live model. The training itself (MLX LoRA on the owner's Mac)
waits for the smoke run (T281a). Replayed days only, never live outcomes (I8); a promotion is never
automatic: the result is a pull request the owner merges (rule 5).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta

from arena.scoring.stats import Interval, paired_brier_difference

MIN_DAYS_SINCE_CUT = 28
HELD_OUT_DAYS = 30
VALIDATION_DAYS = 30
GAP_DAYS = 60  # train ends this many days before the new cut


@dataclass(frozen=True)
class Windows:
    """Inclusive date ranges of one retrain."""

    train_end: date
    validation: tuple[date, date]
    held_out: tuple[date, date]
    cut: date


def is_due(live_cut: date, newest_outcome_day: date) -> bool:
    """Rule 1: retrain only when the newest day with a known outcome is at least 28 days after
    the live model's training cut."""
    return (newest_outcome_day - live_cut).days >= MIN_DAYS_SINCE_CUT


def windows(cut: date) -> Windows:
    """Rule 2: train up to cut - 60 days, validate (Platt fit) on the next 30, hold out the final
    30 days before the cut."""
    train_end = cut - timedelta(days=GAP_DAYS)
    val = (train_end + timedelta(days=1), train_end + timedelta(days=VALIDATION_DAYS))
    held = (cut - timedelta(days=HELD_OUT_DAYS - 1), cut)
    return Windows(train_end=train_end, validation=val, held_out=held, cut=cut)


@dataclass(frozen=True)
class Verdict:
    """Promote or keep, with both numbers (rule 4)."""

    promote: bool
    reason: str
    difference: Interval | None


def decide(
    days: Sequence[date],
    p_live: Sequence[float],
    p_candidate: Sequence[float],
    outcomes: Sequence[int],
) -> Verdict:
    """Rule 4 on the same held-out questions: Brier(candidate) - Brier(live) with a paired
    day-block interval. Promote when the candidate is not worse (difference at most 0); keep
    when it is worse. The conservative reading of "does not exclude the live model being better"
    is that a worse mean never promotes, whatever the interval."""
    if not days:
        return Verdict(False, "no held-out questions: keep the live model", None)
    iv = paired_brier_difference(days, p_candidate, p_live, outcomes)
    numbers = (
        f"difference {iv.estimate:+.4f} (95% interval {iv.low:+.4f} to {iv.high:+.4f}, "
        f"{iv.n} questions on {iv.days} days)"
    )
    if iv.estimate <= 0:
        return Verdict(True, f"candidate not worse than the live model: {numbers}", iv)
    return Verdict(False, f"candidate worse than the live model: {numbers}; keep", iv)
