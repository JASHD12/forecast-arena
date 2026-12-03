"""Claude-teacher rows for `llm_own` (T442), locked until the owner decides (HUMAN_TODO H62).

Anthropic's Usage Policy and Commercial Terms restrict using outputs to train other models without
prior authorization (quotes in docs/SOURCES.md). This module therefore refuses to return any row
unless the caller passes `allow_claude_teacher=True` together with the id of the owner decision;
the default and every test path is the locked one.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date

from arena.scoring.core import Record, excluded

TEACHER_MODEL_PREFIX = "claude-haiku-5-5"


class ClaudeTeacherLocked(RuntimeError):
    """Raised when Claude outputs are requested without an owner decision (H62)."""


@dataclass(frozen=True)
class TeacherRow:
    """One resolved question with the teacher's answer, model and prompt version kept."""

    question_id: str
    batch_date: date
    probability: float
    rationale: str
    version: str
    outcome: int


def extract_teacher_rows(
    rec: Record,
    *,
    cut: date,
    allow_claude_teacher: bool = False,
    decision_id: str | None = None,
    forecaster_id: str = "llm_context",
) -> list[TeacherRow]:
    """Resolved forecasts of the Claude forecaster before `cut` (only with the owner's decision)."""
    if not allow_claude_teacher or not decision_id:
        raise ClaudeTeacherLocked(
            "Claude outputs may not be used for training until the owner has decided H62 "
            "(pass allow_claude_teacher=True and the decision id)"
        )
    out: list[TeacherRow] = []
    for f in rec.forecasts:
        if f.forecaster_id != forecaster_id or not f.forecaster_version.startswith(
            TEACHER_MODEL_PREFIX
        ):
            continue
        q = rec.questions.get(f.question_id)
        r = rec.resolutions.get(f.question_id)
        if q is None or r is None or excluded(rec, f.question_id) or q.batch_date >= cut:
            continue
        out.append(
            TeacherRow(
                f.question_id,
                q.batch_date,
                f.probability,
                getattr(f, "rationale", "") or "",
                f.forecaster_version,
                int(r.outcome),
            )
        )
    return out


def code_rationale(facts: Iterable[tuple[str, str]]) -> str:
    """A rationale written by code from as-of facts only: `label: value` sentences, no outcome."""
    return " ".join(f"{label}: {value}." for label, value in facts)
