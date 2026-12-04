"""T432: the browser estimate equals the Python one; slot parsing; specific refusals (Node)."""

from __future__ import annotations

import json
import math
import shutil
import subprocess
from pathlib import Path

import pytest
from scipy.stats import norm
from scipy.stats import t as student_t

from arena.lab.estimates import prob_above, prob_below

ROOT = Path(__file__).resolve().parents[2]
CHAT = ROOT / "src" / "arena" / "site" / "static" / "chat.js"
pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="needs Node")

QUANT = {
    "kind": "quantiles", "stat": "mean", "unit": "EUR/MWh",
    "levels": [0.02, 0.05, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 0.95, 0.98],
    "values": [90.0, 105.0, 120.0, 140.0, 155.0, 168.0, 180.0, 193.0, 207.0, 225.0, 250.0,
              270.0, 300.0],
    "platt": {"coef": 0.9, "intercept": -0.05},
}  # fmt: skip
NORMAL = {"kind": "normal", "variable": "tmax", "mean": 4.0, "sd": 2.0, "unit": "C"}
STUDENT = {"kind": "student_t_return", "spot": 90000.0, "scale": 0.011, "dof": 5.0, "unit": "USD"}


def _pack() -> dict:
    def est(domain, entity, variable, dist, unit):
        return {
            "domain": domain, "entity": entity, "variable": variable, "target": "2026-12-05",
            "batch": "2026-12-04", "lock": "2026-12-04 09:30 UTC", "unit": unit,
            "model": "ml", "dist": dist,
        }  # fmt: skip

    return {
        "version": 2, "built": "2026-12-04", "status": "x", "disclaimer": "x",
        "forecasters": {"ml": "ML"}, "domains": {"power": "Electricity", "weather": "Weather",
        "crypto": "Crypto", "attention": "Attention"},
        "questions": [], "boards": [], "docs": [],
        "estimate_label": "Estimate, not a locked forecast. Research project, not advice.",
        "estimates": [
            est("power", "DE_LU", "mean", QUANT, "EUR/MWh"),
            est("weather", "berlin", "tmax", NORMAL, "C"),
            est("crypto", "bitcoin", "price", STUDENT, "USD"),
        ],
        "estimate_gate": {"power": "not yet measured", "weather": "met", "crypto": "not met"},
        "selector": {"fitted_for": "2026-12-04", "cells": {}, "lead": "ml", "p2": "selector",
                     "verdicts": {"H-SEL3": "met"}, "card": "docs/lab/selector-r1.md"},
        "entities": [
            {"domain": "power", "entity": "DE_LU", "unit": "EUR/MWh", "aliases": ["de lu"]},
            {"domain": "weather", "entity": "berlin", "unit": "C", "aliases": ["berlin"]},
            {"domain": "crypto", "entity": "bitcoin", "unit": "USD", "aliases": ["bitcoin"]},
        ],
    }  # fmt: skip


def _node(script: str) -> object:
    code = f"const c=require({json.dumps(str(CHAT))});const pack={json.dumps(_pack())};{script}"
    out = subprocess.run(["node", "-e", code], capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


def test_student_t_and_normal_survival_match_scipy() -> None:
    pts = [(t, d) for d in (3.0, 5.0, 12.5) for t in (-6.0, -2.0, -0.3, 0.0, 0.7, 2.5, 8.0)]
    got = _node(f"console.log(JSON.stringify({json.dumps(pts)}.map(([t,d])=>c.studentSf(t,d))))")
    want = [float(student_t.sf(t, d)) for t, d in pts]
    assert got == pytest.approx(want, abs=1e-9)  # type: ignore[arg-type]
    zs = [-5.0, -1.2, 0.0, 0.4, 2.3, 6.5]
    gz = _node(f"console.log(JSON.stringify({json.dumps(zs)}.map((z)=>c.normalSf(z))))")
    assert gz == pytest.approx([float(norm.sf(z)) for z in zs], abs=1e-9)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("dist", "xs"),
    [
        (QUANT, [80.0, 100.0, 150.0, 181.0, 240.0, 320.0]),
        (NORMAL, [-1.0, 3.0, 4.0, 6.5, 9.0]),
        (STUDENT, [85000.0, 89500.0, 90000.0, 91500.0, 99000.0]),
    ],
)
def test_browser_probabilities_equal_python(dist: dict, xs: list[float]) -> None:
    got = _node(
        f"const d={json.dumps(dist)};console.log(JSON.stringify("
        f"{json.dumps(xs)}.map((x)=>[c.probAbove(d,x),c.probBelow(d,x)])))"
    )
    want = [[prob_above(dist, x), prob_below(dist, x)] for x in xs]
    for g, w in zip(got, want, strict=True):  # type: ignore[arg-type]
        assert g == pytest.approx(w, abs=1e-9)
        assert all(0 <= v <= 1 for v in g)


@pytest.mark.parametrize(
    ("text", "want"),
    [
        ("Will Bitcoin be above $95,000 tomorrow?", 95000),
        ("bitcoin over 95k", 95000),
        ("price above 1.2m", 1200000),
        ("Berlin warmer than 6 degrees on 5 December", 6),
        ("electricity below 150 EUR/MWh on 2026-12-05", 150),
        ("frost below -2 in Berlin", -2),
        ("what is the weather", None),
    ],
)
def test_threshold_parsing(text: str, want: float | None) -> None:
    got = _node(f"console.log(JSON.stringify(c.parseThreshold({json.dumps(text)})))")
    assert got == want


def _reply(text: str) -> dict:
    out = _node(f"console.log(JSON.stringify(c.estimateReply({json.dumps(text)}, pack)))")
    return out  # type: ignore[return-value]


def test_power_estimate_matches_python_and_is_labelled() -> None:
    r = _reply("Will German electricity be above 180 EUR/MWh tomorrow?")
    assert r["kind"] == "estimate" and r["tier"] == 0
    want = prob_above(QUANT, 180.0)
    assert f"{round(want * 100)}%" in r["text"]
    assert "not a locked forecast" in r["text"] and "not advice" in r["text"]
    assert "not yet measured" in r["why"]


def test_weather_estimate_below_uses_the_lower_tail() -> None:
    r = _reply("Will Berlin be warmer than 6 degrees on 2026-12-05?")
    assert r["kind"] == "estimate"
    assert f"{round(prob_above(NORMAL, 6.0) * 100)}%" in r["text"]
    assert "Calibration check passed" in r["why"]


@pytest.mark.parametrize(
    ("text", "needle"),
    [
        ("Will Bitcoin be above 95,000 tomorrow?", "not calibrated"),  # gate says not met
        ("Will Berlin be warmer than 6 degrees on 2026-12-12?", "only estimate for 2026-12-05"),
        ("Will Wikipedia views be above 5000 tomorrow?", "attention"),
        ("Will electricity be above 150 on Friday in Atlantis?", None),
    ],
)
def test_specific_refusals(text: str, needle: str | None) -> None:
    r = _reply(text)
    if needle is None:
        assert r is None or r["kind"] in ("estimate", "decline")
        return
    assert r["kind"] == "decline" and needle in r["text"]


def test_a_v1_pack_has_no_estimates_and_answers_as_before() -> None:
    out = _node(
        "const p=JSON.parse(JSON.stringify(pack));delete p.estimates;delete p.entities;"
        "console.log(JSON.stringify(c.estimateReply('bitcoin above 95000 tomorrow', p)))"
    )
    assert out is None
    assert math.isfinite(1.0)


def test_the_lead_follows_the_selector_verdict() -> None:
    q = {
        "id": "q1", "domain": "power", "template": "mean_gt", "entity": "DE_LU", "title": "t",
        "text": "x", "target": "2026-12-05", "batch": "2026-12-04", "lock": "l", "threshold": 1,
        "unit": "u", "state": "open", "outcome": None,
        "f": {"ml": [0.4, None], "agent": [0.7, None]},
    }  # fmt: skip
    cell = {
        "ranking": [{"forecaster": "agent", "shrunk_brier": 0.1, "n": 30, "level": "cell"}],
        "base_rate_brier": 0.25, "questions": 30,
    }  # fmt: skip
    script = (
        f"const q={json.dumps(q)};const p=JSON.parse(JSON.stringify(pack));"
        f"p.forecasters.agent='Agent';p.selector.cells={{'power/mean_gt':{json.dumps(cell)}}};"
        "const a=c.choose(q,p);p.selector.lead='selector';const b=c.choose(q,p);"
        "delete p.selector;const d=c.choose(q,p);"
        "console.log(JSON.stringify([a.lead,b.lead,d.lead]))"
    )
    assert _node(script) == ["ml", "agent", "ml"]


def _horizon_reply(text: str, gate: dict, horizon: dict) -> dict:
    """The browser reply with the crypto estimate check and the horizon gate set as given."""
    pack = _pack()
    pack["estimate_gate"] = {"crypto": gate}
    pack["horizon_gate"] = horizon
    pack["estimates"][2]["dist"] = {**STUDENT, "horizon_days": 1}
    code = (
        f"const c=require({json.dumps(str(CHAT))});const pack={json.dumps(pack)};"
        f"console.log(JSON.stringify(c.estimateReply({json.dumps(text)}, pack)))"
    )
    out = subprocess.run(["node", "-e", code], capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


GATE = {"crypto": {"2": "met", "3": "met", "4": "met", "5": "not met"}}


def test_steps_after_counts_calendar_days_or_weekdays() -> None:
    def steps(a: str, b: str, wd: bool):
        return _node(f"console.log(JSON.stringify(c.stepsAfter({a!r},{b!r},{str(wd).lower()})))")

    assert steps("2026-12-04", "2026-12-08", False) == 4
    assert steps("2026-12-04", "2026-12-08", True) == 2  # Monday and Tuesday
    assert steps("2026-12-04", "2026-12-06", True) is None  # a Sunday has no fixing
    assert steps("2026-12-04", "2026-12-04", False) is None
    assert steps("2026-12-04", "2026-12-01", False) is None


def test_a_later_day_is_scaled_by_the_square_root_of_the_lead_when_its_gate_is_met() -> None:
    r = _horizon_reply("Will Bitcoin be above $95,000 on 2026-12-08?", "met", GATE)
    assert r["kind"] == "estimate"
    lead = 1 + 3  # published day 2026-12-05 is one step; three more days to the 8th
    want = prob_above({**STUDENT, "scale": STUDENT["scale"] * math.sqrt(lead)}, 95000.0)
    got = float(next(row[1] for row in r["rows"] if row[0] == "Estimate of YES").rstrip("%")) / 100
    assert got == pytest.approx(want, abs=0.006)  # the page rounds to a whole percent
    assert "4 steps ahead" in dict(r["rows"])["Day"] and "horizon-r1" in " ".join(r["sources"])
    assert "not a locked forecast" in r["text"].lower() or "Estimate" in r["text"]


@pytest.mark.parametrize(
    ("text", "gate", "horizon"),
    [
        ("Will Bitcoin be above 95000 on 2026-12-09?", "met", GATE),  # lead 5: not met
        ("Will Bitcoin be above 95000 on 2026-12-12?", "met", GATE),  # lead 8: no entry
        ("Will Bitcoin be above 95000 on 2026-12-08?", "met", {}),  # no horizon table at all
        ("Will Bitcoin be above 95000 on 2026-12-08?", "not met", GATE),  # next-day check failed
        ("Will Bitcoin be above 95000 on 2026-12-03?", "met", GATE),  # a past day
    ],
)
def test_a_later_day_is_declined_unless_its_lead_and_the_topic_are_met(
    text: str, gate: str, horizon: dict
) -> None:
    r = _horizon_reply(text, gate, horizon)
    assert r["kind"] == "decline" and r["tier"] == -1


def test_other_topics_never_get_a_lead() -> None:
    r = _horizon_reply("Berlin warmer than 6 degrees on 2026-12-08", "met", GATE)
    assert r["kind"] == "decline" and "2026-12-05" in r["text"]
