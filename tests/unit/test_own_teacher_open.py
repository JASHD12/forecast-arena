"""T450: the open-model teacher is gated by licence and cutoff; labels are checked on join."""

from __future__ import annotations

from datetime import date

import pytest

from arena.forecasters.own.own_reward import soft_target
from arena.lab import own_teacher as tc

T = tc.OPEN_TEACHERS["qwen3.5-9b"]


def _row(rid: str, day: date, prompt: str = "p") -> dict:
    return {"id": rid, "batch_date": day.isoformat(), "prompt": prompt}


def _label(row: dict, p: float = 0.6, **kw) -> dict:
    out = {
        "id": row["id"],
        "p_teacher": p,
        "revision": T.revision,
        "prompt_sha256": tc.prompt_sha256(row["prompt"]),
    }
    out.update(kw)
    return out


def test_the_pin_is_apache_and_pinned() -> None:
    assert T.licence == "Apache-2.0" and len(T.revision) == 40 and T.cutoff == date(2026, 3, 2)
    tc.check_open_teacher(T)


def test_a_licence_off_the_allow_list_is_refused() -> None:
    bad = tc.OpenTeacher("x", "o/x", "a" * 40, "Llama-3", date(2026, 1, 1))
    with pytest.raises(ValueError):
        tc.check_open_teacher(bad)
    with pytest.raises(ValueError):
        tc.rows_to_label([_row("a", date(2026, 6, 1))], bad)


def test_rows_on_or_before_the_cutoff_are_not_labelled() -> None:
    rows = [
        _row("early", date(2026, 3, 1)),
        _row("edge", date(2026, 3, 2)),
        _row("late", date(2026, 3, 3)),
    ]
    assert [r["id"] for r in tc.rows_to_label(rows, T)] == ["late"]


def test_probabilities_are_none_before_the_cutoff_or_without_a_label() -> None:
    early, late, nolabel = (
        _row("e", date(2026, 2, 1)),
        _row("l", date(2026, 6, 1)),
        _row("n", date(2026, 6, 2)),
    )
    out = tc.teacher_probabilities([early, late, nolabel], [_label(early), _label(late, 0.7)], T)
    assert out == {"e": None, "l": 0.7, "n": None}  # a label before the cutoff is ignored


def test_a_label_from_another_revision_prompt_or_range_is_refused() -> None:
    r = _row("a", date(2026, 6, 1), "the prompt")
    with pytest.raises(ValueError, match="revision"):
        tc.teacher_probabilities([r], [_label(r, revision="b" * 40)], T)
    with pytest.raises(ValueError, match="different prompt"):
        tc.teacher_probabilities([r], [_label(r, prompt_sha256="0" * 64)], T)
    with pytest.raises(ValueError, match="outside"):
        tc.teacher_probabilities([r], [_label(r, 1.2)], T)


def test_soft_target_with_a_teacher_is_the_weighted_mix() -> None:
    assert soft_target(1, 0.4, 0.8, w_out=0.5, w_teacher=0.2) == pytest.approx(
        0.5 + 0.3 * 0.4 + 0.2 * 0.8
    )
    assert soft_target(1, 0.4, None, w_out=0.5, w_teacher=0.2) == pytest.approx(0.5 + 0.5 * 0.4)


def test_the_claude_teacher_stays_locked() -> None:
    with pytest.raises(tc.ClaudeTeacherLocked):
        tc.extract_teacher_rows(None, cut=date(2026, 7, 1))  # type: ignore[arg-type]
