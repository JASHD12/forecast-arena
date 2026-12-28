"""The registered live comparison of the experimental forecasters (T638).

`lab/prereg/live-agents-comparison.md`, read as DECISIONS 2026-12-28 fixes it: each forecaster is
judged once, on its own first 30 official batch days, against `agent`, `ml` and `base_rate`, on the
questions both answered. A new version restarts the window. A day without a scored forecast (an
outage, a missed batch) does not count, and a day still waiting for answers keeps the window open.

`comparison` shows day counts only until **every** window is complete, so there is no early look.
Pure functions over the ledger record; no I/O.
"""

from __future__ import annotations

import math
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date
from typing import Any

from arena.llm.client import Usage
from arena.llm.pricing import price_for
from arena.llm.spend import cost_usd
from arena.models import Forecast
from arena.scoring.core import Record, Scored, excluded
from arena.scoring.stats import brier_terms, paired_brier_difference

#: Every experimental forecaster that was live on 2026-12-28.
COMPARED: tuple[str, ...] = (
    "llm_local_ft",
    "agent_skills",
    "agent_committee",
    "agent_analyst",
    "agent_hybrid",
    "agent_graph_skills",
    "agent_hybrid_skills",
    "bandit_hedge",
)
#: The owner's list (H112): these stop after their window unless they meet H-L1 and H-L4.
RETIRING = frozenset(COMPARED) - {"agent_analyst", "bandit_hedge"}
BASELINE = "agent"
REFERENCES: tuple[str, ...] = (BASELINE, "ml", "base_rate")
#: A `budget_exhausted` skip of one of these on a window day fails H-L4.
CORE: tuple[str, ...] = ("base_rate", "persistence", "ml", "llm_context", "agent")
WINDOW_DAYS = 30
MIN_TOPIC = 30
MAX_COST_RATIO = 1.5


@dataclass
class Window:
    """A forecaster's own official batch days under its current version."""

    version: str = ""
    days: list[date] = field(default_factory=list)
    #: questions of these days, or of a day not counted yet, that have no answer
    waiting: int = 0

    @property
    def complete(self) -> bool:
        """True when the last day is reached and every answer up to it has arrived."""
        return len(self.days) == WINDOW_DAYS and self.waiting == 0


def own_window(rec: Record, start: date, forecaster_id: str) -> Window:
    """The first 30 official days with a scored forecast; a new version starts again at zero."""
    by_day: dict[date, list[Forecast]] = {}
    for f in rec.forecasts:
        q = rec.questions.get(f.question_id)
        if q is not None and f.forecaster_id == forecaster_id and q.batch_date >= start:
            by_day.setdefault(q.batch_date, []).append(f)
    w = Window()
    for day in sorted(by_day):
        versions = {f.forecaster_version for f in by_day[day]}
        if versions != {w.version}:
            w = Window(version=by_day[day][-1].forecaster_version)
        kept = [f.question_id for f in by_day[day] if not excluded(rec, f.question_id)]
        answered = sum(q in rec.resolutions for q in kept)
        w.waiting += len(kept) - answered
        if answered:
            w.days.append(day)
        if len(w.days) == WINDOW_DAYS:
            break
    return w


def _by_question(scored: Sequence[Scored], forecaster_id: str) -> dict[str, Scored]:
    return {s.question_id: s for s in scored if s.forecaster_id == forecaster_id}


def _pair(name: str, mine: Sequence[Scored], ref: dict[str, Scored], topic: str) -> dict[str, Any]:
    """One paired Brier difference; negative favours the compared forecaster."""
    y = [s.outcome for s in mine]
    pa = [s.probability for s in mine]
    pb = [ref[s.question_id].probability for s in mine]
    days = [s.batch_date for s in mine]
    iv = paired_brier_difference(days, pa, pb, y)
    if topic != "overall" and iv.n < MIN_TOPIC:
        label = "too early to tell"
    elif not iv.excludes_zero:
        label = "no difference shown"
    else:
        label = "better" if iv.high < 0 else "worse"
    return {
        "reference": name,
        "slice": topic,
        "n": iv.n,
        "days": iv.days,
        "brier": sum(brier_terms(pa, y)) / iv.n,
        "brier_reference": sum(brier_terms(pb, y)) / iv.n,
        "diff": iv.estimate,
        "low": iv.low,
        "high": iv.high,
        "label": label,
    }


def forecast_cost(f: Forecast) -> float:
    """US$ of one forecast at list prices; 0 without a paid model, never a guess (I6)."""
    provider, model = f.meta.get("provider"), f.meta.get("model")
    if provider is None:
        return 0.0  # code only, for example `bandit_hedge`
    price = price_for(str(provider), str(model))
    if price == (0.0, 0.0):
        return 0.0
    if price is None or "usage" not in f.meta:
        raise ValueError(f"no price or no token count for {f.forecaster_id} on {f.question_id}")
    return cost_usd(Usage(**f.meta["usage"]), price)


def _mean_cost(rec: Record, forecaster_id: str, questions: set[str]) -> float:
    costs = {
        f.question_id: forecast_cost(f)
        for f in rec.forecasts
        if f.forecaster_id == forecaster_id and f.question_id in questions
    }
    return sum(costs.values()) / len(costs)


def _skips(rec: Record, ids: Sequence[str], first: date, last: date) -> Counter[str]:
    """Skips by reason of the given forecasters between two batch days."""
    return Counter(
        s.reason_code
        for s in rec.skips
        if s.forecaster_id in ids
        and (q := rec.questions.get(s.question_id)) is not None
        and first <= q.batch_date <= last
    )


def judge(rec: Record, forecaster_id: str, window: Window) -> dict[str, Any]:
    """H-L1 to H-L4 for one forecaster with a complete window."""
    if not window.complete:
        raise ValueError(f"the window of {forecaster_id} is not complete")
    days = set(window.days)
    mine = [s for s in _by_question(rec.scored, forecaster_id).values() if s.batch_date in days]
    results: list[dict[str, Any]] = []
    paired: dict[str, set[str]] = {}
    for name in REFERENCES:
        ref = _by_question(rec.scored, name)
        both = [s for s in mine if s.question_id in ref]
        if not both:
            raise ValueError(f"{forecaster_id} and {name} have no question in common")
        paired[name] = {s.question_id for s in both}
        results.append(_pair(name, both, ref, "overall"))
        for topic in sorted({s.domain for s in both}):
            results.append(_pair(name, [s for s in both if s.domain == topic], ref, topic))
    overall = {r["reference"]: r for r in results if r["slice"] == "overall"}
    cost = _mean_cost(rec, forecaster_id, paired[BASELINE])
    cost_agent = _mean_cost(rec, BASELINE, paired[BASELINE])
    first, last = window.days[0], window.days[-1]
    core_stopped = _skips(rec, CORE, first, last)["budget_exhausted"]
    h1 = overall[BASELINE]["high"] < 0
    limit = MAX_COST_RATIO * cost_agent
    # exactly at the limit is allowed, whatever the rounding of the sums
    h4 = core_stopped == 0 and (cost <= limit or math.isclose(cost, limit))
    skips = _skips(rec, (forecaster_id,), first, last)
    skips.pop("not_sampled", None)  # not asked, so not a missing answer
    return {
        "forecaster_id": forecaster_id,
        "version": window.version,
        "first_day": first.isoformat(),
        "last_day": last.isoformat(),
        "official_days": len(window.days),
        "comparisons": results,
        "skips": dict(sorted(skips.items())),
        "cost_per_question_usd": cost,
        "agent_cost_per_question_usd": cost_agent,
        "core_budget_skips": core_stopped,
        "H-L1": h1,
        "H-L2": not overall["ml"]["low"] > 0,
        "H-L4": h4,
        "on_retirement_list": forecaster_id in RETIRING,
        "meets_exception": h1 and h4,
    }


def comparison(rec: Record, start: date, compared: Sequence[str] = COMPARED) -> dict[str, Any]:
    """Day counts while any window is open; the results of all of them once none is."""
    windows = {f: own_window(rec, start, f) for f in compared}
    counts = {
        f: {
            "official_days": len(w.days),
            "needed": WINDOW_DAYS,
            "waiting_for_answers": w.waiting,
            "first_day": w.days[0].isoformat() if w.days else None,
            "complete": w.complete,
        }
        for f, w in windows.items()
    }
    if not all(w.complete for w in windows.values()):
        return {"status": "pending", "windows": counts}
    return {
        "status": "complete",
        "windows": counts,
        "results": [judge(rec, f, w) for f, w in windows.items()],
    }
