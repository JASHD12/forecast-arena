"""The selector evaluation (T430): walk-forward replay on the live record, verdicts H-SEL1 to 4.

Read-only: the ledger is only read. Pre-registration: lab/prereg/selector-r1.md (committed before
the first run). The numbers go into `evals/results/lab-selector-r1.json` and its card.
"""

from __future__ import annotations

import gzip
import json
from collections.abc import Sequence
from datetime import date
from typing import Any

from arena.agent.quant import power_estimate
from arena.lab import selector as sel
from arena.ledger import layout
from arena.scoring import stats
from arena.scoring.core import Record

NON_INFERIORITY = 0.005
ECE_MARGIN = 0.02


def reference_observations(ledger: Any, rec: Record) -> list[sel.Obs]:
    """The power reference estimate (`power_estimate`) of every resolved power question that has a
    stored morning context, as observations of the forecaster `reference` (P2)."""
    snaps: dict[date, dict[str, Any]] = {}
    out: list[sel.Obs] = []
    for qid, q in sorted(rec.questions.items()):
        r = rec.resolutions.get(qid)
        if q.domain != "power" or r is None or qid in rec.voids:
            continue
        if q.batch_date not in snaps:
            rel = f"{layout.snapshot_dir('power', q.batch_date)}/morning_context.json.gz"
            snaps[q.batch_date] = (
                json.loads(gzip.decompress(ledger.read_bytes(rel))) if ledger.exists(rel) else {}
            )
        ctx = snaps[q.batch_date].get(qid)
        if ctx is None:
            continue
        try:
            p = float(power_estimate(q, ctx)["probability"])
        except (ValueError, KeyError):
            continue
        out.append(sel.Obs(qid, sel.REFERENCE, "power", q.template, q.batch_date, p, r.outcome))
    return out


def _summary(rows: Sequence[sel.Replayed], arm: str) -> dict[str, float | int]:
    p = [r.arms[arm] for r in rows if arm in r.arms]
    y = [r.outcome for r in rows if arm in r.arms]
    if not p:
        return {"n": 0}
    return {
        "n": len(p),
        "brier": round(float(sum(stats.brier_terms(p, y)) / len(p)), 4),
        "ece": round(float(stats.expected_calibration_error(p, y)), 4),
    }


def _paired(rows: Sequence[sel.Replayed], a: str, b: str) -> dict[str, Any] | None:
    use = [r for r in rows if a in r.arms and b in r.arms]
    if len(use) < 2:
        return None
    iv = stats.paired_brier_difference(
        [r.day.isoformat() for r in use],
        [r.arms[a] for r in use],
        [r.arms[b] for r in use],
        [r.outcome for r in use],
    )
    return {
        "a": a,
        "b": b,
        "diff": round(iv.estimate, 5),
        "lo": round(iv.low, 5),
        "hi": round(iv.high, 5),
        "n": iv.n,
        "days": iv.days,
    }


def evaluate(
    rec: Record, ledger: Any, official_start: date | None, pool_p2: bool = True
) -> dict[str, Any]:
    """Both pools, official and rehearsal days, and the four verdicts."""
    obs = sel.observations(rec)
    p1 = sel.replay(obs)
    p2: list[sel.Replayed] = []
    if pool_p2:
        ref = reference_observations(ledger, rec)
        ml_only = [o for o in obs if o.forecaster_id == sel.FALLBACK]
        p2 = sel.replay([*ml_only, *ref], pool=(sel.FALLBACK, sel.REFERENCE))
    out: dict[str, Any] = {"tables": {}, "paired": [], "verdicts": {}}
    for label, rows in (("p1", p1), ("p2", p2)):
        for scope, part in (
            ("official", [r for r in rows if official_start and r.day >= official_start]),
            ("rehearsal", [r for r in rows if not official_start or r.day < official_start]),
        ):
            key = f"{label}/{scope}"
            arms = ("select", "blend", "ml", "equal_mean", "base_rate")
            out["tables"][key] = {a: _summary(part, a) for a in arms}
            for a, b in (("select", "ml"), ("blend", "equal_mean")):
                if label == "p2" and a == "blend":
                    continue
                pr = _paired(part, a, b)
                if pr:
                    out["paired"].append({"pool": label, "scope": scope, **pr})
    out["verdicts"] = verdicts(out["paired"], out["tables"])
    out["n_questions"] = {"p1": len(p1), "p2": len(p2)}
    return out


def verdicts(paired: Sequence[dict[str, Any]], tables: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """H-SEL1 to H-SEL4 on the official days exactly as pre-registered; None means no data."""

    def find(pool: str, a: str, b: str) -> dict[str, Any] | None:
        for p in paired:
            if p["pool"] == pool and p["scope"] == "official" and p["a"] == a and p["b"] == b:
                return p
        return None

    s1, s2, s3 = (
        find("p1", "select", "ml"),
        find("p1", "blend", "equal_mean"),
        find("p2", "select", "ml"),
    )
    t = tables.get("p1/official", {})
    ece_sel, ece_ml = t.get("select", {}).get("ece"), t.get("ml", {}).get("ece")
    return {
        "H-SEL1": {"met": None if s1 is None else s1["hi"] < 0, "interval": s1},
        "H-SEL2": {"met": None if s2 is None else s2["hi"] < 0, "interval": s2},
        "H-SEL3": {"met": None if s3 is None else s3["hi"] < NON_INFERIORITY, "interval": s3},
        "H-SEL4": {
            "met": None if ece_sel is None or ece_ml is None else ece_sel - ece_ml <= ECE_MARGIN,
            "ece_select": ece_sel,
            "ece_ml": ece_ml,
        },
    }
