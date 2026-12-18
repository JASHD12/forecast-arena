"""T426-T427: the serving benchmark on fake clients over the real golden set."""

from __future__ import annotations

import json
from pathlib import Path

from arena.evals.golden import load
from arena.forecasters.llm import LLMContext
from arena.lab import vllm_bench as vb
from arena.llm.client import FakeLLM

ROOT = Path(__file__).parents[2]
GOLDEN = ROOT / "evals/golden/power-2026-10.jsonl"
GOOD = json.dumps({"probability": 0.7, "rationale": "r", "key_factors": []})


def test_measure_counts_requests_answers_and_tokens():
    items, _ = load(GOLDEN)
    items = items[:8]
    clock = iter(range(1000))
    m = vb.measure(
        FakeLLM(lambda *a: GOOD),
        items,
        1,
        make_forecaster=LLMContext,
        perf=lambda: next(clock) * 0.5,
    )
    assert m["n"] == 8 and m["answered"] == 8 and m["req_per_s"] > 0
    assert m["brier"] == round(sum((0.7 - i.outcome) ** 2 for i in items) / 8, 4)
    assert m["p95_s"] >= m["p50_s"] > 0


def test_concurrency_does_not_lose_or_duplicate_items():
    items, _ = load(GOLDEN)
    items = items[:12]
    seen = []

    def answer(system, turns, tools):
        seen.append(1)
        return GOOD

    m = vb.measure(FakeLLM(answer), items, 4, make_forecaster=LLMContext)
    assert m["n"] == 12 and m["answered"] == 12 and len(seen) == 12


def cell(req, answered=24, n=24, brier=0.25):
    return {
        "n": n,
        "answered": answered,
        "req_per_s": req,
        "brier": brier,
        "p50_s": 1.0,
        "p95_s": 2.0,
        "out_tokens_per_s": 10.0,
        "wall_s": 1.0,
    }


def build(vllm16, startup=60.0, llama=0.1, vllm_answered=24, vb_brier=0.25):
    cells = {
        "llama": {1: cell(llama)},
        "vllm": {
            1: cell(0.2, answered=vllm_answered, brier=vb_brier),
            4: cell(0.5),
            16: cell(vllm16),
        },
    }
    return vb.build(
        cells,
        startup_seconds=startup,
        golden="power-2026-10.jsonl",
        golden_sha256="a" * 64,
        versions={"vllm": "0.34.0", "llama": "0.3.36"},
        prereg_path=ROOT / vb.PREREG,
    )


def test_a_faster_server_that_starts_quickly_meets_the_rules():
    v = {x["rule"]: x for x in vb.verdicts(build(vllm16=0.5))}
    assert all(x["passed"] for x in v.values()), v


def test_a_small_speedup_a_slow_start_or_fewer_answers_fail_their_rules():
    assert not {x["rule"]: x for x in vb.verdicts(build(vllm16=0.15))}["H-S1"]["passed"]
    assert not {x["rule"]: x for x in vb.verdicts(build(vllm16=0.5, startup=300))}["H-S3"]["passed"]
    assert not {x["rule"]: x for x in vb.verdicts(build(vllm16=0.5, vllm_answered=20))}["H-S2"][
        "passed"
    ]
    assert not {x["rule"]: x for x in vb.verdicts(build(vllm16=0.5, vb_brier=0.30))}["H-S4"][
        "passed"
    ]


def test_the_result_records_cells_cold_start_and_no_cost():
    r = build(vllm16=0.5)
    assert {"llama / c1", "vllm / c1", "vllm / c4", "vllm / c16", "vllm / startup"} <= set(
        r.metrics
    )
    assert r.cost_usd == 0.0 and r.experiment == "vllm-serving-r1" and r.prereg_sha256
