# ruff: noqa: E501
"""Lab result of the agent with a track-record memory (T422), pre-registered in `lab/prereg/agent-memory-r1.md`.

Three walk-forward eval runs, one per frozen set (`power-2026-11a`, the weather and attention replay, the crypto and
currency replay), each with the arms `agent`, `agent_skills` and `agent_memory`; the `ml` arm is the replayed
probability of each set and the base rate is the golden file's. Pooled paired intervals resample whole batch days;
per-topic tables are descriptive. Every number comes from the stored files (I5). The result launches nothing.
"""

from __future__ import annotations

import hashlib
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from arena.evals.golden import load
from arena.lab.results import LabResult
from arena.lab.tier_c_eval import _pair, _row
from arena.lab.vision_eval import SETS, TOPIC_NAME

PREREG = "lab/prereg/agent-memory-r1.md"
ARMS = ("agent", "agent_skills", "agent_memory")
COST_RATIO_MAX = 1.4
PARSE_FAILURE_MAX = 0.02
RECALL_SHARE_MIN = 0.50
#: batch days of each set that do not count for the recall share (the memory is still being filled)
WARMUP_DAYS = 10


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
    recall_rows: list[dict[str, Any]] = []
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
        for it in items:
            qid = it.question.question_id
            topic_of[qid] = _topic(qid)
            ref[qid] = {"day": f"{key}:{it.question.batch_date.isoformat()}", "outcome": it.outcome}
        for arm in ARMS:
            for r in res["rows"]:
                if r["variant"] != arm:
                    continue
                rows_by_arm[arm].append(r)
                if r["probability"] is not None:
                    probs[arm][r["question_id"]] = r["probability"]
            m = res["metrics"][arm]
            cost[arm] += m["cost_usd"]
            asked[arm] += m["n"]
            tokens += m["input_tokens"] + m["output_tokens"]
        mem_rows = [
            r
            for r in res["rows"]
            if r["variant"] == "agent_memory" and r["probability"] is not None
        ]
        days = sorted({r["day"] for r in mem_rows})
        late = set(days[WARMUP_DAYS:])
        recall_rows += [r for r in mem_rows if r["day"] in late]
        for q, p in ml_doc["probabilities"].items():
            if q in topic_of:
                probs["ml"][q] = float(p)
        probs["base_rate"].update({q: p for q, p in base.items() if q in topic_of})
    metrics: dict[str, dict[str, float | int | str | None]] = {}
    paired: list[dict[str, Any]] = []
    scopes: dict[str, set[str] | None] = {"all": None}
    for topic in ("power", "weather", "attention", "crypto", "markets"):
        scopes[TOPIC_NAME[topic]] = {q for q, t in topic_of.items() if t == topic}
    for name, scope in scopes.items():
        qids = sorted(set.intersection(*(set(probs[a]) for a in (*ARMS, "ml", "base_rate"))))
        qids = [q for q in qids if scope is None or q in scope]
        if not qids:
            continue
        y = [ref[q]["outcome"] for q in qids]
        for arm in (*ARMS, "ml", "base_rate"):
            label = {"ml": "ml (replayed model)"}.get(arm, arm)
            metrics[f"{label} / {name}"] = _row([probs[arm][q] for q in qids], y)
        scoped = {
            a: {q: p for q, p in probs[a].items() if scope is None or q in scope} for a in probs
        }
        for a, b in (
            ("agent_memory", "agent_skills"),
            ("agent_memory", "agent"),
            ("agent_memory", "ml"),
            ("agent_memory", "base_rate"),
            ("agent_skills", "agent"),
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
    metrics["agent_memory / recall"] = {
        "n": len(recall_rows),
        "share_recalled": round(
            sum(1 for r in recall_rows if r.get("recalls", 0) > 0) / max(1, len(recall_rows)), 4
        ),
    }
    return LabResult(
        experiment="agent-memory-r1",
        title="Does an agent that remembers its own track record forecast better? (walk-forward replay)",
        created_at=max(r["created_at"] for r in runs.values()),
        why="An agent that can see how its earlier forecasts of this kind of question compared with "
        "how they resolved might correct its own habits; whether it does, and whether it uses the "
        "memory at all, is the test.",
        prereg_sha256=hashlib.sha256(prereg_path.read_bytes()).hexdigest(),
        dataset_sha256={f"golden:{k}": v for k, v in shas.items()},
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
            + "; walk-forward replays, labelled evaluation, never the live record.",
            "The memory starts with the outcomes of golden questions outside the sample and gains each scored item with the arm's own answer; a recall returns only cases whose answer arrived before the forecast time. The replay has no news backend and no retriever; the replayed `ml` is a reference, not an arm.",
            "Versions: "
            + "; ".join(f"{a} `{runs[next(iter(sets))]['versions'][a]}`" for a in ARMS)
            + ".",
            "Skips per arm (all runs): "
            + "; ".join(
                f"{a} {sum(1 for r in rows_by_arm[a] if r['probability'] is None)}" for a in ARMS
            )
            + f". Tokens used {tokens:,}.",
            "Paired differences are Brier(first) minus Brier(second) with day-block 95% intervals on the questions every arm answered; negative means the first is better. The pooled block is `all`.",
        ],
        limits=[
            "330 questions from three frozen sets over one model and one regime; two confirmatory tests without multiplicity correction; effects of about 0.005 Brier cannot be separated from zero.",
            "The first days of each set have little memory by design; the calibration card reads a pattern only from enough earlier forecasts of the same kind.",
            "A replay result alone launches or switches off nothing.",
        ],
        card="docs/lab/agent-memory-r1.md",
    )


def verdicts(r: LabResult) -> list[dict[str, Any]]:
    """The pre-registered rules applied to the stored numbers."""

    def pair(a: str, b: str) -> Mapping[str, Any]:
        return next(p for p in r.paired if (p["a"], p["b"]) == (f"{a} (all)", f"{b} (all)"))

    def iv(p: Mapping[str, Any]) -> str:
        return f"{p['diff']:+.4f} (95% day-block interval {p['lo']:+.4f} to {p['hi']:+.4f}, {p['n']} questions)"

    m1, m2 = pair("agent_memory", "agent_skills"), pair("agent_memory", "agent")
    share = float(r.metrics["agent_memory / recall"]["share_recalled"] or 0)
    c, t = r.metrics["agent_memory / cost"], r.metrics["agent_skills / cost"]
    ratio = float(c["cost_usd_per_1k"] or 0) / float(t["cost_usd_per_1k"] or 1)
    fail = float(c["parse_failure_rate"] or 0)
    return [
        {
            "rule": "H-M1",
            "passed": bool(m1["hi"] < 0),
            "text": f"agent_memory minus agent_skills {iv(m1)}; the rule needs the whole interval below zero.",
        },
        {
            "rule": "H-M2",
            "passed": bool(m2["hi"] < 0),
            "text": f"agent_memory minus agent {iv(m2)}; the rule needs the whole interval below zero.",
        },
        {
            "rule": "H-M3",
            "passed": share >= RECALL_SHARE_MIN,
            "text": f"agent_memory recalled its memory on {100 * share:.0f}% of its answered questions after the first {WARMUP_DAYS} batch days of each set; the rule needs at least {100 * RECALL_SHARE_MIN:.0f}%, and a gain (H-M1) is credited to the memory only if it holds.",
        },
        {
            "rule": "H-M4",
            "passed": ratio <= COST_RATIO_MAX and fail <= PARSE_FAILURE_MAX,
            "text": f"agent_memory costs {ratio:.2f} times agent_skills per question asked (limit {COST_RATIO_MAX:g}) with {100 * fail:.1f}% parse failures (limit {100 * PARSE_FAILURE_MAX:g}%).",
        },
    ]
