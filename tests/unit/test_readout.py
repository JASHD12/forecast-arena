"""T546: the pre-registered read-out of the live record."""

from __future__ import annotations

from datetime import date, timedelta

import numpy as np
import pytest

from arena.analytics.readout import common_set, holm, readout, window_days
from arena.scoring.core import Scored

START = date(2026, 11, 23)


def _record(days: int, per_day: int = 12, *, missing_agent_on: str | None = None) -> list[Scored]:
    """ml is sharp, agent and llm_context are noise, base_rate says 0.5."""
    rng = np.random.default_rng(7)
    out: list[Scored] = []
    for d in range(days):
        day = START + timedelta(days=d)
        for k in range(per_day):
            dom = ("power", "weather")[k % 2]
            q = f"{dom}-{day}-{k}"
            y = int(rng.random() < 0.5)
            probs = {
                "ml": float(rng.uniform(0.7, 0.95) if y else rng.uniform(0.05, 0.3)),
                "agent": float(rng.uniform(0.2, 0.8)),
                "llm_context": float(rng.uniform(0.2, 0.8)),
                "base_rate": 0.5,
            }
            for fid, p in probs.items():
                if fid == "agent" and q == missing_agent_on:
                    continue
                out.append(Scored(q, fid, "v1", dom, day, p, y))
    return out


def test_holm_matches_the_textbook_example() -> None:
    adj = holm([0.01, 0.04, 0.03, None, 0.005])
    assert adj[3] is None
    assert adj == pytest.approx([0.03, 0.06, 0.06, None, 0.02])


def test_before_the_window_is_complete_nothing_is_scored() -> None:
    rec = _record(29)
    out = readout(rec, START, "r1")
    assert out == {"window": "r1", "status": "pending", "official_days": 29, "needed": 30}
    assert window_days(rec, START, 30) is None


def test_the_window_is_fixed_and_later_days_do_not_change_it() -> None:
    a = readout(_record(30), START, "r1")
    b = readout(_record(40), START, "r1")
    assert a["status"] == "complete" and a["official_days"] == 30
    assert a["last_day"] == b["last_day"] == (START + timedelta(days=29)).isoformat()
    assert a["overall"] == b["overall"]


def test_common_set_drops_a_question_one_forecaster_skipped() -> None:
    rec = _record(30, missing_agent_on=f"power-{START}-0")
    days = set(window_days(rec, START, 30) or [])
    assert len(common_set(rec, days)) == 30 * 12 - 1


def test_labels_follow_interval_and_holm() -> None:
    out = readout(_record(30), START, "r1")
    overall = {(c["a"], c["b"]): c for c in out["overall"]}
    agent_ml = overall[("agent", "ml")]
    assert agent_ml["diff"] > 0 and agent_ml["label"] == "supported: ml is better"
    assert agent_ml["p_holm"] >= agent_ml["p_value"]
    assert overall[("ml", "base_rate")]["label"] == "supported: ml is better"
    topics = {c["slice"] for c in out["topics"]}
    assert topics == {"power", "weather"}
    small = readout(_record(30, per_day=2), START, "r1")
    assert all(c["label"] == "too early to tell" for c in small["overall"])  # 60 < 300
