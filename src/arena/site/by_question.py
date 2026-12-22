"""The record grouped by question, built once per build (T629).

A page, an API row and a chat entry per question each used to scan the whole record, so the
work grew with the square of the record.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date
from typing import Protocol

from arena.models import Forecast, Question, Skip
from arena.scoring.core import Record


class _Row(Protocol):
    @property
    def question_id(self) -> str: ...


def _group[R: _Row](rows: Iterable[R]) -> dict[str, list[R]]:
    out: dict[str, list[R]] = defaultdict(list)
    for row in rows:
        out[row.question_id].append(row)
    return dict(out)


@dataclass(frozen=True)
class ByQuestion:
    """Forecasts and skips per question id, in the order of the record."""

    forecasts: dict[str, list[Forecast]]
    skips: dict[str, list[Skip]]
    #: the questions the graph agent answered, per topic and batch day
    graph: dict[tuple[str, date], list[Question]] = field(default_factory=dict)

    @classmethod
    def of(cls, rec: Record) -> ByQuestion:
        """Group `rec`, reading each of its rows once."""
        graph: dict[tuple[str, date], list[Question]] = defaultdict(list)
        for f in rec.forecasts:
            q = rec.questions.get(f.question_id)
            if f.forecaster_id == "agent_graph" and q is not None:
                graph[q.domain, q.batch_date].append(q)
        return cls(_group(rec.forecasts), _group(rec.skips), dict(graph))
