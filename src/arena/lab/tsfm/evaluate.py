"""Test-period comparison of the transformer with LightGBM, in pinball and in euros (T514)."""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from datetime import date
from typing import Any

import numpy as np

from arena.backtest import decision_value as dv
from arena.decision.value import SCENARIOS, Scenario
from arena.lab.tsfm import data as D
from arena.lab.tsfm import train as T
from arena.lab.tsfm.model import TSModel
from arena.scoring.stats import day_block_bootstrap

N_IN = 21


def tsfm_preds(
    model: TSModel,
    days: Mapping[date, Sequence[float]],
    first: date,
    last: date,
    n_in: int = N_IN,
) -> dict[date, np.ndarray]:
    """Lock-time quantiles for every day in [first, last] with a full context."""
    model.use_calendar = True
    out = {}
    for d in dv.span(first, last):
        ctx = D.context_for(days, d, n_in)
        if ctx is not None and d in days:
            out[d] = T.predict(model, *ctx)
    return out


def _both(a: Mapping[date, np.ndarray], b: Mapping[date, np.ndarray]) -> list[date]:
    return sorted(set(a) & set(b))


def compare(
    days: Mapping[date, Sequence[float]],
    lgbm_val: Mapping[date, np.ndarray],
    lgbm_test: Mapping[date, np.ndarray],
    ts_val: Mapping[date, np.ndarray],
    ts_test: Mapping[date, np.ndarray],
    scenarios: Sequence[Scenario] = SCENARIOS,
) -> dict[str, Any]:
    """Metrics of both arms on the days both can forecast, with paired euro differences."""
    tv, tt = _both(lgbm_val, ts_val), _both(lgbm_test, ts_test)

    def pick(src: Mapping[date, np.ndarray], ds: Iterable[date]) -> dict[date, np.ndarray]:
        return {d: src[d] for d in ds}

    metrics: dict[str, dict[str, float | int | str | None]] = {}
    lg = dv.profile_metrics(days, pick(lgbm_test, tt))
    ts = dv.profile_metrics(days, pick(ts_test, tt))
    metrics["profile / tsfm_own"] = ts["profile / model"]
    metrics["profile / lightgbm"] = lg["profile / model"]
    for name in ("persistence", "last_week", "climatology"):
        metrics[f"profile / {name}"] = lg[f"profile / {name}"]
    kappas: dict[str, dict[str, float]] = {}
    for sc in scenarios:
        costs = {}
        for arm, v, t in (
            ("lightgbm", pick(lgbm_val, tv), pick(lgbm_test, tt)),
            ("tsfm_own", pick(ts_val, tv), pick(ts_test, tt)),
        ):
            k = dv.choose_kappa(sc, days, v)
            kappas.setdefault(sc.name, {})[arm] = k
            costs[arm] = dv.scenario_costs(sc, days, t, k)
            rows, _ = dv.summarise(sc, costs[arm])
            metrics[f"{sc.name} / model_risk ({arm})"] = rows["model_risk"]
        ds = sorted(costs["lightgbm"])
        diff = [costs["lightgbm"][d]["model_risk"] - costs["tsfm_own"][d]["model_risk"] for d in ds]
        b = day_block_bootstrap(ds, diff)
        metrics[f"{sc.name} / tsfm_own minus lightgbm"] = {
            "n": len(ds),
            "vs_lightgbm_eur_year": round(b.estimate * dv.DAYS_PER_YEAR, 1),
            "vs_lightgbm_ci": f"[{b.low * dv.DAYS_PER_YEAR:.1f}, {b.high * dv.DAYS_PER_YEAR:.1f}]",
        }
    return {"metrics": metrics, "kappas": kappas, "test_days": len(tt), "val_days": len(tv)}


def pinball_ratio(metrics: Mapping[str, Mapping[str, Any]]) -> float:
    """tsfm_own pinball divided by LightGBM pinball (H-TS1 needs <= 1.05)."""
    return float(
        metrics["profile / tsfm_own"]["profile_pinball"]
        / metrics["profile / lightgbm"]["profile_pinball"]
    )


def what_if(x: np.ndarray, last: int, shift: float, scale: float) -> np.ndarray:
    """The context with its `last` most recent days multiplied by `scale` and shifted by `shift`.

    The reference of `perturb` in site_ts/tsfm.ts (the what-if sliders on value.html)."""
    out = np.array(x, dtype="float64", copy=True)
    if last > 0:
        out[-last:] = out[-last:] * scale + shift
    return out
