"""The fair game (T623): one fixed round of five charted questions per batch day.

The round is chosen from the questions that have a chart, by a hash of the question id only, so
neither forecasts nor answers can influence it. The page shows each chart as it was known at
forecast time, the visitor answers, and only then sees the forecasters and the answer.

`data/play/<day>.json` holds one round. Nothing a visitor types reaches the ledger (I4).
"""

from __future__ import annotations

import hashlib
from collections import defaultdict
from collections.abc import Callable, Iterable
from datetime import date
from typing import Any

from arena.ledger import Ledger
from arena.models import Question
from arena.naming import domain_name, plain_title
from arena.scoring.boards import COMMON_GROUP
from arena.scoring.core import Record, excluded
from arena.site.shaping import _question_chart, question_href

ROUND_SIZE = 5
RULE = "play-v1:"


def _rank(question: Question) -> str:
    return hashlib.sha256((RULE + question.question_id).encode()).hexdigest()


def choose(questions: Iterable[Question]) -> list[Question]:
    """The round of one day: the lowest hash of each topic, then the lowest of the rest, up to
    five; played in hash order."""
    ranked = sorted(questions, key=_rank)
    first: dict[str, Question] = {}
    for q in ranked:
        first.setdefault(q.domain, q)
    lead = list(first.values())[:ROUND_SIZE]
    rest = [q for q in ranked if q not in lead]
    return sorted(lead + rest[: ROUND_SIZE - len(lead)], key=_rank)


def _state(rec: Record, qid: str) -> str:
    if excluded(rec, qid):
        return "void"
    return "resolved" if qid in rec.resolutions else "open"


def _item(
    rec: Record, q: Question, chart: dict[str, Any], forecasts: dict[str, float]
) -> dict[str, Any]:
    data, state = chart["data"], _state(rec, q.question_id)
    res = rec.resolutions.get(q.question_id) if state == "resolved" else None
    return {
        "id": q.question_id,
        "title": plain_title(q),
        "topic": domain_name(q.domain),
        "text": q.text,
        "rule": q.resolution_rule,
        "url": question_href(q.question_id),
        "chart": str(chart["svg"]),
        "chart_key": str(chart["key"]),
        "chart_note": f"{data.title} ({data.unit}), as known at forecast time",
        "unit": data.unit,
        "points": dict(data.series),
        "threshold": data.reference[0] if data.reference else None,
        "lock": q.lock_time.strftime("%Y-%m-%d %H:%M UTC"),
        "due": q.resolve_after.strftime("%Y-%m-%d %H:%M UTC"),
        "forecasts": forecasts,
        "state": state,
        "outcome": None if res is None else res.outcome,
        "observed": None if res is None else res.observed_value,
    }


def rounds(ledger: Ledger, rec: Record) -> dict[date, dict[str, Any]]:
    """Every day's round, newest day first. A day without charts yet has no round."""
    by_q: dict[str, dict[str, float]] = defaultdict(dict)
    for f in rec.forecasts:
        q = rec.questions.get(f.question_id)
        if q is not None and f.forecaster_id in COMMON_GROUP and f.created_at < q.lock_time:
            by_q[f.question_id][f.forecaster_id] = round(f.probability, 4)
    by_day: dict[date, list[Question]] = defaultdict(list)
    for q in rec.questions.values():
        by_day[q.batch_date].append(q)
    out = {}
    for day in sorted(by_day, reverse=True):
        chart = _charts(ledger)
        charts = {q.question_id: c for q in by_day[day] if (c := chart(q)) is not None}
        chosen = choose(q for q in by_day[day] if q.question_id in charts)
        if chosen:
            items = [
                _item(rec, q, charts[q.question_id], by_q.get(q.question_id, {})) for q in chosen
            ]
            out[day] = {"day": day.isoformat(), "questions": items}
    return out


def _charts(ledger: Ledger) -> Callable[[Question], dict[str, Any] | None]:
    """Charts from the morning snapshots, without the observed value."""
    snaps: dict[tuple[str, date], dict[str, Any]] = {}
    return lambda q: _question_chart(ledger, snaps, q, None)
