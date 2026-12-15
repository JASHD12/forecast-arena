"""The mid-training corpus of `llm_own` (T444): domain text from days before the training cut only.

Rendered as-of contexts and question texts of historical mornings, plus the project's methods
text. No outcome and no row on or after `cut` (I3): the builder refuses a late row.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from pathlib import Path

from arena.evals.golden import GoldenItem
from arena.forecasters.own import own_features as feat


def render_training_text(item: GoldenItem) -> str:
    """The question block and the stored data of one past morning (no numbers from the future)."""
    return (
        feat.question_block(item.question, item.asof)
        + "\n\n"
        + feat.build_prompt(
            item.question,
            item.context,
            item.asof,
            features=feat.Features(False, False, False, False),
        ).split("\n\n", 1)[1]
    )


def build_corpus(items: Sequence[GoldenItem], cut: date, docs: Sequence[Path] = ()) -> list[str]:
    """Texts for continued pre-training; raises if any item's batch day is on or after `cut`."""
    late = [i.question.question_id for i in items if i.question.batch_date >= cut]
    if late:
        raise ValueError(f"{len(late)} items on or after the cut {cut}: {late[:3]}")
    texts = [render_training_text(i) for i in items]
    for path in docs:
        if path.is_file():
            texts.append(path.read_text(encoding="utf-8"))
    return texts
