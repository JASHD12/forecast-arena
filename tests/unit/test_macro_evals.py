"""T500: behaviour clusters of agent traces, from constructed units."""

import random
from datetime import UTC, datetime

import pytest

from arena.lab import macro_evals as me


def _units(n_a: int = 60, n_b: int = 60) -> list[me.Unit]:
    rng = random.Random(1)
    out: list[me.Unit] = []
    for i in range(n_a):  # tool users, calm, good
        p = rng.choice([0.4, 0.6])
        out.append(me.Unit(f"power-a{i}", "power", p, int(p > 0.5), 4, 0, 1, 3000, 0, 0.05))
    for i in range(n_b):  # no tools, very confident, often wrong
        p = rng.choice([0.05, 0.95])
        y = 1 - int(p > 0.5) if rng.random() < 0.5 else int(p > 0.5)
        out.append(me.Unit(f"weather-b{i}", "weather", p, y, 0, 0, 0, 900, 1, 0.4))
    return out


def test_two_behaviours_become_two_clusters_and_shares_add_up() -> None:
    units = _units()
    res = me.cluster(units)
    assert res is not None
    labels, sil, k = res
    assert k == 2 and sil > 0.5
    rows = me.describe(units, labels)
    assert abs(sum(r["loss_share"] for r in rows) - 1.0) < 1e-9
    assert abs(sum(r["share_of_units"] for r in rows) - 1.0) < 1e-9
    worst = max(rows, key=lambda r: r["brier"])
    assert worst["dominant_domain"] == "weather" and worst["loss_share"] > 0.6
    assert worst["mean_tool_calls"] == 0 and worst["name"]


def test_deterministic_and_outcome_is_not_a_feature() -> None:
    units = _units()
    assert me.cluster(units) == me.cluster(units)
    flipped = [
        me.Unit(
            u.question_id,
            u.domain,
            u.probability,
            1 - u.outcome,
            u.tool_calls,
            u.tool_errors,
            u.estimate_calls,
            u.tokens,
            u.repair,
            u.dist_from_base,
        )
        for u in units
    ]
    z1, _ = me.feature_matrix(units)
    z2, _ = me.feature_matrix(flipped)
    assert (z1 == z2).all()


def test_too_few_units_report_no_clusters() -> None:
    res = me.to_lab_result("agent", _units(10, 10), datetime(2026, 12, 5, tzinfo=UTC))
    assert list(res.metrics) == ["agent / all"] and "Too few" in res.notes[0]


def test_result_has_hypothesis_lines_and_valid_shares() -> None:
    res = me.to_lab_result("agent", _units(), datetime(2026, 12, 5, tzinfo=UTC), "prereg")
    rows = [m for k, m in res.metrics.items() if "cluster" in k]
    assert len(rows) == 2 and sum(float(m["loss_share_pct"]) for m in rows) == pytest.approx(
        100, abs=0.1
    )
    assert any(n.startswith("H-MA1") and "yes" in n for n in res.notes)
    assert res.prereg_sha256 and res.card == "docs/lab/macro-evals-r1.md"


def test_builds_units_from_the_e2e_style_record() -> None:
    from datetime import date
    from types import SimpleNamespace

    from arena.scoring.core import Scored

    rec = SimpleNamespace(
        forecasts=[SimpleNamespace(forecaster_id="base_rate", question_id="q1", probability=0.5)],
        scored=[
            Scored("q1", "agent", "v", "power", date(2026, 11, 1), 0.8, 1),
            Scored("q2", "agent", "v", "power", date(2026, 11, 1), 0.7, 0),
        ],
    )
    traces = {
        "q1": {
            "tool_calls": [
                {"tool": "estimate_probability", "ok": True},
                {"tool": "x", "ok": False},
            ],
            "spans": [{"input_tokens": 10, "output_tokens": 5, "repair": True}],
        }
    }
    us = me.build_units(rec, traces, "agent")
    assert (
        len(us) == 1
        and us[0].tool_calls == 2
        and us[0].tool_errors == 1
        and us[0].estimate_calls == 1
    )
    assert us[0].tokens == 15 and us[0].repair == 1 and us[0].dist_from_base == pytest.approx(0.3)
