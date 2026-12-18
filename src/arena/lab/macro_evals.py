# ruff: noqa: E501
"""Failure-pattern clustering of agent traces (T500, `lab/prereg/macro-evals-r1.md`).

Idea from OpenAI's "Macro Evals for Agentic Systems": per-question eval signals are only useful once they
are grouped into recurring patterns. Here the units are the scored forecasts of one agent forecaster, the
features describe behaviour only (tools, errors, tokens, confidence, domain; never the outcome), k-means
groups them, and each cluster is then described with the outcomes: size, Brier, share of the total loss.
Deterministic for a fixed seed; no model call; clusters are named by code from their features.
"""

from __future__ import annotations

import json
import warnings
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any

import numpy as np

from arena.lab.results import LabResult

EXPERIMENT = "macro-evals-r1"
MIN_UNITS = 30
K_RANGE = (2, 6)
SEED = 0
FEATURES = (
    "tool_calls",
    "tool_errors",
    "estimate_calls",
    "tokens",
    "repair",
    "dist_from_half",
    "dist_from_base",
)
CONFIDENT = (0.2, 0.8)


@dataclass(frozen=True)
class Unit:
    """One scored forecast of the agent with its trace."""

    question_id: str
    domain: str
    probability: float
    outcome: int
    tool_calls: int
    tool_errors: int
    estimate_calls: int
    tokens: int
    repair: int
    dist_from_base: float

    @property
    def brier(self) -> float:
        """Squared error of the forecast."""
        return (self.probability - self.outcome) ** 2

    @property
    def confident_miss(self) -> bool:
        """Above 0.8 and NO, or below 0.2 and YES."""
        return (self.probability > CONFIDENT[1] and self.outcome == 0) or (
            self.probability < CONFIDENT[0] and self.outcome == 1
        )


def read_traces(ledger: Any, forecaster_id: str) -> dict[str, dict[str, Any]]:
    """Trace lines of one forecaster from `agent_traces/`, by question id."""
    out: dict[str, dict[str, Any]] = {}
    for rel in ledger.list_files("agent_traces"):
        for line in ledger.read_bytes(rel).decode("utf-8").splitlines():
            if line.strip():
                x = json.loads(line)
                if x.get("forecaster_id") == forecaster_id:
                    out[x["question_id"]] = x
    return out


def build_units(rec: Any, traces: dict[str, dict[str, Any]], forecaster_id: str) -> list[Unit]:
    """Units: the scored forecasts of `forecaster_id` that have a trace line."""
    base = {f.question_id: f.probability for f in rec.forecasts if f.forecaster_id == "base_rate"}
    units = []
    for s in sorted(rec.scored, key=lambda s: s.question_id):
        t = traces.get(s.question_id)
        if s.forecaster_id != forecaster_id or t is None:
            continue
        calls = t.get("tool_calls", [])
        spans = t.get("spans", [])
        b = base.get(s.question_id)
        units.append(
            Unit(
                s.question_id, s.domain, s.probability, s.outcome, len(calls),
                sum(1 for c in calls if c.get("ok") is False),
                sum(1 for c in calls if c.get("tool") == "estimate_probability"),
                sum(int(x.get("input_tokens", 0)) + int(x.get("output_tokens", 0)) for x in spans),
                int(any(x.get("repair") for x in spans)),
                abs(s.probability - b) if b is not None else 0.0,
            )
        )  # fmt: skip
    return units


def feature_matrix(units: Sequence[Unit]) -> tuple[np.ndarray, list[str]]:
    """Standardised behaviour features plus one column per domain; no outcome in them."""
    domains = sorted({u.domain for u in units})
    raw = np.array(
        [
            [
                u.tool_calls,
                u.tool_errors,
                u.estimate_calls,
                u.tokens,
                u.repair,
                abs(u.probability - 0.5),
                u.dist_from_base,
            ]
            + [1.0 if u.domain == d else 0.0 for d in domains]
            for u in units
        ],
        dtype=float,
    )
    sd = raw.std(axis=0)
    z = np.where(sd > 0, (raw - raw.mean(axis=0)) / np.where(sd > 0, sd, 1.0), 0.0)
    return z, [*FEATURES, *[f"domain={d}" for d in domains]]


def cluster(units: Sequence[Unit], seed: int = SEED) -> tuple[list[int], float, int] | None:
    """Labels, silhouette and k (best silhouette over K_RANGE, ties to the smaller k), or None if too few units."""
    if len(units) < MIN_UNITS:
        return None
    from sklearn.cluster import KMeans
    from sklearn.exceptions import ConvergenceWarning
    from sklearn.metrics import silhouette_score

    z, _ = feature_matrix(units)
    best: tuple[float, int, list[int]] | None = None
    for k in range(K_RANGE[0], min(K_RANGE[1], len(units) - 1) + 1):
        with warnings.catch_warnings():
            warnings.simplefilter(
                "ignore", ConvergenceWarning
            )  # duplicate points give fewer clusters
            labels = KMeans(n_clusters=k, n_init=10, random_state=seed).fit_predict(z)
        if len(set(labels)) < 2:
            continue
        sil = float(silhouette_score(z, labels))
        if best is None or sil > best[0] + 1e-12:
            best = (sil, k, [int(x) for x in labels])
    return None if best is None else (best[2], best[0], best[1])


def describe(units: Sequence[Unit], labels: Sequence[int]) -> list[dict[str, Any]]:
    """Per cluster: size, Brier, loss share, confident-miss share, behaviour means and a code-made name."""
    z, names = feature_matrix(units)
    total_loss = sum(u.brier for u in units) or 1.0
    total_miss = sum(u.confident_miss for u in units)
    out = []
    for c in sorted(set(labels)):
        idx = [i for i, lab in enumerate(labels) if lab == c]
        us = [units[i] for i in idx]
        dev = z[idx].mean(axis=0)
        top = [names[j] for j in np.argsort(-np.abs(dev))[:2] if abs(dev[j]) > 1e-9]
        words = [
            f"{'high' if dev[names.index(n)] > 0 else 'low'} {n.replace('_', ' ')}"
            if not n.startswith("domain=")
            else (f"mostly {n[7:]}" if dev[names.index(n)] > 0 else f"little {n[7:]}")
            for n in top
        ]
        doms = sorted({u.domain for u in us})
        dom_share = {d: sum(u.domain == d for u in us) / len(us) for d in doms}
        dominant = max(doms, key=lambda d: (dom_share[d], d))
        out.append(
            {
                "cluster": c, "name": ", ".join(words) or "average behaviour", "n": len(us),
                "share_of_units": len(us) / len(units),
                "brier": sum(u.brier for u in us) / len(us),
                "loss_share": sum(u.brier for u in us) / total_loss,
                "confident_miss_share": (sum(u.confident_miss for u in us) / total_miss) if total_miss else 0.0,
                "mean_tool_calls": sum(u.tool_calls for u in us) / len(us),
                "tool_error_share": sum(u.tool_errors for u in us) / max(1, sum(u.tool_calls for u in us)),
                "mean_tokens": sum(u.tokens for u in us) / len(us),
                "dominant_domain": dominant, "dominant_domain_share": dom_share[dominant],
            }
        )  # fmt: skip
    return out


def to_lab_result(
    forecaster_id: str, units: Sequence[Unit], created_at: datetime, prereg_text: str = ""
) -> LabResult:
    """The stored result; metrics are one row per cluster plus the overall row."""
    import hashlib

    res = cluster(units)
    overall: dict[str, float | int | str | None] = {
        "n": len(units),
        "brier": round(sum(u.brier for u in units) / len(units), 6) if units else None,
        "loss_share_pct": 100.0 if units else None,
        "mean_tool_calls": round(sum(u.tool_calls for u in units) / len(units), 3)
        if units
        else None,
    }
    metrics: dict[str, dict[str, float | int | str | None]] = {f"{forecaster_id} / all": overall}
    notes = []
    if res is None:
        notes.append(
            f"Too few scored traces ({len(units)} < {MIN_UNITS}): no clustering is reported."
        )
    else:
        labels, sil, k = res
        rows = describe(units, labels)
        for r in rows:
            metrics[f"{forecaster_id} / cluster {r['cluster']}: {r['name']}"] = {
                "n": r["n"], "brier": round(r["brier"], 6), "loss_share_pct": round(100 * r["loss_share"], 2),
                "mean_tool_calls": round(r["mean_tool_calls"], 3),
                "tool_error_rate_pct": round(100 * r["tool_error_share"], 2),
                "mean_tokens": round(r["mean_tokens"], 1),
            }  # fmt: skip
        h1 = [
            r
            for r in rows
            if r["share_of_units"] > 0 and r["loss_share"] >= 1.25 * r["share_of_units"]
        ]
        notes.append(
            f"k={k} chosen by silhouette {sil:.3f} (seed {SEED}); silhouette near 0 means weak structure."
        )
        notes.append(
            "H-MA1 (a cluster carries at least 1.25 times its share of the units as loss): "
            + (
                "yes: "
                + "; ".join(
                    f"cluster {r['cluster']} ({100 * r['share_of_units']:.0f}% of units, {100 * r['loss_share']:.0f}% of loss)"
                    for r in h1
                )
                if h1
                else "no"
            )
        )
        if h1:
            notes.append(
                "H-MA2 (dominant domain under 90% of that cluster): "
                + "; ".join(
                    f"cluster {r['cluster']}: {'yes' if r['dominant_domain_share'] < 0.9 else 'no'} ({r['dominant_domain']} {100 * r['dominant_domain_share']:.0f}%)"
                    for r in h1
                )
            )
    return LabResult(
        experiment=EXPERIMENT,
        title="Recurring behaviour patterns of the agent, and what they cost",
        created_at=created_at.isoformat(),
        why="Grouping per-question signals into recurring failure patterns is how teams find what to fix in an agent, rather than reading single traces. (openai-cookbook-macro-evals)",
        prereg_sha256=hashlib.sha256(prereg_text.encode("utf-8")).hexdigest()
        if prereg_text
        else None,
        metrics=metrics,
        notes=notes,
        limits=[
            "Clusters describe this sample; they are not causes, and k-means finds groups even in noise.",
            "Failed tools include tools without data for a topic. No cluster is used to change a live forecaster (I8).",
        ],
        card="docs/lab/macro-evals-r1.md",
    )
