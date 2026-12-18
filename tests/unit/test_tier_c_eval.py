"""The Tier C result (T406): built from the stored eval run, rules applied as registered."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from arena.lab import tier_c_eval as tc
from arena.lab.results import LabResult, card_markdown

ROOT = Path(__file__).parents[2]
RUN = json.loads((ROOT / "evals/results/eval-20261128T182621.json").read_text("utf-8"))
ML = json.loads(
    (ROOT / "evals/golden/replay-weather-attention-2026-11-25.ml-probs.json").read_text("utf-8")
)


def _build() -> LabResult:
    return tc.build(RUN, ML, prereg_path=ROOT / tc.PREREG)


def test_the_stored_result_and_card_are_what_the_builder_makes_from_the_run() -> None:
    stored = LabResult.model_validate(
        json.loads((ROOT / "evals/results/lab-tier-c-weather-attention.json").read_text("utf-8"))
    )
    assert _build().model_dump() == stored.model_dump()
    card = (ROOT / "docs/lab/tier-c-weather-attention.md").read_text("utf-8")
    assert card == card_markdown(stored)


def test_the_run_has_sixty_questions_per_topic_and_every_arm_answered_all() -> None:
    assert RUN["n_items"] == 120 and RUN["caps"]["max_tokens"] == 4_500_000
    r = _build()
    for arm in tc.ARMS:
        for topic in tc.TOPICS:
            assert r.metrics[f"{arm} / {topic}"]["n"] == 60
    used = sum(m["input_tokens"] + m["output_tokens"] for m in RUN["metrics"].values())
    assert used < RUN["caps"]["max_tokens"]  # the cap did not skew an arm (it did in T405)
    assert all(not m["skips"] for m in RUN["metrics"].values())


def test_cost_is_the_sum_of_the_four_arms() -> None:
    assert _build().cost_usd == pytest.approx(sum(m["cost_usd"] for m in RUN["metrics"].values()))


def test_the_registered_rules_are_applied_to_the_stored_numbers() -> None:
    v = {x["rule"]: x for x in tc.verdicts(_build())}
    assert v["H-T1 (weather)"]["passed"] and v["H-T1 (attention)"]["passed"]
    assert not any(
        v[f"H-T2 ({a})"]["passed"] for a in ("agent_quant", "agent_skills", "agent_analyst")
    )
    assert v["H-T3 (descriptive)"]["passed"]
    assert all(v[f"H-T4 ({a})"]["passed"] for a in ("agent_quant", "agent_skills", "agent_analyst"))


def test_live_ml_probabilities_for_another_golden_file_are_refused() -> None:
    bad = {**ML, "golden_sha256": "0" * 64}
    with pytest.raises(ValueError, match="another golden file"):
        tc.build(RUN, bad, prereg_path=ROOT / tc.PREREG)
