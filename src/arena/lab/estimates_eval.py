"""Calibration replay of the on-demand estimates (T433; lab/prereg/selector-r1.md, H-EST1).

For every resolved question whose model distribution is known, five thresholds are drawn at the
model's own quantiles 0.1, 0.3, 0.5, 0.7 and 0.9 (so they are not chosen with hindsight); the
estimate is computed with the same formula the browser uses (`arena.lab.estimates`) and scored
against the realised value. The distribution comes from the published `meta["dist"]` when a forecast
has one, otherwise it is recomputed from the stored morning context with the model code that needs
no trained artefact (crypto, currencies, weather). Read-only; nothing is written to the ledger.
"""

from __future__ import annotations

import gzip
import json
import math
from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from typing import Any

import numpy as np
from scipy.stats import norm
from scipy.stats import t as student_t

from arena.forecasters.ml_crypto import CryptoModel
from arena.forecasters.ml_markets import MarketsModel
from arena.forecasters.ml_weather import WeatherRules
from arena.lab.estimates import prob_above, prob_below
from arena.ledger import layout
from arena.models import Question
from arena.scoring import stats
from arena.scoring.core import Record

LEVELS = (0.1, 0.3, 0.5, 0.7, 0.9)
MIN_CASES = 100
ECE_LIMIT = 0.05
RULE_MODELS: dict[str, Any] = {
    "crypto": CryptoModel(),
    "markets": MarketsModel(),
    "weather": WeatherRules(),
}


@dataclass(frozen=True)
class Case:
    """One scored estimate."""

    question_id: str
    domain: str
    variable: str
    day: date
    level: float
    p: float
    y: int


def quantile(dist: Mapping[str, Any], alpha: float) -> float:
    """The `alpha` quantile of the distribution's quantity (return, statistic or variable)."""
    kind = dist["kind"]
    if kind == "normal":
        return float(dist["mean"]) + float(dist["sd"]) * float(norm.ppf(alpha))
    if kind == "student_t_return":
        return float(dist["scale"]) * float(student_t.ppf(alpha, float(dist["dof"])))
    if kind == "quantiles":
        return float(np.interp(alpha, dist["levels"], sorted(dist["values"])))
    raise ValueError(f"unknown distribution kind {kind!r}")


def realised(q: Question, dist: Mapping[str, Any], res: Any) -> float | None:
    """The realised value of the distribution's quantity, from the resolution."""
    used = res.evidence.values_used
    if dist["kind"] == "student_t_return":
        for a, b in (("p0", "p1"), ("f0", "f1")):
            if a in used and b in used:
                return math.log(float(used[b]) / float(used[a]))
        return None
    return None if res.observed_value is None else float(res.observed_value)


def _estimate(dist: Mapping[str, Any], alpha: float) -> tuple[float, float]:
    """(threshold in the quantity's own units, the estimate of P(quantity > threshold))."""
    x = quantile(dist, alpha)
    if dist["kind"] == "student_t_return":
        # the browser asks for a price level K; the return threshold is ln(K / spot)
        k = float(dist["spot"]) * math.exp(x)
        return x, prob_above(dist, k)
    return x, prob_above(dist, x)


def _snapshot(ledger: Any, cache: dict[tuple[str, date], dict[str, Any]], q: Question) -> Any:
    key = (q.domain, q.batch_date)
    if key not in cache:
        rel = f"{layout.snapshot_dir(q.domain, q.batch_date)}/morning_context.json.gz"
        cache[key] = (
            json.loads(gzip.decompress(ledger.read_bytes(rel))) if ledger.exists(rel) else {}
        )
    return cache[key]


def _variable(q: Question, dist: Mapping[str, Any]) -> str:
    if dist["kind"] == "student_t_return":
        return "price" if q.domain == "crypto" else "rate"
    return str(dist.get("variable") or dist.get("stat") or q.template)


def cases(rec: Record, ledger: Any) -> list[Case]:
    """Every scored estimate of the record."""
    published: dict[str, dict[str, Any]] = {}
    for f in rec.forecasts:
        if f.forecaster_id == "ml" and isinstance(f.meta.get("dist"), dict):
            published.setdefault(f.question_id, f.meta["dist"])
    snaps: dict[tuple[str, date], dict[str, Any]] = {}
    out: list[Case] = []
    for qid, q in sorted(rec.questions.items()):
        res = rec.resolutions.get(qid)
        if res is None or qid in rec.voids or q.template in ("up", "wet_day", "wetter_than"):
            continue
        dist = published.get(qid)
        if dist is None and q.domain in RULE_MODELS and q.template != "up":
            ctx = _snapshot(ledger, snaps, q).get(qid)
            if ctx is not None:
                try:
                    dist = RULE_MODELS[q.domain].dist(q, ctx)
                except (ValueError, KeyError, TypeError):
                    dist = None
        if dist is None:
            continue
        x_real = realised(q, dist, res)
        if x_real is None:
            continue
        below = dist["kind"] == "normal" and dist.get("variable") == "tmin"
        for alpha in LEVELS:
            x, p_above = _estimate(dist, alpha)
            if below:  # frost: the model's question is "below", so score P(tmin < x)
                p, y = prob_below(dist, x), int(x_real < x)
            else:
                p, y = p_above, int(x_real > x)
            out.append(Case(qid, q.domain, _variable(q, dist), q.batch_date, alpha, p, y))
    return out


def summarise(rows: Sequence[Case]) -> dict[str, Any]:
    """Per topic: Brier, the constant-0.5 Brier, ECE, a reliability table and the H-EST1 verdict."""
    by: dict[str, list[Case]] = defaultdict(list)
    for c in rows:
        by[c.domain].append(c)
    out: dict[str, Any] = {}
    for dom, cs in sorted(by.items()):
        p, y = [c.p for c in cs], [c.y for c in cs]
        ece = float(stats.expected_calibration_error(p, y))
        bins = stats.calibration_bins(p, y, bins=10, min_count=10)
        out[dom] = {
            "n": len(cs),
            "questions": len({c.question_id for c in cs}),
            "days": len({c.day for c in cs}),
            "brier": round(float(np.mean(stats.brier_terms(p, y))), 4),
            "brier_half": round(float(np.mean([(0.5 - v) ** 2 for v in y])), 4),
            "ece": round(ece, 4),
            "reliability": [
                {
                    "low": round(b.low, 2),
                    "high": round(b.high, 2),
                    "n": b.n,
                    "forecast": round(b.mean_forecast, 3),
                    "observed": round(b.observed_rate, 3),
                }
                for b in bins
            ],
            "h_est1": (
                "not yet measured"
                if len(cs) < MIN_CASES
                else ("met" if ece <= ECE_LIMIT else "not met")
            ),
        }
    return out
