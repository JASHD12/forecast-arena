# ruff: noqa: E501
"""Lab result of the chart-reading forecasters (T414), pre-registered in `lab/prereg/vision-charts-r1.md`.

Three eval runs, one per frozen set (`power-2026-11a`, the weather and attention replay, the crypto and
currency replay), each with the arms `llm_context`, `llm_vision`, `llm_vision_only`, `agent` and `agent_vision`;
the `ml` arm is the replayed (or live-replayed) probability of each set, the base rate is the golden file's.
Pooled paired intervals resample whole batch days (a day of one set is a block of its own); per-topic tables
are descriptive. Every number comes from the stored files (I5). The result launches nothing.
"""

from __future__ import annotations

import hashlib
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from arena.evals.golden import load
from arena.lab.results import LabResult
from arena.lab.tier_c_eval import _pair, _row

PREREG = "lab/prereg/vision-charts-r1.md"
ARMS = ("llm_context", "llm_vision", "llm_vision_only", "agent", "agent_vision")
TOPIC_NAME = {
    "power": "electricity",
    "weather": "weather",
    "attention": "attention",
    "crypto": "crypto",
    "markets": "currencies",
}
#: set key -> (golden file, ml probabilities file)
SETS = {
    "power": (
        Path("evals/golden/power-2026-11a.jsonl"),
        Path("evals/golden/ml-probs-power-11a.json"),
    ),
    "weather-attention": (
        Path("evals/golden/replay-weather-attention-2026-11-25.jsonl"),
        Path("evals/golden/replay-weather-attention-2026-11-25.ml-probs.json"),
    ),
    "crypto-markets": (
        Path("evals/golden/replay-crypto-markets-history.jsonl"),
        Path("evals/golden/replay-crypto-markets-history.ml-probs.json"),
    ),
}
COST_RATIO_MAX = 1.6
PARSE_FAILURE_MAX = 0.02
CHART_SHARE_MIN = 0.30
#: the text counterpart each arm's cost is compared with (H-V4)
COUNTERPART = {
    "llm_vision": "llm_context",
    "llm_vision_only": "llm_context",
    "agent_vision": "agent",
}


def _topic(qid: str) -> str:
    return qid.split("-")[0]


def build(  # noqa: C901
    runs: Mapping[str, Mapping[str, Any]],
    ml_docs: Mapping[str, Mapping[str, Any]],
    *,
    prereg_path: Path = Path(PREREG),
    sets: Mapping[str, tuple[Path, Path]] = SETS,
) -> LabResult:
    """The `LabResult` from the three stored eval runs (keys of `SETS`) and their `ml` files."""
    probs: dict[str, dict[str, float]] = {a: {} for a in (*ARMS, "ml", "base_rate")}
    ref: dict[str, dict[str, Any]] = {}
    topic_of: dict[str, str] = {}
    shas: dict[str, str] = {}
    rows_by_arm: dict[str, list[dict[str, Any]]] = {a: [] for a in ARMS}
    cost = dict.fromkeys(ARMS, 0.0)
    asked = dict.fromkeys(ARMS, 0)
    tokens = 0
    for key, (golden_path, _ml_path) in sets.items():
        res, ml_doc = runs[key], ml_docs[key]
        items, sha = load(golden_path)
        if not (ml_doc["golden_sha256"] == res["golden_sha256"] == sha):
            raise ValueError(f"{key}: the ml probabilities, the run and the golden file disagree")
        missing = [a for a in ARMS if a not in res["metrics"]]
        if missing:
            raise ValueError(f"{key}: the eval run has no arm {', '.join(missing)}")
        shas[key] = sha
        base = {
            i.question.question_id: float(i.base_rate) for i in items if i.base_rate is not None
        }
        ml = {k: float(v) for k, v in ml_doc["probabilities"].items()}
        for it in items:
            qid = it.question.question_id
            topic_of[qid] = _topic(qid)
        for arm in ARMS:
            for r in res["rows"]:
                if r["variant"] != arm:
                    continue
                rows_by_arm[arm].append(r)
                if r["probability"] is not None:
                    probs[arm][r["question_id"]] = r["probability"]
                    ref[r["question_id"]] = {"day": f"{key}:{r['day']}", "outcome": r["outcome"]}
            m = res["metrics"][arm]
            cost[arm] += m["cost_usd"]
            asked[arm] += m["n"]
            tokens += m["input_tokens"] + m["output_tokens"]
        for q, p in ml.items():
            if q in topic_of:
                probs["ml"][q] = p
        probs["base_rate"].update({q: p for q, p in base.items() if q in topic_of})
        for q in probs["base_rate"]:
            ref.setdefault(q, {"day": "", "outcome": 0})
    # base_rate and ml rows need a day and an outcome: take them from the golden items
    for key, (golden_path, _) in sets.items():
        for it in load(golden_path)[0]:
            qid = it.question.question_id
            ref[qid] = {"day": f"{key}:{it.question.batch_date.isoformat()}", "outcome": it.outcome}
    metrics: dict[str, dict[str, float | int | str | None]] = {}
    paired: list[dict[str, Any]] = []
    scopes: dict[str, set[str] | None] = {"all": None}
    for topic in ("power", "weather", "attention", "crypto", "markets"):
        scopes[TOPIC_NAME[topic]] = {q for q, t in topic_of.items() if t == topic}

    def in_scope(q: str, scope: set[str] | None) -> bool:
        return scope is None or q in scope

    for name, scope in scopes.items():
        qids = sorted(set.intersection(*(set(probs[a]) for a in (*ARMS, "ml", "base_rate"))))
        qids = [q for q in qids if in_scope(q, scope)]
        if not qids:
            continue
        y = [ref[q]["outcome"] for q in qids]
        for arm in (*ARMS, "ml", "base_rate"):
            label = {"ml": "ml (replayed model)"}.get(arm, arm)
            metrics[f"{label} / {name}"] = _row([probs[arm][q] for q in qids], y)
        scoped = {a: {q: p for q, p in probs[a].items() if in_scope(q, scope)} for a in probs}
        for a, b in (
            ("llm_vision", "llm_context"),
            ("agent_vision", "agent"),
            ("llm_vision_only", "base_rate"),
            ("llm_vision_only", "llm_context"),
            ("llm_vision", "ml"),
            ("agent_vision", "ml"),
            ("llm_vision", "base_rate"),
            ("agent_vision", "base_rate"),
        ):
            paired.append(_pair(scoped, ref, a, b, name))
    for arm in ARMS:
        n = sum(1 for r in rows_by_arm[arm] if r["probability"] is not None)
        failures = sum(1 for r in rows_by_arm[arm] if r.get("skip") == "parse_failure")
        metrics[f"{arm} / cost"] = {
            "n": n,
            "asked": asked[arm],
            "cost_usd_per_1k": round(1000 * cost[arm] / asked[arm], 4),
            "parse_failure_rate": round(failures / asked[arm], 4),
        }
    av = [r for r in rows_by_arm["agent_vision"] if r["probability"] is not None]
    metrics["agent_vision / charts"] = {
        "n": len(av),
        "share_called": round(sum(1 for r in av if r.get("charts", 0) > 0) / max(1, len(av)), 4),
    }
    return LabResult(
        experiment="vision-charts-r1",
        title="Do models forecast better when they can see a chart of the data? (replay)",
        created_at=max(r["created_at"] for r in runs.values()),
        why="Letting a model look at a chart of the same data it already reads as numbers is the "
        "simplest multimodal forecaster; whether it helps, and whether the model reads the picture "
        "at all, is the test. (anthropic-vision)",
        prereg_sha256=hashlib.sha256(prereg_path.read_bytes()).hexdigest(),
        dataset_sha256={**{f"golden:{k}": v for k, v in shas.items()}},
        artefacts={"eval_runs": ", ".join(str(runs[k]["run_id"]) for k in sets)},
        metrics=metrics,
        paired=paired,
        cost_usd=round(sum(cost.values()), 6),
        notes=[
            "Runs: "
            + "; ".join(
                f"{k} {runs[k]['run_id']} on {runs[k]['golden']} ({runs[k]['n_items']} questions)"
                for k in sets
            )
            + "; replays, labelled evaluation, never the live record.",
            "Charts are drawn from the stored as-of context (renderer `chart-r1`); `llm_vision_only` sees the chart, the question and the rule and no numbers. The replay has no news backend and no retriever; the replayed `ml` is a reference, not an arm.",
            "Versions: "
            + "; ".join(f"{a} `{runs[next(iter(sets))]['versions'][a]}`" for a in ARMS)
            + ".",
            "Skips per arm (all runs): "
            + "; ".join(
                f"{a} {sum(1 for r in rows_by_arm[a] if r['probability'] is None)}" for a in ARMS
            )
            + f". Tokens used {tokens:,}.",
            "Paired differences are Brier(first) minus Brier(second) with day-block 95% intervals on the questions every arm answered; negative means the first is better. The pooled block is `all`; a batch day of one set is a block of its own.",
        ],
        limits=[
            "330 questions from three frozen sets over one model, one chart style and one regime; four confirmatory tests without multiplicity correction; effects of about 0.005 Brier cannot be separated from zero.",
            "Replayed tools only; the questions were seen by the live forecasters but no arm or chart was tuned on them.",
            "A replay result alone launches or switches off nothing.",
        ],
        card="docs/lab/vision-charts-r1.md",
    )


def verdicts(r: LabResult) -> list[dict[str, Any]]:
    """The pre-registered rules applied to the stored numbers."""

    def pair(a: str, b: str) -> Mapping[str, Any]:
        return next(p for p in r.paired if (p["a"], p["b"]) == (f"{a} (all)", f"{b} (all)"))

    def iv(p: Mapping[str, Any]) -> str:
        return f"{p['diff']:+.4f} (95% day-block interval {p['lo']:+.4f} to {p['hi']:+.4f}, {p['n']} questions)"

    v1, v2, v3 = (
        pair("llm_vision", "llm_context"),
        pair("agent_vision", "agent"),
        pair("llm_vision_only", "base_rate"),
    )
    out: list[dict[str, Any]] = [
        {
            "rule": "H-V1",
            "passed": bool(v1["hi"] < 0),
            "text": f"llm_vision minus llm_context {iv(v1)}; the rule needs the whole interval below zero.",
        },
        {
            "rule": "H-V2",
            "passed": bool(v2["hi"] < 0),
            "text": f"agent_vision minus agent {iv(v2)}; the rule needs the whole interval below zero.",
        },
        {
            "rule": "H-V3",
            "passed": bool(v3["hi"] < 0),
            "text": f"llm_vision_only minus base_rate {iv(v3)}; the rule needs the whole interval below zero (the model reads the chart).",
        },
    ]
    ok = True
    for arm, text in COUNTERPART.items():
        c = r.metrics[f"{arm} / cost"]
        t = r.metrics[f"{text} / cost"]
        ratio = float(c["cost_usd_per_1k"] or 0) / float(t["cost_usd_per_1k"] or 1)
        fail = float(c["parse_failure_rate"] or 0)
        good = ratio <= COST_RATIO_MAX and fail <= PARSE_FAILURE_MAX
        ok = ok and good
        out.append(
            {
                "rule": f"H-V4 ({arm})",
                "passed": good,
                "text": f"{arm} costs {ratio:.2f} times {text} per question asked (limit {COST_RATIO_MAX:g}) with {100 * fail:.1f}% parse failures (limit {100 * PARSE_FAILURE_MAX:g}%).",
            }
        )
    share = float(r.metrics["agent_vision / charts"]["share_called"] or 0)
    out.append(
        {
            "rule": "Attribution (llm_vision)",
            "passed": bool(v1["hi"] < 0 and v3["hi"] < 0),
            "text": "a gain of llm_vision is credited to the picture only if H-V3 is also met: "
            + (
                "both met."
                if v1["hi"] < 0 and v3["hi"] < 0
                else "not both met, so no gain is credited to the picture."
            ),
        }
    )
    out.append(
        {
            "rule": "Attribution (agent_vision)",
            "passed": share >= CHART_SHARE_MIN,
            "text": f"agent_vision asked for a chart on {100 * share:.0f}% of its answered questions; credit needs at least {100 * CHART_SHARE_MIN:.0f}%.",
        }
    )
    return out
