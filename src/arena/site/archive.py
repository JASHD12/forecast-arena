"""The question archive in parts (T620): the newest days on the first page, one part per week for
the rest, and one compact index that the browser searches.

A page with every question grows by about 11 KB a day; these pages keep their size. Without
JavaScript every question stays two clicks away: first page, week, question."""

from __future__ import annotations

import json
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timedelta
from itertools import groupby

from arena.models import Question
from arena.naming import domain_name, plain_title
from arena.scoring.core import Record

#: Batch days listed on the first archive page and on each topic's page.
RECENT_DAYS = 14

Day = tuple[date, list[Question]]


@dataclass(frozen=True)
class Week:
    """One weekly part: its name (`2026-W51`), its Monday and its days, newest first."""

    name: str
    monday: date
    days: list[Day]

    @property
    def page(self) -> str:
        return f"week-{self.name}.html"

    @property
    def sunday(self) -> date:
        return self.monday + timedelta(days=6)

    @property
    def total(self) -> int:
        return sum(len(qs) for _, qs in self.days)


def by_day(questions: Iterable[Question]) -> list[Day]:
    """The questions grouped by batch day, newest first."""
    ordered = sorted(questions, key=lambda q: (q.batch_date, q.question_id), reverse=True)
    return [(day, list(qs)) for day, qs in groupby(ordered, key=lambda q: q.batch_date)]


def by_week(days: list[Day]) -> list[Week]:
    """Whole ISO weeks, newest first."""
    return [
        Week(f"{monday.isocalendar().year}-W{monday.isocalendar().week:02d}", monday, list(group))
        for monday, group in groupby(days, key=lambda d: d[0] - timedelta(days=d[0].weekday()))
    ]


def older_weeks(days: list[Day]) -> list[Week]:
    """The weeks with at least one day that the first page no longer shows."""
    if len(days) <= RECENT_DAYS:
        return []
    newest_hidden = days[RECENT_DAYS][0]
    return [w for w in by_week(days) if w.monday <= newest_hidden]


def answer_state(rec: Record, question_id: str) -> str:
    """`yes`, `no`, `open` or `void`. A later source revision does not void the first answer."""
    void, answer = rec.voids.get(question_id), rec.resolutions.get(question_id)
    if void and not (void.reason_code == "source_revised" and answer):
        return "void"
    if answer is None:
        return "open"
    return "yes" if answer.outcome == 1 else "no"


def search_index(days: list[Day], rec: Record) -> str:
    """The search file: per day, `[id, topic, title, state]` of each question."""
    topics = sorted({q.domain for _, qs in days for q in qs})
    return json.dumps(
        {
            "topics": {t: domain_name(t) for t in topics},
            "days": [
                [
                    day.isoformat(),
                    [
                        [q.question_id, q.domain, plain_title(q), answer_state(rec, q.question_id)]
                        for q in qs
                    ],
                ]
                for day, qs in days
            ],
        },
        ensure_ascii=False,
        separators=(",", ":"),
    )
