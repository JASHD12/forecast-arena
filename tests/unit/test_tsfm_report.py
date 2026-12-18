"""The result builders of the transformer study and the capped search, on constructed inputs."""

from __future__ import annotations

from datetime import date

import numpy as np

from arena.lab import autoresearch as ar
from arena.lab.tsfm import report as rp
from arena.lab.tsfm import search as se


def _head(seed: int, ratio: float) -> dict:
    return {
        "seed": seed,
        "stages": [],
        "weights_sha256": "w" * 8,
        "params": 1000,
        "minutes": 1.5,
        "test_days": 10,
        "metrics": {
            "profile / tsfm_own": {"profile_pinball": 7.0 * ratio, "n": 10},
            "profile / lightgbm": {"profile_pinball": 7.0, "n": 10},
            "x / tsfm_own minus lightgbm": {"n": 10},
        },
    }


def test_study_result_has_size_row_notes_and_seed_rows() -> None:
    st = {"runs": [_head(0, 0.9), _head(1, 1.0)], "depth": 2}
    res = rp.to_lab_result(st, created_at="t", prereg_sha256="p", data_sha256="d", days_left_out=3)
    assert res.metrics["tsfm_own / size"]["params"] == 1000
    assert "seed 1 / profile" in res.metrics
    assert any("H-TS1" in n and "met." in n for n in res.notes)


def test_autoresearch_result_reports_kept_crashed_and_gain() -> None:
    cfg = dict(se.DEFAULT)

    def trial(i: int, status: str) -> ar.Trial:
        return ar.Trial(i, cfg, "h", 1.0, 10, 1.0, status, "d")

    trials = [trial(0, "keep"), trial(1, "crash"), trial(2, "discard")]
    final = {
        "days": 5,
        "val": {"default": 8.0, "best": 7.5},
        "test": {"default": 8.0, "best": 7.9, "lightgbm": 7.6},
        "gain_default_minus_best": (0.1, -0.2, 0.3),
    }
    res = rp.autoresearch_result(
        trials,
        trials[0],
        final,
        created_at="t",
        prereg_sha256="p",
        data_sha256="d",
        days_left_out=0,
        space_size=216,
    )
    assert "kept 1, crashed 1" in str(res.metrics["search / trials"]["trials"])
    assert any("not met" in n for n in res.notes)
    assert rp.ar_describe({"b": 1, "a": 2}) == "a=2, b=1"


def test_stages_follow_the_configuration_and_day_pinballs_are_per_day() -> None:
    stages = se.stages_for({**se.DEFAULT, "optimizer": "muon", "context": 14}, (10, 5, 5))
    assert [s.name for s in stages] == ["pretrain", "midtrain", "posttrain"]
    assert stages[1].optimizer == "muon"
    days = {date(2026, 1, 1): [1.0] * 24}
    q = np.tile(np.linspace(0.0, 2.0, 13), (24, 1))
    out = se.day_pinballs(days, {date(2026, 1, 1): q})
    assert set(out) == {date(2026, 1, 1)} and out[date(2026, 1, 1)] >= 0
