"""T644: the home page repeats the published read-out and never judges for itself."""

import json
from pathlib import Path

import pytest

from arena.site.verdict import READOUT, load_verdict, verdict_of

ROOT = Path(__file__).resolve().parents[2]


def _window(label: str, name: str = "r1", last: str = "2026-12-23") -> dict:
    pair = {"a": "agent", "b": "ml", "diff": 0.006, "low": -0.008, "high": 0.021, "label": label}
    base = {**pair, "a": "ml", "b": "base_rate", "label": "supported: ml is better"}
    return {
        "window": name, "status": "complete", "official_days": 30, "common_questions": 1420,
        "first_day": "2026-11-23", "last_day": last, "overall": [pair, base],
    }  # fmt: skip


@pytest.mark.parametrize(
    ("label", "chip", "part"),
    [
        ("no difference shown", "No difference shown", "neither the AI agent nor"),
        ("too early to tell", "Too early to tell", "are not enough to compare"),
        ("supported: ml is better", "ML model is better", "classical model scored better"),
        ("supported: agent is better", "AI agent with tools is better", "AI agent scored better"),
    ],
)
def test_every_label_has_its_own_sentence(label: str, chip: str, part: str) -> None:
    v = verdict_of({"r1": _window(label)})
    assert v is not None and v["label"] == chip and part in v["sentence"]
    assert "30 official days and 1,420 shared questions" in v["sentence"]
    assert v["ml_beats_base"] and v["next_days"] is None


def test_the_newest_complete_window_counts_and_a_pending_one_names_the_next() -> None:
    pending = {"window": "r2", "status": "pending", "needed": 60, "official_days": 34}
    assert verdict_of({"r2": pending}) is None
    v = verdict_of({"r1": _window("no difference shown"), "r2": pending})
    assert v is not None and v["window"] == "r1" and v["next_days"] == 60
    later = _window("supported: ml is better", "r2", "2027-02-01")
    v = verdict_of({"r2": later, "r1": _window("no difference shown")})
    assert v is not None and v["window"] == "r2"


def test_a_missing_or_broken_file_is_no_verdict(tmp_path: Path) -> None:
    assert load_verdict(tmp_path / "no.json") is None
    (tmp_path / "x.json").write_text("{")
    assert load_verdict(tmp_path / "x.json") is None


def test_the_published_file_is_copied_unchanged() -> None:
    published = json.loads((ROOT / READOUT).read_text())["readout"]
    v = load_verdict(ROOT / READOUT)
    assert v is not None
    source = published[v["window"]]
    pair = next(c for c in source["overall"] if (c["a"], c["b"]) == ("agent", "ml"))
    assert (v["diff"], v["low"], v["high"]) == (pair["diff"], pair["low"], pair["high"])
    assert (v["questions"], v["days"]) == (source["common_questions"], source["official_days"])
