# ruff: noqa: E501
"""Lab result of Tier C: the tool-using agents on weather and Wikipedia attention (T406).

Pre-registered in `lab/prereg/tier-c-weather-attention.md` before any call. One eval run on a replay of
live days (60 questions per topic, seeded, spread over batch days, only questions that have a live
`ml` forecast); the `ml` arm is that live forecast of each morning, read from the ledger. Paired
intervals are day-block 95% intervals computed here from the stored rows (negative: the first arm is
better). Every number comes from the stored files (I5). Tier C alone launches nothing.
"""

from __future__ import annotations

import hashlib
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from arena.lab.results import LabResult
from arena.scoring.core import brier, log_score
from arena.scoring.stats import expected_calibration_error, paired_brier_difference

PREREG = "lab/prereg/tier-c-weather-attention.md"
ARMS = ("agent", "agent_quant", "agent_skills", "agent_analyst")
TOPICS = ("weather", "attention")
COST_RATIO_MAX = 1.75


def _topic(qid: str) -> str:
    return qid.split("-")[0]


def _rows(res: Mapping[str, Any], arm: str, topic: str) -> dict[str, dict[str, Any]]:
    return {
        r["question_id"]: r
        for r in res["rows"]
        if r["variant"] == arm
        and r["probability"] is not None
        and _topic(r["question_id"]) == topic
    }


def _row(p: list[float], y: list[int]) -> dict[str, float | int | str | None]:
    return {
        "n": len(y),
        "brier": round(brier(p, y), 4),
        "log_score": round(log_score(p, y), 4),
        "ece": round(expected_calibration_error(p, y), 4),
    }


def _pair(
    probs: Mapping[str, Mapping[str, float]],
    ref: Mapping[str, Mapping[str, Any]],
    a: str,
    b: str,
    topic: str,
) -> dict[str, Any]:
    """Brier(a) - Brier(b) on the questions of `topic` that both arms cover (`ml` is an arm too)."""
    qids = sorted(set(probs[a]) & set(probs[b]) & set(ref))
    d = paired_brier_difference(
        [ref[q]["day"] for q in qids],
        [probs[a][q] for q in qids],
        [probs[b][q] for q in qids],
        [ref[q]["outcome"] for q in qids],
    )
    return {
        "a": f"{a} ({topic})",  # the card lists pairs without their split, so the topic is in the label
        "b": f"{b} ({topic})",
        "split": topic,
        "diff": round(d.estimate, 4),
        "lo": round(d.low, 4),
        "hi": round(d.high, 4),
        "n": d.n,
        "days": d.days,
    }


def build(
    res: Mapping[str, Any], ml_doc: Mapping[str, Any], *, prereg_path: Path = Path(PREREG)
) -> LabResult:
    """The `LabResult` of Tier C from the stored eval run and the live `ml` probabilities."""
    if ml_doc["golden_sha256"] != res["golden_sha256"]:
        raise ValueError("the live ml probabilities were built for another golden file")
    missing = [a for a in ARMS if a not in res["metrics"]]
    if missing:
        raise ValueError(f"the eval run has no arm {', '.join(missing)}")
    ml = {k: float(v) for k, v in ml_doc["probabilities"].items()}
    metrics: dict[str, dict[str, float | int | str | None]] = {}
    paired: list[dict[str, Any]] = []
    for topic in TOPICS:
        rows = {arm: _rows(res, arm, topic) for arm in ARMS}
        qids = sorted(set.intersection(*(set(r) for r in rows.values())))
        y = [rows["agent"][q]["outcome"] for q in qids]
        for arm in ARMS:
            metrics[f"{arm} / {topic}"] = _row([rows[arm][q]["probability"] for q in qids], y)
        metrics[f"ml (live forecast of the morning) / {topic}"] = _row([ml[q] for q in qids], y)
        bt = res["metrics"]["agent"]["by_topic"][topic]
        metrics[f"base_rate / {topic}"] = {
            "n": bt["answered"],
            "brier": round(bt["base_rate_brier_same_items"], 4),
        }
        probs = {arm: {q: r["probability"] for q, r in rows[arm].items()} for arm in ARMS}
        probs["ml"] = ml
        for arm in ARMS[1:]:
            paired.append(_pair(probs, rows["agent"], arm, "agent", topic))
        for arm in ARMS:
            paired.append(_pair(probs, rows["agent"], arm, "ml", topic))
    cost = 0.0
    for arm in ARMS:
        m = res["metrics"][arm]
        cost += m["cost_usd"]
        metrics[f"{arm} / all"] = {
            "n": m["answered"],
            "asked": m["n"],
            "brier": round(m["brier"], 4),
            "log_score": round(m["log_score"], 4),
            "ece": round(m["ece"], 4),
            "cost_usd_per_1k": round(1000 * m["cost_usd"] / m["n"], 4),
        }
    return LabResult(
        experiment="tier-c-weather-attention",
        title="The tool-using agents on weather and Wikipedia attention (replay of live days)",
        created_at=res["created_at"],
        why="Whether tools and a statistical reference help a language-model forecaster is "
        "topic-dependent: weather has a strong reference model, Wikipedia attention is "
        "news-driven. (anthropic-tool-use)",
        prereg_sha256=hashlib.sha256(prereg_path.read_bytes()).hexdigest(),
        dataset_sha256={
            "golden": res["golden_sha256"],
            "ml_probs": hashlib.sha256(
                Path("evals/golden/replay-weather-attention-2026-11-25.ml-probs.json").read_bytes()
            ).hexdigest(),
        },
        artefacts={
            "eval_run": res["run_id"],
            "subset": "60 per topic, seed 0, spread over batch days",
        },
        metrics=metrics,
        paired=paired,
        cost_usd=round(cost, 6),
        notes=[
            f"Run {res['run_id']} of llm-eval.yml on {res['golden']} ({res['n_items']} questions, "
            "60 weather and 60 attention, drawn from the questions that have a live `ml` forecast); "
            "a replay of live days, labelled evaluation, never the live record.",
            "`ml` is the live `ml` forecast of each question's morning, read from the ledger (not "
            "recomputed). The replay has no news backend and no retriever; the `ml` probabilities "
            "were passed to every arm.",
            "Versions: " + "; ".join(f"{a} `{res['versions'][a]}`" for a in ARMS) + ".",
            "Skips per arm: "
            + "; ".join(f"{a} {res['metrics'][a]['skips'] or 'none'}" for a in ARMS)
            + f". Tokens used {sum(res['metrics'][a]['input_tokens'] + res['metrics'][a]['output_tokens'] for a in ARMS):,} "
            f"of the cap of {res['caps']['max_tokens']:,}.",
            "Paired differences are Brier(first) minus Brier(second) with day-block 95% intervals "
            "on the questions both answered; negative means the first is better.",
        ],
        limits=[
            "60 questions per topic from 9 batch days; the questions of a day are correlated, so "
            "intervals resample whole days. One run, one sample of the models' answers.",
            "Replayed tools only (no news, no retriever); six confirmatory tests, no multiplicity "
            "correction. The questions were also seen by the live forecasters; no arm here was "
            "tuned on them.",
            "A replay result alone launches or switches off nothing; the live comparison decides.",
        ],
        card="docs/lab/tier-c-weather-attention.md",
    )


def verdicts(r: LabResult) -> list[dict[str, Any]]:
    """The pre-registered rules applied to the stored numbers: name, passed, sentence."""

    def pair(a: str, b: str, topic: str) -> dict[str, Any]:
        return next(p for p in r.paired if (p["a"], p["b"]) == (f"{a} ({topic})", f"{b} ({topic})"))

    def iv(p: Mapping[str, Any]) -> str:
        return f"{p['diff']:+.4f} (95% day-block interval {p['lo']:+.4f} to {p['hi']:+.4f})"

    out: list[dict[str, Any]] = []
    for topic in TOPICS:
        p = pair("agent_analyst", "ml", topic)
        out.append(
            {
                "rule": f"H-T1 ({topic})",
                "passed": not p["lo"] > 0,
                "text": f"agent_analyst minus ml on {topic} {iv(p)}; the rule needs the interval "
                "not entirely above zero.",
            }
        )
    for arm in ("agent_quant", "agent_skills", "agent_analyst"):
        p = pair(arm, "agent", "attention")
        out.append(
            {
                "rule": f"H-T2 ({arm})",
                "passed": bool(p["hi"] < 0),
                "text": f"{arm} minus agent on attention {iv(p)}; the rule needs the whole interval "
                "below zero.",
            }
        )
    p = pair("agent_quant", "ml", "weather")
    out.append(
        {
            "rule": "H-T3 (descriptive)",
            "passed": bool(p["lo"] <= 0 <= p["hi"]),
            "text": f"agent_quant minus ml on weather {iv(p)}; expected: no difference "
            "(its estimate is the ml weather rule).",
        }
    )
    agent = float(r.metrics["agent / all"]["cost_usd_per_1k"] or 0)
    for arm in ARMS[1:]:
        c = float(r.metrics[f"{arm} / all"]["cost_usd_per_1k"] or 0)
        out.append(
            {
                "rule": f"H-T4 ({arm})",
                "passed": c <= COST_RATIO_MAX * agent,
                "text": f"{arm} costs {c / agent:.2f} times agent per question asked; the limit is "
                f"{COST_RATIO_MAX:g}.",
            }
        )
    return out
