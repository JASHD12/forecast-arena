"""The ForecastBench question file: parsing, and what each question asks for.

Format: https://github.com/forecastingresearch/forecastbench/wiki/How-to-submit-to-ForecastBench
(read 2026-12-30). The page says 500 questions and names the sources, but the file of
2026-12-20 holds 485 questions from other sources, so neither is assumed here. A question
with a list of resolution dates is a `dataset` question, every other one a `market` question.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from datetime import date
from typing import Any, Literal

from arena.sources.http import HttpClient, HttpError

RAW = (
    "https://raw.githubusercontent.com/forecastingresearch/forecastbench-datasets/main/"
    "datasets/question_sets/{due}-llm.json"
)
Kind = Literal["market", "dataset"]
Key = tuple[str, str]


class QuestionFileError(ValueError):
    """The question file does not have the documented shape."""


class NotPublished(Exception):
    """The question file of this round is not online yet."""


@dataclass(frozen=True)
class FBQuestion:
    """One question. `dates` is empty for a market question."""

    id: str
    source: str
    question: str
    resolution_criteria: str
    background: str
    market_criteria: str
    opened: str
    closes: str
    frozen_on: str
    freeze_value: str
    freeze_explanation: str
    dates: tuple[str, ...]

    @property
    def key(self) -> Key:
        """Source and id: ids are only unique within a source."""
        return (self.source, self.id)

    @property
    def kind(self) -> Kind:
        """`dataset` when the file asks for forecasts at several dates, else `market`."""
        return "dataset" if self.dates else "market"

    def text(self, due: date) -> str:
        """The question with the due date filled in; `{resolution_date}` stays readable."""
        return self.question.replace("{forecast_due_date}", due.isoformat()).replace(
            "{resolution_date}", "the resolution date"
        )


@dataclass(frozen=True)
class QuestionSet:
    """A parsed question file."""

    due: date
    name: str
    sha256: str
    questions: tuple[FBQuestion, ...]
    combinations_skipped: int = 0
    by_key: dict[Key, FBQuestion] = field(default_factory=dict, compare=False, repr=False)

    def of_kind(self, kind: Kind) -> list[FBQuestion]:
        """The questions of one kind, in file order."""
        return [q for q in self.questions if q.kind == kind]


def _text(raw: dict[str, Any], name: str) -> str:
    value = raw.get(name)
    return "" if value in (None, "N/A") else str(value)


def _one(raw: dict[str, Any]) -> FBQuestion:
    dates = raw.get("resolution_dates")
    if isinstance(dates, list):
        if not dates:
            raise QuestionFileError(f"{raw.get('source')}/{raw.get('id')}: no resolution dates")
        parsed = tuple(date.fromisoformat(str(d)[:10]).isoformat() for d in dates)
        if len(set(parsed)) != len(parsed):
            raise QuestionFileError(f"{raw.get('source')}/{raw.get('id')}: repeated dates")
    elif dates in (None, "N/A"):
        parsed = ()
    else:
        raise QuestionFileError(f"{raw.get('source')}/{raw.get('id')}: odd dates {dates!r}")
    for name in ("id", "source", "question"):
        if not raw.get(name):
            raise QuestionFileError(f"a question has no `{name}`")
    return FBQuestion(
        id=str(raw["id"]),
        source=str(raw["source"]),
        question=str(raw["question"]),
        resolution_criteria=_text(raw, "resolution_criteria"),
        background=_text(raw, "background"),
        market_criteria=_text(raw, "market_info_resolution_criteria"),
        opened=_text(raw, "market_info_open_datetime"),
        closes=_text(raw, "market_info_close_datetime"),
        frozen_on=_text(raw, "freeze_datetime")[:10],
        freeze_value=_text(raw, "freeze_datetime_value"),
        freeze_explanation=_text(raw, "freeze_datetime_value_explanation"),
        dates=parsed,
    )


def parse(data: bytes) -> QuestionSet:
    """Read a question file. Combination questions of older rounds (a list as id) are left out."""
    try:
        doc = json.loads(data)
        due = date.fromisoformat(doc["forecast_due_date"])
        name, raw = str(doc["question_set"]), doc["questions"]
    except (ValueError, KeyError, TypeError) as exc:
        raise QuestionFileError(f"not a question file: {exc}") from exc
    if not isinstance(raw, list) or not raw:
        raise QuestionFileError("the file holds no questions")
    single = [x for x in raw if not isinstance(x.get("id"), list)]
    questions = tuple(_one(x) for x in single)
    by_key = {q.key: q for q in questions}
    if len(by_key) != len(questions):
        raise QuestionFileError("two questions share a source and an id")
    sha = hashlib.sha256(data).hexdigest()
    return QuestionSet(due, name, sha, questions, len(raw) - len(single), by_key)


def fetch(http: HttpClient, due: date) -> bytes:
    """Download the question file of one round; `NotPublished` while it answers 404."""
    try:
        return http.get(RAW.format(due=due.isoformat())).body
    except HttpError as exc:
        if exc.status == 404:
            raise NotPublished(f"no question file for {due} yet") from exc
        raise
