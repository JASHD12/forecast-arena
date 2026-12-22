"""The five experiments a 2-minute reader should see first (T521).

Each entry names an experiment and builds one line from numbers in its result file; nothing is
typed here (I5). An entry whose result file is missing is left out, so the list never shows a
number that does not exist.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from typing import Any

from arena.lab.results import LabResult

Line = Callable[[LabResult], str | None]


def _decision_value(r: LabResult) -> str | None:
    m = r.metrics.get("battery / model_risk")
    if not m:
        return None
    return (
        f"A home battery planned on our price forecast would have saved EUR "
        f"{m['saving_eur_year']:.0f} a year {m['saving_ci']}, {m['capture_pct']}% of perfect "
        "foresight (backtest, spot energy only)."
    )


def _tsfm(r: LabResult) -> str | None:
    a, b = r.metrics.get("profile / tsfm_own"), r.metrics.get("profile / lightgbm")
    if not a or not b:
        return None
    ratio = float(a["profile_pinball"]) / float(b["profile_pinball"])  # type: ignore[arg-type]  # LabResult also allows text and null
    return (
        f"Our own transformer, written and trained from scratch on a CPU, scores a pinball loss "
        f"of {a['profile_pinball']} against {b['profile_pinball']} for gradient boosting "
        f"(ratio {ratio:.2f}; lower is better)."
    )


def _sql(r: LabResult) -> str | None:
    m = r.metrics.get("api")
    if not m:
        return None
    return (
        f"A read-only SQL analyst over the public record answered {m['correct']} of {m['n']} "
        f"questions correctly ({m['accuracy_pct']}%), with {m['guard_rejected']} stopped by "
        "the safety guard."
    )


def _improve(r: LabResult) -> str | None:
    rows = [p for p in r.paired if "status" in p]
    if not rows:
        return None
    acc = sum(1 for p in rows if p.get("accepted"))
    return (
        f"A gated prompt-improvement loop for the agent ran {len(rows)} iterations and accepted "
        f"{acc}: a negative result, published as such."
    )


def _router(r: LabResult) -> str | None:
    a, b = r.metrics.get("rules"), r.metrics.get("rules+classifier")
    if not a or not b:
        return None
    return (
        f"A trained intent classifier lifted routing accuracy from {a['accuracy']} to "
        f"{b['accuracy']} but the pre-registered rule was not met, so the page keeps its rules."
    )


FEATURED: Sequence[tuple[str, str, Line]] = (
    ("decision-value-r1", "Value in euros", _decision_value),
    ("tsfm-own-r1", "Own model", _tsfm),
    ("sql-analyst-r1", "Evaluation engineering", _sql),
    ("agent-improve-r1", "Honest negative", _improve),
    ("router-r1", "Pre-registration at work", _router),
)


def featured_five(results: Sequence[LabResult]) -> list[dict[str, Any]]:
    """One row per featured experiment that has a result file."""
    by = {r.experiment: r for r in results}
    out: list[dict[str, Any]] = []
    for exp, tag, line in FEATURED:
        r = by.get(exp)
        text = line(r) if r else None
        if r and text:
            out.append({"experiment": exp, "tag": tag, "title": r.title, "line": text})
    return out


def as_mapping(rows: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Plain dicts for the template."""
    return [dict(r) for r in rows]
