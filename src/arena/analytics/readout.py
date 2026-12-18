"""The pre-registered read-out of the live record (T546; `lab/prereg/live-readout-r1.md`).

Fixed windows: the first 30 (r1) and the first 60 (r2) official batch days. Questions: the common
set, every question all four common-group forecasters answered (SPEC 10). For each pre-registered
pair the read-out reports the paired Brier difference with a day-block bootstrap interval (SPEC 10)
and a Diebold-Mariano p-value; a difference is called *supported* only when the interval excludes
zero **and** the Holm-adjusted p-value of its family is below 0.05. The Holm step is stricter than
the site's wording rule, never looser: the read-out tests many topic pairs at once.

Before a window is complete the result is `pending` and no score is computed, so nothing can be
looked at early. Pure functions over `Scored` records; no I/O.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import asdict, dataclass
from datetime import date
from typing import Any

from arena.scoring.boards import COMMON_GROUP
from arena.scoring.core import Scored
from arena.scoring.stats import brier_terms, diebold_mariano, paired_brier_difference

#: (a, b, why) in the pre-registered order; negative differences favour `a`.
PAIRS: tuple[tuple[str, str, str], ...] = (
    ("agent", "ml", "primary: does the LLM agent beat the classical model?"),
    ("llm_context", "ml", "does an LLM given the same data beat the classical model?"),
    ("ml", "base_rate", "sanity: does the classical model beat the base rate live?"),
)
WINDOWS = {"r1": 30, "r2": 60}
ALPHA = 0.05
MIN_COMMON = 300  # SPEC 10: fewer resolved common-set forecasts is "too early to tell"
MIN_TOPIC = 30  # per topic: fewer common questions is "too early to tell"


@dataclass(frozen=True)
class Comparison:
    """One pair on one slice (overall or a topic)."""

    a: str
    b: str
    slice: str
    n: int
    days: int
    brier_a: float
    brier_b: float
    diff: float
    low: float
    high: float
    p_value: float | None
    p_holm: float | None
    label: str


def holm(p_values: Sequence[float | None]) -> list[float | None]:
    """Holm-Bonferroni adjusted p-values (step-down, monotone, capped at 1); None stays None."""
    present = [(p, i) for i, p in enumerate(p_values) if p is not None]
    idx = [i for _, i in sorted(present)]
    m = len(idx)
    out: list[float | None] = [None] * len(p_values)
    running = 0.0
    for rank, i in enumerate(idx):
        p = p_values[i]
        assert p is not None  # noqa: S101
        running = max(running, min(1.0, (m - rank) * p))
        out[i] = running
    return out


def window_days(scored: Sequence[Scored], start: date, length: int) -> list[date] | None:
    """The first `length` official batch days with resolved forecasts, or None if fewer exist."""
    days = sorted({s.batch_date for s in scored if s.batch_date >= start})
    return days[:length] if len(days) >= length else None


def common_set(scored: Sequence[Scored], days: set[date]) -> dict[str, dict[str, Scored]]:
    """question id -> forecaster -> record, for questions every common-group forecaster answered."""
    by: dict[str, dict[str, Scored]] = {}
    for s in scored:
        if s.batch_date in days and s.forecaster_id in COMMON_GROUP:
            by.setdefault(s.question_id, {})[s.forecaster_id] = s
    return {q: f for q, f in by.items() if all(g in f for g in COMMON_GROUP)}


def _compare(a: str, b: str, name: str, rows: list[dict[str, Scored]]) -> Comparison:
    days = [r[a].batch_date for r in rows]
    y = [r[a].outcome for r in rows]
    pa = [r[a].probability for r in rows]
    pb = [r[b].probability for r in rows]
    iv = paired_brier_difference(days, pa, pb, y)
    dm = diebold_mariano(days, brier_terms(pa, y), brier_terms(pb, y))
    return Comparison(
        a,
        b,
        name,
        len(rows),
        len(set(days)),
        sum(brier_terms(pa, y)) / len(rows),
        sum(brier_terms(pb, y)) / len(rows),
        iv.estimate,
        iv.low,
        iv.high,
        dm.p_value if dm else None,
        None,
        "",
    )


def _label(c: Comparison, minimum: int) -> str:
    if c.n < minimum:
        return "too early to tell"
    excludes_zero = c.low > 0 or c.high < 0
    if excludes_zero and c.p_holm is not None and c.p_holm < ALPHA:
        return f"supported: {c.a if c.diff < 0 else c.b} is better"
    return "no difference shown"


def readout(scored: Sequence[Scored], start: date, window: str) -> dict[str, Any]:
    """The read-out for one pre-registered window, or `pending` if it is not complete yet."""
    length = WINDOWS[window]
    days = window_days(scored, start, length)
    if days is None:
        have = len({s.batch_date for s in scored if s.batch_date >= start})
        return {"window": window, "status": "pending", "official_days": have, "needed": length}
    common = common_set(scored, set(days))
    rows = list(common.values())
    topics = sorted({r[COMMON_GROUP[0]].domain for r in rows})
    overall = [_compare(a, b, "overall", rows) for a, b, _ in PAIRS] if rows else []
    per_topic = [
        _compare(a, b, t, sub)
        for t in topics
        for sub in [[r for r in rows if r[COMMON_GROUP[0]].domain == t]]
        for a, b, _ in PAIRS
        if sub
    ]
    out: dict[str, Any] = {
        "window": window,
        "status": "complete",
        "first_day": days[0].isoformat(),
        "last_day": days[-1].isoformat(),
        "official_days": len(days),
        "common_questions": len(rows),
    }
    for key, family, minimum in (
        ("overall", overall, MIN_COMMON),
        ("topics", per_topic, MIN_TOPIC),
    ):
        adj = holm([c.p_value for c in family])
        done = []
        for c, p in zip(family, adj, strict=True):
            c2 = Comparison(**{**asdict(c), "p_holm": p})
            done.append(asdict(Comparison(**{**asdict(c2), "label": _label(c2, minimum)})))
        out[key] = done
    return out
