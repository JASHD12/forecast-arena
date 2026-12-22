"""Static JSON API (T139): `api/v1/{questions,latest,leaderboard}.json` plus a JSON Schema
for each, generated from the same pydantic models that build the files.

Static files on GitHub Pages: no server, no keys, cacheable. Every value is derived from
the ledger at build time (I5). The leaderboard file says which scope it covers (official
record or rehearsal) and carries the same "too early to tell" label as the site.
"""

from __future__ import annotations

import json
from datetime import date, datetime
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field

from arena.naming import plain_title
from arena.scoring.boards import Board
from arena.scoring.core import Record, excluded
from arena.site.by_question import ByQuestion
from arena.site.participation import participants

API_VERSION = "v1"


class ForecastOut(BaseModel):
    """One published forecast."""

    forecaster_id: str
    forecaster_version: str
    probability: float = Field(ge=0, le=1, description="Published P(YES), not clipped")
    created_at: datetime = Field(description="Always before the question's lock_time")


class QuestionOut(BaseModel):
    """One question with its forecasts and, once known, its outcome."""

    question_id: str
    domain: str
    title: str
    text: str
    batch_date: date
    target_date: date
    lock_time: datetime
    status: Literal["open", "resolved", "void"]
    outcome: Literal[0, 1] | None = Field(
        None, description="First outcome: 1 = YES, 0 = NO; null if open or excluded from scoring"
    )
    revision_reason: Literal["source_revised"] | None = Field(
        None, description="Source revision warning; the first outcome remains valid for scoring"
    )
    skips: list[dict[str, str]] = Field(default_factory=list)
    forecasts: list[ForecastOut]
    url: str = Field(description="The question page, relative to the site root")


class QuestionsFile(BaseModel):
    """Every question, newest first."""

    api_version: str = API_VERSION
    generated_at: datetime
    questions: list[QuestionOut]


class LeaderboardRow(BaseModel):
    """One forecaster on the headline board."""

    forecaster_id: str
    n: int
    brier: float
    brier_low: float = Field(description="95% day-block bootstrap interval, lower end")
    brier_high: float
    log_score: float
    brier_minus_base_rate: float | None = Field(
        None, description="Paired difference to base_rate on the same questions (negative = better)"
    )


class CommonBoardOut(BaseModel):
    """The common-set board shown on the home page: only questions that every registered
    headline forecaster answered, so the comparison is fair. Empty `rows` means no question
    has complete coverage yet."""

    questions: int
    days: int
    label: str | None = Field(description='e.g. "too early to tell"')
    forecasters: list[str]
    missing_forecasters: list[str]
    rows: list[LeaderboardRow]


class LeaderboardFile(BaseModel):
    """The headline all-questions board (official record, or rehearsal before it starts)."""

    api_version: str = API_VERSION
    generated_at: datetime
    scope: Literal["official", "rehearsal"]
    label: str | None = Field(description='e.g. "too early to tell"')
    questions: int
    days: int
    participants: list[dict[str, Any]] = Field(default_factory=list)
    rows: list[LeaderboardRow]
    common: CommonBoardOut | None = Field(
        default=None,
        description="The common-set board (same as the home page). `rows` above is the "
        "all-questions board, where forecasters that started later (for example ml) are "
        "absent because they did not answer every base_rate question.",
    )


def _question(rec: Record, qid: str, url: str, rows: ByQuestion | None = None) -> QuestionOut:
    """One question of the API. Pass `rows` when asking for many."""
    rows = rows or ByQuestion.of(rec)
    q = rec.questions[qid]
    res, void = rec.resolutions.get(qid), rec.voids.get(qid)
    is_excluded = excluded(rec, qid)
    fs = sorted(rows.forecasts.get(qid, []), key=lambda f: f.forecaster_id)
    return QuestionOut(
        question_id=qid,
        domain=q.domain,
        title=plain_title(q),
        text=q.text,
        batch_date=q.batch_date,
        target_date=q.target_date,
        lock_time=q.lock_time,
        status="void" if is_excluded else "resolved" if res else "open",
        outcome=None if res is None or is_excluded else res.outcome,
        revision_reason="source_revised"
        if void is not None and void.reason_code == "source_revised"
        else None,
        skips=[
            {"forecaster_id": s.forecaster_id, "reason": s.reason_code}
            for s in rows.skips.get(qid, [])
        ],
        forecasts=[
            ForecastOut(
                forecaster_id=f.forecaster_id,
                forecaster_version=f.forecaster_version,
                probability=f.probability,
                created_at=f.created_at,
            )
            for f in fs
        ],
        url=url,
    )


def _board_rows(board: Board | None) -> list[LeaderboardRow]:
    """Rows of one board as API rows (empty for no board)."""
    if board is None:
        return []
    return [
        LeaderboardRow(
            forecaster_id=r.forecaster_id,
            n=r.n,
            brier=r.brier.estimate,
            brier_low=r.brier.low,
            brier_high=r.brier.high,
            log_score=r.log,
            brier_minus_base_rate=None if r.vs_reference is None else r.vs_reference.estimate,
        )
        for r in board.rows
    ]


def build_api(
    out_dir: Path,
    rec: Record,
    board: Board | None,
    scope: Literal["official", "rehearsal"],
    now: datetime,
    href: Any,
    common: Board | None = None,
) -> list[str]:
    """Write the three files and their schemas under `out_dir/api/v1`; returns their paths."""
    base = out_dir / "api" / API_VERSION
    (base / "schema").mkdir(parents=True, exist_ok=True)
    qs = sorted(rec.questions.values(), key=lambda q: (q.batch_date, q.question_id), reverse=True)
    grouped = ByQuestion.of(rec)
    items = [_question(rec, q.question_id, href(q.question_id), grouped) for q in qs]
    allq = QuestionsFile(generated_at=now, questions=items)
    latest_day = qs[0].batch_date if qs else None
    newest = [x for x in items if x.batch_date == latest_day]
    latest = QuestionsFile(generated_at=now, questions=newest)
    rows = _board_rows(board)
    lb = LeaderboardFile(
        generated_at=now,
        scope=scope,
        label=board.label if board else None,
        questions=board.questions if board else 0,
        days=board.days if board else 0,
        rows=rows,
        participants=participants(rec),
        common=None
        if common is None
        else CommonBoardOut(
            questions=common.questions,
            days=common.days,
            label=common.label,
            forecasters=list(common.forecasters),
            missing_forecasters=list(common.missing_forecasters),
            rows=_board_rows(common),
        ),
    )
    files = {"questions": allq, "latest": latest, "leaderboard": lb}
    out = []
    for name, model in files.items():
        (base / f"{name}.json").write_text(model.model_dump_json(indent=1) + "\n", encoding="utf-8")
        schema = type(model).model_json_schema()
        schema["$id"] = f"api/{API_VERSION}/schema/{name}.schema.json"
        (base / "schema" / f"{name}.schema.json").write_text(
            json.dumps(schema, indent=1, sort_keys=True) + "\n", encoding="utf-8"
        )
        out += [f"api/{API_VERSION}/{name}.json", f"api/{API_VERSION}/schema/{name}.schema.json"]
    return out


ENDPOINTS = (
    ("questions", "Every question, newest first, with every forecast and the outcome."),
    ("latest", "Only the most recent batch day (small; good for polling once a day)."),
    (
        "leaderboard",
        "The all-questions board and the common-set board (as on the home page), "
        "with 95% intervals and their scope.",
    ),
)
