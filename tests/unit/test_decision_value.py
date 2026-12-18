"""Decision value: policies, costs, summary and the backtest on a synthetic matrix."""

from __future__ import annotations

from datetime import date, timedelta

import numpy as np

from arena.backtest import decision_value as dv
from arena.decision.value import LEVELS, SCENARIOS, day_costs, mean_and_sigma, status_quo


def synthetic_days(first: date, n: int, seed: int = 1) -> dict[date, list[float]]:
    rng = np.random.default_rng(seed)
    out = {}
    for i in range(n):
        base = 60 + 20 * np.sin(2 * np.pi * i / 365)
        shape = 25 * np.sin(2 * np.pi * (np.arange(24) - 6) / 24)
        out[first + timedelta(days=i)] = list(base + shape + rng.normal(0, 4, 24))
    return out


def flat_quantiles(profile: list[float], spread: float = 5.0) -> np.ndarray:
    base = np.asarray(profile)[:, None]
    offs = np.linspace(-spread, spread, len(LEVELS))[None, :]
    return base + offs


def test_mean_and_sigma_of_a_symmetric_fan() -> None:
    q = flat_quantiles([50.0] * 24, 8.0)
    mean, sigma = mean_and_sigma(q)
    assert np.allclose(mean, 50.0, atol=0.5)
    assert (sigma > 0).all()


def test_oracle_is_never_worse_and_perfect_forecast_matches_it() -> None:
    actual = [float(60 + 30 * np.sin(h / 24 * 2 * np.pi)) for h in range(24)]
    q = flat_quantiles(actual, 0.0)
    for sc in SCENARIOS:
        c = day_costs(sc, actual, actual, q, 0.0)
        assert c["oracle"] <= min(c.values()) + 1e-9
        assert c["model_median"] == c["oracle"] == c["persistence"]
        assert c["arrival"] >= c["oracle"] - 1e-9


def test_status_quo_battery_does_not_trade() -> None:
    sc = next(s for s in SCENARIOS if s.kind == "battery")
    assert status_quo(sc, 24) == [0.0] * 24


def test_summarise_ratios_and_intervals() -> None:
    sc = next(s for s in SCENARIOS if s.kind == "ev")
    rng = np.random.default_rng(0)
    costs = {}
    for i in range(30):
        arrival = 10.0 + rng.normal(0, 0.1)
        costs[date(2026, 1, 1) + timedelta(days=i)] = {
            "arrival": arrival,
            "persistence": arrival - 1.0,
            "model_median": arrival - 1.5,
            "model_risk": arrival - 1.5,
            "oracle": arrival - 2.0,
        }
    rows, raw = dv.summarise(sc, costs)
    assert rows["oracle"]["capture_pct"] == 100.0
    assert abs(float(rows["model_risk"]["capture_pct"] or 0) - 75.0) < 1.0
    assert float(rows["model_risk"]["vs_persistence_eur_year"] or 0) > 0
    assert "2026-01" in raw["months_model_risk_minus_persistence_eur_day"]


def test_backtest_runs_on_a_synthetic_matrix_and_is_deterministic() -> None:
    days = synthetic_days(date(2023, 1, 1), 900)
    kw = {
        "val": (date(2025, 3, 1), date(2025, 3, 20)),
        "test": (date(2025, 4, 1), date(2025, 4, 30)),
        "retrain_days": 30,
        "params": {"n_estimators": 15},
    }
    a = dv.run(days, **kw)  # type: ignore[arg-type]
    b = dv.run(days, **kw)  # type: ignore[arg-type]
    assert a["metrics"] == b["metrics"]
    assert a["test_days"] == 30
    assert set(a["kappas"]) == {"ev", "battery", "heatpump"}
    row = a["metrics"]["ev / oracle"]
    assert row["capture_pct"] == 100.0
    assert a["metrics"]["profile / model"]["profile_pinball"] > 0
    payload = dv.demo_payload(days, a["test_preds"], a["kappas"])
    assert payload["label"] == "backtest" and len(payload["days"]) == 30


def test_days_hash_changes_with_the_data() -> None:
    d1 = synthetic_days(date(2025, 1, 1), 5)
    d2 = {k: list(v) for k, v in d1.items()}
    d2[date(2025, 1, 2)][0] += 0.01
    assert dv.days_sha256(d1) != dv.days_sha256(d2)
    assert dv.days_sha256(d1) == dv.days_sha256(d1)
