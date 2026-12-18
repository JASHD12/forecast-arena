"""`TrackRecordMemory` (T419): what an agent has learned from questions that already resolved.

A deterministic, append-only memory built by code from the ledger (or, in a replay, from the
items scored so far). Each case is one resolved question with the agent's own probability for
it, if it gave one. No language model writes the memory, so it cannot hold hindsight prose.

Leakage (I3): `recall` returns only cases that resolved strictly before the forecast time and
never the question being forecast. The summary is a pure function of the cases, so rebuilding
the memory from the same ledger gives the same fingerprint.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from arena.models import Question

#: Revision of the memory format and of the rules below; any change needs a new one (I8).
MEMORY_REVISION = "memory-r1"
#: Calibration is read only from at least this many earlier forecasts of the same kind.
MIN_CARD_N = 8
#: A gap between the mean forecast and the YES rate below this is "close".
BIAS_MARGIN = 0.05
#: Question texts are cut to this many characters in a recall.
TEXT_CHARS = 140


@dataclass(frozen=True)
class Case:
    """One resolved question and the agent's own probability for it (None if it gave none)."""

    question_id: str
    domain: str
    template: str
    text: str
    resolved_at: datetime
    outcome: int
    probability: float | None = None


def _brier(p: float, y: int) -> float:
    return (p - y) ** 2


class TrackRecordMemory:
    """The cases, in resolution order, and the recall of the ones that apply to a question."""

    def __init__(self, cases: Iterable[Case] = ()) -> None:
        self._cases: list[Case] = []
        for c in cases:
            self.add(c)

    def __len__(self) -> int:
        return len(self._cases)

    def add(self, case: Case) -> None:
        """Append a case (a replay adds each item once it is scored); order is by resolution."""
        if any(c.question_id == case.question_id for c in self._cases):
            return  # the first resolution counts, as in the ledger
        self._cases.append(case)
        self._cases.sort(key=lambda c: (c.resolved_at, c.question_id))

    def fingerprint(self) -> str:
        """Short hash of the cases, to show that a rebuild gives the same memory."""
        rows = [
            [c.question_id, c.resolved_at.isoformat(), c.outcome, c.probability]
            for c in self._cases
        ]
        return hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest()[:12]

    def _visible(self, q: Question, asof: datetime) -> list[Case]:
        return [c for c in self._cases if c.resolved_at < asof and c.question_id != q.question_id]

    def recall(
        self, q: Question, asof: datetime, *, k: int = 5, same_domain: bool = True
    ) -> dict[str, Any]:
        """The calibration card of this kind of question and the closest earlier cases."""
        seen = self._visible(q, asof)
        kind = [c for c in seen if c.domain == q.domain and c.template == q.template]
        pool = [c for c in seen if c.domain == q.domain] if same_domain else seen
        own = [c for c in kind if c.probability is not None]
        card: dict[str, Any] = {"n": len(own), "kind": f"{q.domain} / {q.template}"}
        if own:
            mean_p = sum(c.probability or 0.0 for c in own) / len(own)
            yes = sum(c.outcome for c in own) / len(own)
            card.update(
                mean_forecast=round(mean_p, 3),
                yes_rate=round(yes, 3),
                brier_own=round(
                    sum(_brier(c.probability or 0.0, c.outcome) for c in own) / len(own), 4
                ),
                brier_if_always_yes_rate=round(
                    sum(_brier(yes, c.outcome) for c in own) / len(own), 4
                ),
            )
            if len(own) < MIN_CARD_N:
                card["reading"] = "too few earlier forecasts of this kind to read a pattern"
            elif mean_p - yes > BIAS_MARGIN:
                card["reading"] = (
                    "your forecasts of this kind ran higher than how often it resolved YES"
                )
            elif yes - mean_p > BIAS_MARGIN:
                card["reading"] = (
                    "your forecasts of this kind ran lower than how often it resolved YES"
                )
            else:
                card["reading"] = (
                    "your forecasts of this kind were close to how often it resolved YES"
                )
        else:
            card["reading"] = "no earlier forecasts of this kind"
        # Closest first: same kind, then same domain, newest first inside each group.
        ranked = sorted(
            pool,
            key=lambda c: (
                0 if (c.domain, c.template) == (q.domain, q.template) else 1,
                -c.resolved_at.timestamp(),
                c.question_id,
            ),
        )[: max(1, k)]
        return {
            "calibration": card,
            "cases": [
                {
                    "question": c.text[:TEXT_CHARS],
                    "resolved": c.resolved_at.date().isoformat(),
                    "outcome": "YES" if c.outcome else "NO",
                    "your_probability": c.probability,
                }
                for c in ranked
            ],
            "memory": f"{MEMORY_REVISION}, {len(seen)} resolved questions before now",
        }


def build_from_record(rec: Any, forecaster_id: str) -> TrackRecordMemory:
    """The memory of `forecaster_id` from a ledger `Record` (questions, resolutions, forecasts).

    Every resolved, non-voided question is a case; it carries the forecaster's own probability
    when it gave one. A question voided for a reason that removes it from scoring is left out.
    """
    from arena.scoring.core import excluded

    own: dict[str, float] = {}
    for f in rec.forecasts:
        if f.forecaster_id == forecaster_id:
            own.setdefault(f.question_id, f.probability)
    cases = []
    for qid, r in rec.resolutions.items():
        q = rec.questions.get(qid)
        if q is None or excluded(rec, qid):
            continue
        cases.append(
            Case(qid, q.domain, q.template, q.text, r.resolved_at, int(r.outcome), own.get(qid))
        )
    return TrackRecordMemory(cases)
