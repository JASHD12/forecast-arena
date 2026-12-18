"""Estimates two to seven steps ahead for crypto and currencies (T435; lab/prereg/horizon-r1.md).

The live `ml` models publish a one-step return distribution (`meta["dist"]`: Student-t, centred at
zero). A lead of `k` steps uses the same distribution with the scale multiplied by `sqrt(k / h0)`;
nothing is fitted. This module replays that rule on the pinned price histories (a backtest, labelled
so everywhere, I4) and applies the pre-registered offer rule per topic and lead (H-HOR1). The live
models are not touched (I8); an estimate is never a forecast of record (I1).
"""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any

import numpy as np

from arena.forecasters import ml_crypto, ml_markets
from arena.lab.estimates import prob_above
from arena.lab.estimates_eval import LEVELS, quantile
from arena.scoring import stats

LEADS = (2, 3, 4, 5, 6, 7)
MIN_CASES = 100
MIN_ORIGINS = 60
ECE_LIMIT = 0.05
CONTEXT = 60  # observations the live context holds (domains.crypto.CONTEXT_DAYS)
TOPICS = ("crypto", "markets")


@dataclass(frozen=True)
class Case:
    """One scored lead-k estimate."""

    topic: str
    entity: str
    origin: date
    lead: int
    level: float
    p: float
    y: int


def scaled(dist: Mapping[str, Any], k: int) -> dict[str, Any]:
    """The distribution of the `k`-step return: scale times sqrt(k / h0), same family and dof."""
    if dist.get("kind") != "student_t_return":
        raise ValueError("only a return distribution can be scaled to a longer lead")
    h0 = float(dist.get("horizon_days") or 1)
    if k < 1 or h0 <= 0:
        raise ValueError("lead and published horizon must be positive")
    out = dict(dist)
    out["scale"] = float(dist["scale"]) * math.sqrt(k / h0)
    out["horizon_days"] = k
    return out


def crypto_dist(rows: list[tuple[date, float]]) -> dict[str, Any] | None:
    """The one-step distribution of `ml_crypto.CryptoModel.dist` from the last prices."""
    sigma = math.sqrt(ml_crypto.ewma_variance(rows))
    if sigma <= 0:
        return None
    return {
        "kind": "student_t_return",
        "spot": round(rows[-1][1], 6),
        "scale": float(f"{sigma * math.sqrt((ml_crypto.DOF - 2) / ml_crypto.DOF):.12g}"),
        "dof": ml_crypto.DOF,
        "horizon_days": 1,
    }


def markets_dist(rows: list[tuple[date, float]]) -> dict[str, Any] | None:
    """The one-fixing distribution of `ml_markets.MarketsModel.dist` (one weekday step)."""
    sigma = math.sqrt(ml_markets.ewma_daily_variance(rows))
    if sigma <= 0:
        return None
    return {
        "kind": "student_t_return",
        "spot": round(rows[-1][1], 6),
        "scale": float(f"{sigma * math.sqrt((ml_markets.DOF - 2) / ml_markets.DOF):.12g}"),
        "dof": ml_markets.DOF,
        "horizon_days": 1,
    }


def add_weekdays(d: date, n: int) -> date:
    """The date `n` weekdays after `d` (Monday to Friday)."""
    while n > 0:
        d += timedelta(days=1)
        if d.weekday() < 5:
            n -= 1
    return d


def _cases(
    topic: str,
    entity: str,
    series: Mapping[date, float],
    one_step: Any,
    target_of: Any,
    leads: Sequence[int],
) -> list[Case]:
    days = sorted(series)
    out: list[Case] = []
    for i in range(CONTEXT - 1, len(days)):
        origin = days[i]
        rows = [(d, series[d]) for d in days[i - CONTEXT + 1 : i + 1]]
        try:
            base = one_step(rows)
        except ValueError:
            continue
        if base is None:
            continue
        for k in leads:
            end = series.get(target_of(origin, k))
            if end is None:
                continue  # no price on the lead day: skipped, never filled
            real = math.log(end / series[origin])
            dk = scaled(base, k)
            for alpha in LEVELS:
                x = quantile(dk, alpha)
                p = prob_above(dk, float(dk["spot"]) * math.exp(x))
                out.append(Case(topic, entity, origin, k, alpha, p, int(real > x)))
    return out


def crypto_cases(
    prices: Mapping[str, Mapping[date, float]], leads: Sequence[int] = LEADS
) -> list[Case]:
    """Cases for crypto: leads in calendar days, price stamped 00:00 UTC."""
    out: list[Case] = []
    for coin, series in sorted(prices.items()):
        out += _cases(
            "crypto", coin, series, crypto_dist, lambda d, k: d + timedelta(days=k), leads
        )
    return out


def markets_cases(
    rates: Mapping[str, Mapping[date, float]], leads: Sequence[int] = LEADS
) -> list[Case]:
    """Cases for currencies: leads in weekdays after the origin fixing."""
    out: list[Case] = []
    for ccy, series in sorted(rates.items()):
        out += _cases("markets", ccy, series, markets_dist, add_weekdays, leads)
    return out


def verdict(n: int, origins: int, ece: float) -> str:
    """H-HOR1: met, not met, or not yet measured."""
    if n < MIN_CASES or origins < MIN_ORIGINS:
        return "not yet measured"
    return "met" if ece <= ECE_LIMIT else "not met"


def summarise(rows: Sequence[Case]) -> dict[str, dict[int, dict[str, Any]]]:
    """Per topic and lead: cases, origin days, Brier, constant-0.5 Brier, ECE and the verdict."""
    by: dict[tuple[str, int], list[Case]] = defaultdict(list)
    for c in rows:
        by[(c.topic, c.lead)].append(c)
    out: dict[str, dict[int, dict[str, Any]]] = {}
    for (topic, lead), cs in sorted(by.items()):
        p, y = [c.p for c in cs], [c.y for c in cs]
        ece = float(stats.expected_calibration_error(p, y))
        origins = len({(c.entity, c.origin) for c in cs})
        out.setdefault(topic, {})[lead] = {
            "n": len(cs),
            "origins": origins,
            "brier": round(float(np.mean(stats.brier_terms(p, y))), 4),
            "brier_half": round(float(np.mean([(0.5 - v) ** 2 for v in y])), 4),
            "ece": round(ece, 4),
            "h_hor1": verdict(len(cs), origins, ece),
        }
    return out


def gate(summary: Mapping[str, Mapping[int, Mapping[str, Any]]]) -> dict[str, dict[str, str]]:
    """The offer table the site reads: topic, lead (as text), verdict."""
    return {t: {str(k): str(v["h_hor1"]) for k, v in sorted(m.items())} for t, m in summary.items()}
