"""Lab result `model-tier-r1`: does a model that costs more forecast better? (T664, T665).

Pre-registered in `lab/prereg/model-tier-r1.md` before any call. Each eval run holds one model
answering the frozen questions of the first read-out as `llm_context`; the only difference
between the arms is the model. The `ml` arm is the live forecast of each morning, read from the
ledger. A second run of the same model is a repeat: it measures how much a score moves between
identical runs, and what averaging them is worth. Every number comes from the stored files (I5).
"""

from __future__ import annotations

import hashlib
import math
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from arena.analytics.readout import ALPHA, holm
from arena.evals.golden import load
from arena.lab.results import LabResult
from arena.scoring.core import brier, log_score
from arena.scoring.stats import (
    brier_terms,
    diebold_mariano,
    expected_calibration_error,
    paired_brier_difference,
)

PREREG = "lab/prereg/model-tier-r1.md"
GOLDEN = Path("evals/golden/replay-r1.jsonl")
ML_PROBS = Path("evals/golden/replay-r1.ml-probs.json")
OUT = Path("evals/results/lab-model-tier-r1.json")
VARIANT = "llm_context"
#: arm name -> model id, cheapest first (the order of the runs)
ARMS = {
    "haiku-5.5": "claude-haiku-5-5",
    "sonnet-5.6": "claude-sonnet-5-6",
    "opus-5.6": "claude-opus-5-6",
    "fable-5.2": "claude-fable-5-2",
}
BASELINE = "haiku-5.5"
#: An arm that answered less than this share of the questions is reported, but not compared.
MIN_ANSWERED = 0.95
Probs = dict[str, float]


def _arm(run: Mapping[str, Any]) -> str:
    """The arm of an eval run, from the model that answered."""
    model = str(run["metrics"][VARIANT]["model"])
    for name, prefix in ARMS.items():
        if model.startswith(prefix):
            return name
    raise ValueError(f"{run['run_id']}: {model} is not an arm of {PREREG}")


def _per_1k(metrics: Sequence[Mapping[str, Any]]) -> float:
    """US$ per 1,000 questions asked, over all runs of an arm."""
    asked = sum(m["n"] for m in metrics)
    return float(round(1000 * sum(m["cost_usd"] for m in metrics) / asked, 4))


def _probs(run: Mapping[str, Any]) -> Probs:
    return {
        r["question_id"]: float(r["probability"])
        for r in run["rows"]
        if r["variant"] == VARIANT and r["probability"] is not None
    }


def average(runs: Sequence[Probs]) -> Probs:
    """Mean in log-odds over identical runs, on the questions all of them answered."""

    def odds(p: float) -> float:
        p = min(0.99, max(0.01, p))
        return math.log(p / (1 - p))

    both = set.intersection(*(set(r) for r in runs))
    return {q: 1 / (1 + math.exp(-sum(odds(r[q]) for r in runs) / len(runs))) for q in both}


class _Pairs:
    """Paired Brier differences on one set of questions."""

    def __init__(self, days: Mapping[str, str], outcomes: Mapping[str, int]) -> None:
        self.days, self.y = days, outcomes

    def one(self, a: str, pa: Probs, b: str, pb: Probs, qids: Sequence[str]) -> dict[str, Any]:
        """Brier(a) - Brier(b) with its interval and Diebold-Mariano p-value."""
        days, y = [self.days[q] for q in qids], [self.y[q] for q in qids]
        x, z = [pa[q] for q in qids], [pb[q] for q in qids]
        iv = paired_brier_difference(days, x, z, y)
        dm = diebold_mariano(days, brier_terms(x, y), brier_terms(z, y))
        return {
            "a": a, "b": b, "n": len(qids), "days": iv.days,
            "diff": round(iv.estimate, 4), "lo": round(iv.low, 4), "hi": round(iv.high, 4),
            "p_value": None if dm is None else round(dm.p_value, 4),
        }  # fmt: skip


def _family(rows: list[dict[str, Any]], size: int) -> list[dict[str, Any]]:
    """Holm-adjusted p-values and the pre-registered wording.

    `size` is the number of tests registered: one that was not run counts as p = 1, so leaving
    an arm out never makes the others look better."""
    padded = [r["p_value"] for r in rows] + [1.0] * (size - len(rows))
    for r, p in zip(rows, holm(padded), strict=False):
        r["p_holm"] = None if p is None else round(p, 4)
        clear = (r["lo"] > 0 or r["hi"] < 0) and p is not None and p < ALPHA
        better = r["a"] if r["diff"] < 0 else r["b"]
        r["label"] = f"supported: {better} is better" if clear else "no difference shown"
    return rows


def build(
    runs: Sequence[Mapping[str, Any]],
    ml_doc: Mapping[str, Any],
    *,
    golden_path: Path = GOLDEN,
    prereg_path: Path = Path(PREREG),
) -> LabResult:
    """The `LabResult` from the stored eval runs, in the order they were made."""
    items, sha = load(golden_path)
    if any(r["golden_sha256"] != sha for r in (*runs, ml_doc)):
        raise ValueError("a run or the ml file belongs to another question file")
    ids = {i.question.question_id for i in items}
    pairs = _Pairs(
        {i.question.question_id: i.question.batch_date.isoformat() for i in items},
        {i.question.question_id: i.outcome for i in items},
    )
    by_arm: dict[str, list[Mapping[str, Any]]] = {}
    for r in runs:
        if r["n_items"] != len(items):
            raise ValueError(f"{r['run_id']}: a pilot ({r['n_items']} questions) is not a run")
        by_arm.setdefault(_arm(r), []).append(r)
    if BASELINE not in by_arm:
        raise ValueError(f"the run of {BASELINE} is missing")
    first = {a: _probs(by_arm[a][0]) for a in ARMS if a in by_arm}
    compared = [a for a, p in first.items() if len(p) >= MIN_ANSWERED * len(items)]
    if BASELINE not in compared:
        raise ValueError(f"{BASELINE} answered under {MIN_ANSWERED:.0%}: nothing to compare with")
    refs: dict[str, Probs] = {
        "ml": {k: float(v) for k, v in ml_doc["probabilities"].items() if k in ids},
        "base_rate": {
            i.question.question_id: float(i.base_rate) for i in items if i.base_rate is not None
        },
    }
    arms = {**{a: first[a] for a in compared}, **refs}
    common = sorted(set.intersection(*(set(p) for p in arms.values())))
    metrics: dict[str, dict[str, float | int | str | None]] = {}
    for scope in ("all", *sorted({q.split("-")[0] for q in common})):
        qids = [q for q in common if scope in ("all", q.split("-")[0])]
        y = [pairs.y[q] for q in qids]
        for name, p in arms.items():
            x = [p[q] for q in qids]
            metrics[f"{name} / {scope}"] = {
                "n": len(qids),
                "brier": round(brier(x, y), 4),
                "log_score": round(log_score(x, y), 4),
                "ece": round(expected_calibration_error(x, y), 4),
            }
            if scope == "all" and name in by_arm:  # score and price in one row
                used = [r["metrics"][VARIANT] for r in by_arm[name]]
                metrics[f"{name} / all"]["cost_usd_per_1k"] = _per_1k(used)
    for name, mine in by_arm.items():
        m = [r["metrics"][VARIANT] for r in mine]
        asked = sum(x["n"] for x in m)
        metrics[f"{name} / cost"] = {
            "n": sum(x["answered"] for x in m),
            "asked": asked,
            "cost_usd_per_1k": _per_1k(m),
            "tokens_out_per_question": round(sum(x["output_tokens"] for x in m) / asked),
        }
    larger = [a for a in reversed(compared) if a != BASELINE]  # the dearest model first
    tiers = [pairs.one(a, arms[a], BASELINE, arms[BASELINE], common) for a in larger]
    versus_ml = [pairs.one(a, arms[a], "ml", arms["ml"], common) for a in compared]
    paired = _family(tiers, len(ARMS) - 1) + _family(versus_ml, len(ARMS))
    repeats: list[dict[str, Any]] = []
    for name, mine in by_arm.items():
        if len(mine) < 2:
            continue
        ps = [_probs(r) for r in mine]
        qids = sorted(set.intersection(*(set(p) for p in ps)))
        moved = [abs(ps[0][q] - ps[1][q]) for q in qids]
        metrics[f"{name} / repeats"] = {
            "n": len(qids),
            "runs": len(mine),
            "mean_change_between_runs": round(sum(moved) / len(moved), 4),
        }
        pair = pairs.one(f"{name}, average of {len(mine)} runs", average(ps), name, ps[0], qids)
        repeats.append(pair)
    paired += _family(repeats, len(repeats))
    cost = sum(float(r["metrics"][VARIANT]["cost_usd"]) for r in runs)
    left_out = [a for a in ARMS if a not in compared]
    return LabResult(
        experiment="model-tier-r1",
        title="Does a model that costs more forecast better? (replay)",
        created_at=max(str(r["created_at"]) for r in runs),
        why="Teams choose between a cheap and an expensive model of the same family every day; "
        "the price differs by a factor of 80 here. (anthropic-pricing)",
        prereg_sha256=hashlib.sha256(prereg_path.read_bytes()).hexdigest(),
        dataset_sha256={"golden": sha},
        artefacts={"eval_runs": ", ".join(str(r["run_id"]) for r in runs)},
        metrics=metrics,
        paired=paired,
        cost_usd=round(cost, 6),
        notes=[
            f"{len(common)} questions that every compared arm answered, of the {len(items)} in "
            "the first read-out; a replay, labelled evaluation, never the live record.",
            "`ml` is the live forecast of each morning, read from the ledger.",
            "Versions: "
            + "; ".join(f"{a} `{by_arm[a][0]['versions'][VARIANT]}`" for a in by_arm)
            + ".",
            "Paired differences are Brier(first) minus Brier(second) with day-block 95% intervals; "
            "`supported` also needs a Holm-adjusted p-value below 0.05 in its family.",
            *([f"Not compared: {', '.join(left_out)}."] if left_out else []),
        ],
        limits=[
            "420 questions from 30 days separate two forecasters only when they differ by about "
            "0.014 Brier; a smaller gain would not show.",
            "One prompt, low effort, no tools and no search: other settings may differ.",
            "A replay result alone changes no live forecaster.",
        ],
        card="docs/lab/model-tier-r1.md",
    )


def summary(r: LabResult) -> str:
    """The result in two sentences: score and price per model, then the registered readings."""
    rows = [(a, r.metrics[f"{a} / all"]) for a in ARMS if f"{a} / all" in r.metrics]
    prices = ", ".join(
        f"{_title(a)} {float(m['brier'] or 0):.3f} (US${float(m['cost_usd_per_1k'] or 0):.2f})"
        for a, m in rows
    )
    n = rows[0][1]["n"]

    def reading(b: str) -> str:
        pairs = [p for p in r.paired if p["b"] == b and p["a"] in ARMS]
        better = [_title(p["a"]) for p in pairs if p["label"] == f"supported: {p['a']} is better"]
        return " and ".join(better) if better else "none of the models"

    return (
        f"Brier score on {n} questions, with the price of 1,000 questions: {prices}. "
        f"Shown better than {_title(BASELINE)}: {reading(BASELINE)}. "
        f"Shown better than the classical model: {reading('ml')}."
    )


def _title(arm: str) -> str:
    return arm.replace("-", " ").capitalize()
