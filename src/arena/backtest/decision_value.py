"""Backtest of the euro value of an hourly price forecast (`decision-value-r1`).

Evaluation only (I4): nothing here touches the ledger or a live forecaster. Walk-forward: the
profile model is refitted every `retrain_days` on targets known before the block starts; each
scenario's risk weight `kappa` is chosen on the validation period and frozen before the test.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping, Sequence
from datetime import date, timedelta
from typing import Any

import numpy as np

from arena.backtest import power_profile as pp
from arena.decision.value import POLICIES, SCENARIOS, Scenario, day_costs
from arena.lab.results import LabResult
from arena.scoring.stats import day_block_bootstrap

KAPPAS = (0.0, 0.25, 0.5, 1.0)
DAYS_PER_YEAR = 365
LABEL = "backtest"


def days_sha256(days: Mapping[date, Sequence[float]]) -> str:
    """Hash of the day matrix actually used (dates and values at 2 decimals)."""
    h = hashlib.sha256()
    for d in sorted(days):
        h.update(f"{d.isoformat()}:".encode())
        h.update(",".join(f"{v:.2f}" for v in days[d]).encode())
        h.update(b"\n")
    return h.hexdigest()


def span(first: date, last: date) -> list[date]:
    """Every calendar day from `first` to `last`."""
    return [first + timedelta(days=i) for i in range((last - first).days + 1)]


def predict_period(
    days: Mapping[date, Sequence[float]],
    first: date,
    last: date,
    *,
    retrain_days: int,
    params: dict[str, Any] | None = None,
) -> dict[date, np.ndarray]:
    """Quantile profiles for every usable day in [first, last], refitting each block on the
    targets up to the day before the block (all known by the lock of the block's first day)."""
    out: dict[date, np.ndarray] = {}
    block = first
    while block <= last:
        model = pp.fit(days, block - timedelta(days=1), params=params)
        for d in span(block, min(last, block + timedelta(days=retrain_days - 1))):
            q = model.predict(days, d) if d in days else None
            if q is not None:
                out[d] = q
        block += timedelta(days=retrain_days)
    return out


def scenario_costs(
    sc: Scenario,
    days: Mapping[date, Sequence[float]],
    preds: Mapping[date, np.ndarray],
    kappa: float,
) -> dict[date, dict[str, float]]:
    """Cost of every policy on every predicted day."""
    out = {}
    for d, q in sorted(preds.items()):
        pers = days[d - timedelta(days=1)]
        out[d] = day_costs(sc, days[d], pers, q, kappa)
    return out


def choose_kappa(
    sc: Scenario, days: Mapping[date, Sequence[float]], preds: Mapping[date, np.ndarray]
) -> float:
    """The risk weight with the lowest mean `model_risk` cost on the validation period."""
    best = min(
        KAPPAS,
        key=lambda k: (
            float(np.mean([c["model_risk"] for c in scenario_costs(sc, days, preds, k).values()])),
            k,
        ),
    )
    return best


def _fmt(x: float, nd: int = 0) -> str:
    return f"{x:.{nd}f}"


def summarise(
    sc: Scenario, costs: Mapping[date, Mapping[str, float]]
) -> tuple[dict[str, dict[str, float | int | str | None]], dict[str, Any]]:
    """Metric rows per policy and the raw daily savings (for the demo and the card)."""
    days = sorted(costs)
    arr = np.array([costs[d]["arrival"] for d in days])
    pers = np.array([costs[d]["persistence"] for d in days])
    oracle_saving = float(np.mean(arr - np.array([costs[d]["oracle"] for d in days])))
    rows: dict[str, dict[str, float | int | str | None]] = {}
    for pol in POLICIES:
        c = np.array([costs[d][pol] for d in days])
        sav = day_block_bootstrap(days, list(arr - c))
        row: dict[str, float | int | str | None] = {
            "n": len(days),
            "cost_eur_day": round(float(c.mean()), 4),
            "saving_eur_year": round(sav.estimate * DAYS_PER_YEAR, 1),
            "saving_ci": f"[{sav.low * DAYS_PER_YEAR:.1f}, {sav.high * DAYS_PER_YEAR:.1f}]",
            "capture_pct": round(100 * sav.estimate / oracle_saving, 1)
            if oracle_saving > 1e-12
            else None,
        }
        if pol not in ("arrival", "persistence"):
            diff = day_block_bootstrap(days, list(pers - c))
            row["vs_persistence_eur_year"] = round(diff.estimate * DAYS_PER_YEAR, 1)
            row["vs_persistence_ci"] = (
                f"[{diff.low * DAYS_PER_YEAR:.1f}, {diff.high * DAYS_PER_YEAR:.1f}]"
            )
        rows[pol] = row
    months: dict[str, float] = {}
    for m in sorted({d.strftime("%Y-%m") for d in days}):
        sel = [d for d in days if d.strftime("%Y-%m") == m]
        months[m] = round(
            float(np.mean([costs[d]["persistence"] - costs[d]["model_risk"] for d in sel])), 4
        )
    raw = {"months_model_risk_minus_persistence_eur_day": months}
    return rows, raw


def profile_metrics(
    days: Mapping[date, Sequence[float]], preds: Mapping[date, np.ndarray]
) -> dict[str, dict[str, float | int | str | None]]:
    """Pinball loss and 10 to 90 coverage of the profile model against the three baselines."""
    acc: dict[str, list[float]] = {
        "model": [],
        "persistence": [],
        "last_week": [],
        "climatology": [],
    }
    cover: list[float] = []
    n = 0
    for d, q in sorted(preds.items()):
        base = pp.baselines(days, d)
        if base is None:
            continue
        y = np.asarray(days[d])
        acc["model"].append(pp.pinball(y, q))
        cover.append(float(np.mean((y >= q[:, 2]) & (y <= q[:, 10]))))
        for name, prof in base.items():
            acc[name].append(pp.pinball(y, np.tile(np.asarray(prof)[:, None], (1, q.shape[1]))))
        n += 1
    out: dict[str, dict[str, float | int | str | None]] = {}
    for name, vals in acc.items():
        out[f"profile / {name}"] = {"n": n, "profile_pinball": round(float(np.mean(vals)), 3)}
    out["profile / model"]["coverage80_pct"] = round(100 * float(np.mean(cover)), 1)
    return out


def run(
    days: Mapping[date, Sequence[float]],
    *,
    val: tuple[date, date],
    test: tuple[date, date],
    retrain_days: int = 91,
    params: dict[str, Any] | None = None,
    scenarios: Sequence[Scenario] = SCENARIOS,
) -> dict[str, Any]:
    """The whole study on a day matrix. Returns metrics, the chosen kappas and demo data."""
    val_preds = predict_period(days, *val, retrain_days=retrain_days, params=params)
    test_preds = predict_period(days, *test, retrain_days=retrain_days, params=params)
    metrics: dict[str, dict[str, float | int | str | None]] = {}
    metrics.update(profile_metrics(days, test_preds))
    kappas: dict[str, float] = {}
    months: dict[str, Any] = {}
    for sc in scenarios:
        k = choose_kappa(sc, days, val_preds)
        kappas[sc.name] = k
        rows, raw = summarise(sc, scenario_costs(sc, days, test_preds, k))
        for pol, row in rows.items():
            metrics[f"{sc.name} / {pol}"] = row
        months[sc.name] = raw["months_model_risk_minus_persistence_eur_day"]
    return {
        "metrics": metrics,
        "kappas": kappas,
        "months": months,
        "test_days": len(test_preds),
        "val_days": len(val_preds),
        "test_preds": test_preds,
    }


def demo_payload(
    days: Mapping[date, Sequence[float]],
    preds: Mapping[date, np.ndarray],
    kappas: Mapping[str, float],
) -> dict[str, Any]:
    """Compact per-day data for the browser demo: actual prices, yesterday's prices and the
    10/50/90 quantiles plus the mean and sigma the risk policy uses."""
    from arena.decision.value import mean_and_sigma

    rows = []
    for d, q in sorted(preds.items()):
        mean, sigma = mean_and_sigma(q)
        rows.append(
            {
                "day": d.isoformat(),
                "actual": [round(v, 2) for v in days[d]],
                "yesterday": [round(v, 2) for v in days[d - timedelta(days=1)]],
                "q10": [round(float(v), 2) for v in q[:, 2]],
                "q50": [round(float(v), 2) for v in q[:, 6]],
                "q90": [round(float(v), 2) for v in q[:, 10]],
                "mean": [round(float(v), 2) for v in mean],
                "sigma": [round(float(v), 2) for v in sigma],
            }
        )
    return {"label": LABEL, "kappas": dict(kappas), "days": rows}


def to_lab_result(
    study: Mapping[str, Any],
    *,
    created_at: str,
    prereg_sha256: str,
    data_sha256: str,
    days_left_out: int,
    first_day: date,
    last_day: date,
) -> LabResult:
    """The result file (a LabResult, labelled backtest)."""
    m = study["metrics"]
    notes = [
        f"BACKTEST, not the live record (I4). Test period: {study['test_days']} Berlin days; the "
        f"risk weight kappa was chosen on {study['val_days']} validation days and frozen: "
        + ", ".join(f"{k} {v}" for k, v in study["kappas"].items())
        + ".",
        f"Data: SMARD day-ahead price DE/LU, hourly, {first_day} to {last_day}; {days_left_out} "
        "days with 23 or 25 hours were left out, and so is every day whose 8 previous days "
        "include a left-out day (the features need them), so the test has "
        f"{study['test_days']} days instead of a full year. Annual figures are the mean daily "
        "value times 365.",
        "Costs are the spot energy part only: no VAT, grid fees, levies or taxes.",
    ]
    for sc in SCENARIOS:
        r = m.get(f"{sc.name} / model_risk")
        p = m.get(f"{sc.name} / persistence")
        if r and p:
            notes.append(
                f"{sc.name}: model_risk saves EUR {r['saving_eur_year']} a year against no price "
                f"information {r['saving_ci']} and EUR {r.get('vs_persistence_eur_year')} against "
                f"yesterday's prices {r.get('vs_persistence_ci')}; {r['capture_pct']}% of what "
                "perfect foresight saves."
            )
    return LabResult(
        experiment="decision-value-r1",
        title="Value of a day-ahead price forecast in euros (backtest, not the live record)",
        created_at=created_at,
        why=(
            "energy aggregators and traders schedule flexible loads before the auction and judge a "
            "forecast by what the plan costs, not by its score (source: docs/SOURCES.md, "
            "2026-12-06 rows)"
        ),
        prereg_sha256=prereg_sha256,
        dataset_sha256={"smard_4169_days": data_sha256},
        metrics=m,
        notes=notes,
        limits=[
            "Spot energy only; fixed and tax parts of a real bill do not depend on the forecast.",
            "Illustrative device parameters; savings scale with them and are not typical values.",
            "One market, one test year; dynamic-tariff users see tomorrow's prices after auction.",
            "Perfect foresight (oracle) is an upper bound that nobody can reach.",
        ],
        card="docs/lab/decision-value-r1.md",
    )


def dump(obj: Any) -> str:
    """Stable JSON text."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"))
