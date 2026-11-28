"""Tier D (T408): the frozen crypto and currency set, and the result builder before the run."""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

from arena.evals.golden import load
from arena.evals.run import topic_of
from arena.lab import tier_d_eval as td

ROOT = Path(__file__).parents[2]
GOLDEN = ROOT / "evals/golden/replay-crypto-markets-history.jsonl"
ML = json.loads((ROOT / "evals/golden/replay-crypto-markets-history.ml-probs.json").read_text())
META = json.loads((ROOT / "evals/golden/replay-crypto-markets-history.meta.json").read_text())
ITEMS, SHA = load(GOLDEN)


def test_the_frozen_set_is_sixty_questions_per_topic_over_sixty_days() -> None:
    assert (
        META["sha256"]
        == SHA
        == ML["golden_sha256"]
        == hashlib.sha256(GOLDEN.read_bytes()).hexdigest()
    )
    for topic in ("crypto", "markets"):
        sub = [i for i in ITEMS if topic_of(i.question.question_id) == topic]
        assert len(sub) == 60 and len({i.question.batch_date for i in sub}) == 60
    assert set(ML["probabilities"]) == {i.question.question_id for i in ITEMS}
    assert META["preregistration"] == "lab/prereg/tier-d-crypto-currencies.md"


def test_no_question_looks_past_its_forecast_time() -> None:
    """I3: the as-of context ends before the batch day's morning; the outcome is a later price."""
    for it in ITEMS:
        assert it.asof.date() == it.question.batch_date
        assert it.question.target_date > it.question.batch_date


def test_the_build_script_reproduces_the_committed_files() -> None:
    res = subprocess.run(
        [sys.executable, str(ROOT / "scripts/build_golden_history.py"), "--check"],
        capture_output=True,
        text=True,
    )
    assert res.returncode == 0, res.stdout + res.stderr


def _fake_run(p_agent: float = 0.5, p_skills: float = 0.5, p_analyst: float = 0.5) -> dict:
    probs = {"agent": p_agent, "agent_skills": p_skills, "agent_analyst": p_analyst}
    rows = []
    for arm, p in probs.items():
        for it in ITEMS:
            rows.append(
                {
                    "variant": arm,
                    "question_id": it.question.question_id,
                    "day": it.question.batch_date.isoformat(),
                    "outcome": it.outcome,
                    "probability": p,
                    "skip": None,
                }
            )
    n = len(ITEMS)
    metrics = {
        arm: {
            "n": n, "answered": n, "brier": 0.25, "log_score": 0.69, "ece": 0.0,
            "cost_usd": (0.1, 0.15, 0.3)[i], "input_tokens": 1000, "output_tokens": 100,
            "skips": {},
        }
        for i, arm in enumerate(probs)
    }  # fmt: skip
    return {
        "run_id": "eval-fake", "created_at": "2026-11-29T00:00:00+00:00",
        "golden": GOLDEN.name, "golden_sha256": SHA, "n_items": n,
        "caps": {"max_tokens": 3_500_000}, "metrics": metrics, "rows": rows,
        "versions": {a: f"v-{a}" for a in probs},
    }  # fmt: skip


def test_the_builder_and_the_registered_rules_work_on_a_synthetic_run() -> None:
    r = td.build(_fake_run(), ML, prereg_path=ROOT / td.PREREG)
    assert r.cost_usd == pytest.approx(0.55)
    for topic in ("crypto", "currencies"):
        assert r.metrics[f"agent / {topic}"]["n"] == 60
        assert r.metrics[f"base_rate / {topic}"]["n"] == 60
    v = {x["rule"]: x for x in td.verdicts(r)}
    assert set(v) >= {"H-D1 (crypto)", "H-D1 (currencies)", "H-D3 (crypto)", "H-D3 (currencies)"}
    assert not any(
        v[f"H-D2 ({a}, {t})"]["passed"]
        for a in ("agent_skills", "agent_analyst")
        for t in ("crypto", "currencies")
    )
    assert (
        v["H-D4 (agent_skills)"]["passed"] and not v["H-D4 (agent_analyst)"]["passed"]
    )  # 1.5x, 3x


def test_a_run_on_another_golden_file_is_refused() -> None:
    bad = _fake_run()
    bad["golden_sha256"] = "0" * 64
    with pytest.raises(ValueError, match="disagree"):
        td.build(bad, ML, prereg_path=ROOT / td.PREREG)
