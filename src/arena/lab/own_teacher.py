"""Teachers for `llm_own`: the Claude teacher (T442, locked until H62) and the open-model teacher
(T450, Qwen3.5-9B under Apache-2.0).

Anthropic's Usage Policy and Commercial Terms restrict using outputs to train other models without
prior authorization (quotes in docs/SOURCES.md). This module therefore refuses to return any row
unless the caller passes `allow_claude_teacher=True` together with the id of the owner decision;
the default and every test path is the locked one.
"""

from __future__ import annotations

import hashlib
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from typing import Any

from arena.forecasters.own.own_artefact import ALLOWED_LICENCES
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


# ----- open-model teacher (T450) ------------------------------------------------------------


@dataclass(frozen=True)
class OpenTeacher:
    """An open-weight teacher: its pin, licence and the day after which its labels may be used.

    `cutoff` is the last day whose real outcomes the teacher's pre-training may contain; where the
    model card states none, the release day (conservative). Labels of rows on or before it are
    not used, so the student never learns a remembered outcome.
    """

    name: str
    repo: str
    revision: str
    licence: str
    cutoff: date


OPEN_TEACHERS: dict[str, OpenTeacher] = {
    "qwen3.5-9b": OpenTeacher(
        name="qwen3.5-9b",
        repo="Qwen/Qwen3.5-9B",
        revision="c202236235762e1c871ad0ccb60c8ee5ba337b9a",
        licence="Apache-2.0",
        cutoff=date(2026, 3, 2),
    )
}


def check_open_teacher(t: OpenTeacher) -> None:
    """Refuse a teacher whose licence is not on the allow-list (no output restriction)."""
    if t.licence not in ALLOWED_LICENCES:
        raise ValueError(f"teacher licence {t.licence!r} is not in {ALLOWED_LICENCES}")


def prompt_sha256(prompt: str) -> str:
    """Hash of the exact prompt the teacher scored (the join checks it)."""
    return hashlib.sha256(prompt.encode("utf-8")).hexdigest()


def rows_to_label(rows: Sequence[Mapping[str, Any]], t: OpenTeacher) -> list[Mapping[str, Any]]:
    """The rows worth a GPU forward pass: after the teacher's cutoff (test rows never come here)."""
    check_open_teacher(t)
    return [r for r in rows if date.fromisoformat(str(r["batch_date"])) > t.cutoff]


def teacher_probabilities(
    rows: Sequence[Mapping[str, Any]],
    labels: Iterable[Mapping[str, Any]],
    t: OpenTeacher,
) -> dict[str, float | None]:
    """`p_teacher` per row id, or None where it may not be used (on or before the cutoff, or no
    label). Raises if a label was made from another prompt or another revision."""
    check_open_teacher(t)
    by_id = {str(x["id"]): x for x in labels}
    out: dict[str, float | None] = {}
    for r in rows:
        rid = str(r["id"])
        lab = by_id.get(rid)
        if lab is None or date.fromisoformat(str(r["batch_date"])) <= t.cutoff:
            out[rid] = None
            continue
        if lab.get("revision") != t.revision:
            raise ValueError(f"{rid}: label from revision {lab.get('revision')!r}, not the pin")
        if lab.get("prompt_sha256") != prompt_sha256(str(r["prompt"])):
            raise ValueError(f"{rid}: the teacher scored a different prompt")
        p = float(lab["p_teacher"])
        if not 0.0 <= p <= 1.0:
            raise ValueError(f"{rid}: p_teacher {p} outside [0, 1]")
        out[rid] = p
    return out
