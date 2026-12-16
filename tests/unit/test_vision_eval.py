"""T414: the vision-charts-r1 result builder on synthetic runs over the real frozen sets."""

from __future__ import annotations

import json
from pathlib import Path

from arena.evals.golden import load
from arena.lab import vision_eval as ve

ROOT = Path(__file__).parents[2]
ARMS = ve.ARMS


def synthetic_run(key: str, shift: dict[str, float], charts: bool = True) -> dict:
    """An eval run over every golden item: probabilities near the outcome by an arm shift."""
    golden, _ = ve.SETS[key]
    items, sha = load(ROOT / golden)
    rows = []
    for arm in ARMS:
        for i in items:
            p = min(0.95, max(0.05, 0.5 + (0.5 if i.outcome else -0.5) * shift[arm]))
            row = {
                "variant": arm,
                "question_id": i.question.question_id,
                "day": i.question.batch_date.isoformat(),
                "outcome": i.outcome,
                "probability": p,
                "skip": None,
                "detail": None,
            }
            if arm == "agent_vision":
                row["charts"] = 1 if charts else 0
            rows.append(row)
    metrics = {
        a: {
            "n": len(items),
            "answered": len(items),
            "cost_usd": 0.001 * len(items) * (1.3 if "vision" in a else 1.0),
            "input_tokens": 1000,
            "output_tokens": 100,
            "skips": {},
        }
        for a in ARMS
    }
    return {
        "run_id": f"eval-{key}",
        "created_at": "2026-11-29T10:00:00+00:00",
        "golden": golden.name,
        "golden_sha256": sha,
        "n_items": len(items),
        "caps": {"max_tokens": 1},
        "versions": {a: f"v-{a}" for a in ARMS},
        "metrics": metrics,
        "rows": rows,
    }


def build(shift: dict[str, float], charts: bool = True):
    runs = {k: synthetic_run(k, shift, charts) for k in ve.SETS}
    ml = {k: json.loads((ROOT / ve.SETS[k][1]).read_text()) for k in ve.SETS}
    sets = {k: (ROOT / g, ROOT / m) for k, (g, m) in ve.SETS.items()}
    # the replayed ml files carry the same golden sha as the run (checked inside build)
    return ve.build(runs, ml, prereg_path=ROOT / ve.PREREG, sets=sets)


SHIFT = {
    "llm_context": 0.2,
    "llm_vision": 0.3,
    "llm_vision_only": 0.25,
    "agent": 0.2,
    "agent_vision": 0.3,
}


def test_pooled_and_per_topic_rows_and_pairs_exist():
    r = build(SHIFT)
    for topic in ("all", "electricity", "weather", "attention", "crypto", "currencies"):
        assert (
            f"llm_vision / {topic}" in r.metrics and f"ml (replayed model) / {topic}" in r.metrics
        )
    pairs = {(p["a"], p["b"]) for p in r.paired}
    assert ("llm_vision (all)", "llm_context (all)") in pairs
    assert ("agent_vision (crypto)", "agent (crypto)") in pairs
    assert r.metrics["llm_vision / all"]["n"] > 100


def test_better_vision_arms_meet_the_rules_and_a_flat_chart_share_blocks_attribution():
    v = {x["rule"]: x for x in ve.verdicts(build(SHIFT))}
    assert v["H-V1"]["passed"] and v["H-V2"]["passed"] and v["H-V3"]["passed"]
    assert v["H-V4 (llm_vision)"]["passed"] and v["H-V4 (agent_vision)"]["passed"]
    assert v["Attribution (llm_vision)"]["passed"] and v["Attribution (agent_vision)"]["passed"]
    none_called = {x["rule"]: x for x in ve.verdicts(build(SHIFT, charts=False))}
    assert not none_called["Attribution (agent_vision)"]["passed"]


def test_equal_arms_do_not_meet_the_difference_rules():
    flat = dict.fromkeys(ARMS, 0.2)
    v = {x["rule"]: x for x in ve.verdicts(build(flat))}
    assert not v["H-V1"]["passed"] and not v["H-V2"]["passed"]
    assert not v["Attribution (llm_vision)"]["passed"]


def test_a_run_for_another_golden_file_is_refused():
    runs = {k: synthetic_run(k, SHIFT) for k in ve.SETS}
    runs["power"]["golden_sha256"] = "0" * 64
    ml = {k: json.loads((ROOT / ve.SETS[k][1]).read_text()) for k in ve.SETS}
    sets = {k: (ROOT / g, ROOT / m) for k, (g, m) in ve.SETS.items()}
    try:
        ve.build(runs, ml, prereg_path=ROOT / ve.PREREG, sets=sets)
    except ValueError as exc:
        assert "disagree" in str(exc)  # noqa: PT017
    else:  # pragma: no cover
        raise AssertionError("expected a refusal")
