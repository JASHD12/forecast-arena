"""The on-demand estimate formula (Part A, D1): a probability for any threshold from the
distribution a model published in its morning forecast (`meta["dist"]`, T431).

This is the Python reference of what `ask.html` computes in the browser; the parity tests hold the
two together. An estimate is never a forecast of record (I1, I4): it is not written to the ledger.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from typing import Any

import numpy as np
from scipy.stats import t as student_t

from arena.forecasters.ml_weather import normal_sf


def _logit(p: float) -> float:
    p = min(max(p, 1e-4), 1 - 1e-4)
    return math.log(p / (1 - p))


def _cdf_at(levels: Sequence[float], values: Sequence[float], t: float) -> float:
    """Interpolated P(X <= t), tails halved as in `ml_power.cdf_at`."""
    v = np.sort(np.asarray(values, float))
    qs = np.asarray(levels, float)
    if t < v[0]:
        return float(qs[0] / 2)
    if t >= v[-1]:
        return float(1 - (1 - qs[-1]) / 2)
    return float(np.interp(t, v, qs))


def prob_above(dist: Mapping[str, Any], x: float) -> float:
    """P(quantity > x), where the quantity is the statistic, the variable or the price."""
    kind = dist["kind"]
    if kind == "normal":
        return normal_sf((x - float(dist["mean"])) / float(dist["sd"]))
    if kind == "student_t_return":
        r = math.log(x / float(dist["spot"]))
        return float(student_t.sf(r / float(dist["scale"]), float(dist["dof"])))
    if kind == "quantiles":
        raw = 1.0 - _cdf_at(dist["levels"], dist["values"], x)
        return _platt(raw, dist.get("platt"))
    raise ValueError(f"unknown distribution kind {kind!r}")


def prob_below(dist: Mapping[str, Any], x: float) -> float:
    """P(quantity < x)."""
    kind = dist["kind"]
    if kind == "quantiles":
        return _platt(_cdf_at(dist["levels"], dist["values"], x), dist.get("platt"))
    return 1.0 - prob_above(dist, x)


def prob_abs_move(dist: Mapping[str, Any], threshold: float) -> float:
    """P(|log return| > threshold), for the two-sided move questions of crypto and currencies."""
    if dist["kind"] != "student_t_return":
        raise ValueError("an absolute move needs a return distribution")
    return float(2 * student_t.sf(threshold / float(dist["scale"]), float(dist["dof"])))


def _platt(raw: float, platt: Mapping[str, float] | None) -> float:
    if not platt:
        return raw
    z = float(platt["coef"]) * _logit(raw) + float(platt["intercept"])
    return 1.0 / (1.0 + math.exp(-z))
