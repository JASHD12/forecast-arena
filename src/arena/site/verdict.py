"""The published read-out as one sentence for a visitor (T644).

The verdict is copied from `docs/report/readout.json`, which `scripts/tech_report.py` writes
from the public ledger with the rules of `lab/prereg/live-readout-r1.md`. Nothing is computed
or judged again here (I5): label, counts, difference and interval are the published ones.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, TypedDict

from arena.naming import forecaster_name

READOUT = Path("docs") / "report" / "readout.json"
PAIR = ("agent", "ml")


class Verdict(TypedDict):
    """The newest complete read-out of the AI agent against the classical model."""

    window: str
    label: str
    sentence: str
    days: int
    questions: int
    first_day: str
    last_day: str
    diff: float
    low: float
    high: float
    ml_beats_base: bool
    next_days: int | None


def load_verdict(path: Path) -> Verdict | None:
    """The newest complete window, or `None` without the file (the Docker image has no `docs/`)."""
    try:
        windows = json.loads(path.read_text(encoding="utf-8"))["readout"]
    except (OSError, ValueError, KeyError):
        return None
    return verdict_of(windows)


def verdict_of(windows: dict[str, dict[str, Any]]) -> Verdict | None:
    """The verdict in the read-out windows, or `None` while none is complete."""
    complete = [w for w in windows.values() if w.get("status") == "complete"]
    if not complete:
        return None
    window = max(complete, key=lambda w: str(w["last_day"]))
    pairs = {(c["a"], c["b"]): c for c in window["overall"]}
    pair = pairs.get(PAIR)
    if pair is None:
        return None
    ml_base = pairs.get(("ml", "base_rate"))
    later = [w["needed"] for w in windows.values() if w.get("status") == "pending"]
    days, questions = int(window["official_days"]), int(window["common_questions"])
    return Verdict(
        window=window["window"],
        label=_chip(pair["label"]),
        sentence=_sentence(pair["label"], days, questions),
        days=days,
        questions=questions,
        first_day=window["first_day"],
        last_day=window["last_day"],
        diff=pair["diff"],
        low=pair["low"],
        high=pair["high"],
        ml_beats_base=ml_base is not None and ml_base["label"] == _supported("ml"),
        next_days=min(later) if later else None,
    )


def _supported(fid: str) -> str:
    return f"supported: {fid} is better"


def _chip(label: str) -> str:
    for fid in PAIR:
        if label == _supported(fid):
            return f"{forecaster_name(fid)} is better"
    return label[:1].upper() + label[1:]


def _sentence(label: str, days: int, questions: int) -> str:
    scope = f"{days} official days and {questions:,} shared questions"
    if label == _supported("agent"):
        return f"After {scope}, the AI agent scored better than the classical model."
    if label == _supported("ml"):
        return f"After {scope}, the classical model scored better than the AI agent."
    if label == "no difference shown":
        return f"After {scope}, neither the AI agent nor the classical model is shown to be better."
    return f"{scope[:1].upper()}{scope[1:]} are not enough to compare the two."
