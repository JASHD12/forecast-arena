"""T422: the agent-memory-r1 result builder on synthetic runs over the real frozen sets."""

from __future__ import annotations

import json
from pathlib import Path

from arena.evals.golden import load
from arena.lab import memory_eval as me

ROOT = Path(__file__).parents[2]
ARMS = me.ARMS


def synthetic_run(key: str, shift: dict[str, float], recalls: int = 1) -> dict:
    golden, _ = me.SETS[key]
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
            if arm == "agent_memory":
                row["recalls"] = recalls
            rows.append(row)
    metrics = {
        a: {
            "n": len(items),
            "answered": len(items),
            "cost_usd": 0.001 * len(items) * (1.2 if a == "agent_memory" else 1.0),
            "input_tokens": 1000,
            "output_tokens": 100,
            "skips": {},
        }
        for a in ARMS
    }
    return {
        "run_id": f"eval-{key}",
        "created_at": "2026-12-01T10:00:00+00:00",
        "golden": golden.name,
        "golden_sha256": sha,
        "n_items": len(items),
        "caps": {"max_tokens": 1},
        "versions": {a: f"v-{a}" for a in ARMS},
        "metrics": metrics,
        "rows": rows,
    }


def build(shift: dict[str, float], recalls: int = 1):
    runs = {k: synthetic_run(k, shift, recalls) for k in me.SETS}
    ml = {k: json.loads((ROOT / me.SETS[k][1]).read_text()) for k in me.SETS}
    sets = {k: (ROOT / g, ROOT / m) for k, (g, m) in me.SETS.items()}
    return me.build(runs, ml, prereg_path=ROOT / me.PREREG, sets=sets)


SHIFT = {"agent": 0.2, "agent_skills": 0.25, "agent_memory": 0.35}


def test_pairs_and_per_topic_rows_exist():
    r = build(SHIFT)
    for topic in ("all", "electricity", "weather", "attention", "crypto", "currencies"):
        assert f"agent_memory / {topic}" in r.metrics
    pairs = {(p["a"], p["b"]) for p in r.paired}
    assert ("agent_memory (all)", "agent_skills (all)") in pairs
    assert ("agent_memory (crypto)", "agent (crypto)") in pairs


def test_a_better_memory_arm_that_recalls_meets_the_rules():
    v = {x["rule"]: x for x in me.verdicts(build(SHIFT))}
    assert v["H-M1"]["passed"] and v["H-M2"]["passed"] and v["H-M3"]["passed"]
    assert v["H-M4"]["passed"]


def test_no_recall_fails_the_attribution_rule_and_equal_arms_fail_the_difference_rules():
    v = {x["rule"]: x for x in me.verdicts(build(SHIFT, recalls=0))}
    assert not v["H-M3"]["passed"]
    flat = dict.fromkeys(ARMS, 0.2)
    w = {x["rule"]: x for x in me.verdicts(build(flat))}
    assert not w["H-M1"]["passed"] and not w["H-M2"]["passed"]


def test_a_run_for_another_golden_file_is_refused():
    runs = {k: synthetic_run(k, SHIFT) for k in me.SETS}
    runs["power"]["golden_sha256"] = "0" * 64
    ml = {k: json.loads((ROOT / me.SETS[k][1]).read_text()) for k in me.SETS}
    sets = {k: (ROOT / g, ROOT / m) for k, (g, m) in me.SETS.items()}
    try:
        me.build(runs, ml, prereg_path=ROOT / me.PREREG, sets=sets)
    except ValueError as exc:
        assert "disagree" in str(exc)  # noqa: PT017
    else:  # pragma: no cover
        raise AssertionError("expected a refusal")
