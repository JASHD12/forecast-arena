"""Price the plans of a flexible load under different forecasts (EUR, spot energy only)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from itertools import pairwise

import numpy as np

from arena.decision.schedule import (
    battery_plan,
    cheapest_block,
    cheapest_hours,
    earliest_hours,
    plan_cost,
)

#: Levels of the profile model; `mean_and_sigma` needs them to turn quantiles into a mean.
LEVELS = (0.02, 0.05, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 0.95, 0.98)
POLICIES = ("arrival", "persistence", "model_median", "model_risk", "oracle")
#: Width of the 10 to 90 percent range of a normal distribution in standard deviations.
Z_80 = 2.5631


@dataclass(frozen=True)
class Scenario:
    """A flexible load. All windows lie inside one Berlin day (hours 0 to 23)."""

    name: str
    kind: str  # "ev" | "battery" | "heatpump"
    power_kw: float
    energy_kwh: float  # EV: energy to deliver; battery: capacity; heat pump: unused
    start: int = 0
    end: int = 24
    block_hours: int = 0  # heat pump
    round_trip: float = 1.0  # battery


SCENARIOS = (
    Scenario("ev", "ev", power_kw=11.0, energy_kwh=20.0, start=0, end=7),
    Scenario("battery", "battery", power_kw=5.0, energy_kwh=10.0, round_trip=0.9),
    Scenario("heatpump", "heatpump", power_kw=2.0, energy_kwh=0.0, start=8, end=17, block_hours=3),
)


def mean_and_sigma(q: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Mean and a normal-equivalent sigma per hour from a (hours, 13) quantile array."""
    edges = [0.0] + [(a + b) / 2 for a, b in pairwise(LEVELS)] + [1.0]
    w = np.diff(np.asarray(edges))
    return q @ w, (q[:, 10] - q[:, 2]) / Z_80


def plan(sc: Scenario, buy: Sequence[float], sell: Sequence[float] | None = None) -> list[float]:
    """The plan a scenario makes if it believes the prices `buy` (and `sell`)."""
    if sc.kind == "ev":
        return cheapest_hours(buy, sc.energy_kwh, sc.power_kw, sc.start, sc.end)
    if sc.kind == "heatpump":
        return cheapest_block(buy, sc.block_hours, sc.power_kw, sc.start, sc.end)
    if sc.kind == "battery":
        return battery_plan(
            buy, sell if sell is not None else buy, sc.energy_kwh, sc.power_kw, sc.round_trip
        )
    raise ValueError(f"unknown scenario kind {sc.kind!r}")


def status_quo(sc: Scenario, n_hours: int) -> list[float]:
    """The plan without any price information."""
    if sc.kind == "ev":
        return earliest_hours(n_hours, sc.energy_kwh, sc.power_kw, sc.start, sc.end)
    if sc.kind == "heatpump":
        plan_ = [0.0] * n_hours
        for h in range(sc.start, sc.start + sc.block_hours):
            plan_[h] = sc.power_kw
        return plan_
    return [0.0] * n_hours  # a battery without price signals does not trade


def day_costs(
    sc: Scenario,
    actual: Sequence[float],
    persistence: Sequence[float],
    quantiles: np.ndarray,
    kappa: float,
) -> dict[str, float]:
    """EUR cost of each policy's plan, priced at the actual prices of the day."""
    mean, sigma = mean_and_sigma(quantiles)
    plans = {
        "arrival": status_quo(sc, len(actual)),
        "persistence": plan(sc, persistence),
        "model_median": plan(sc, quantiles[:, 6].tolist()),
        "model_risk": plan(sc, (mean + kappa * sigma).tolist(), (mean - kappa * sigma).tolist()),
        "oracle": plan(sc, actual),
    }
    return {name: plan_cost(p, actual) for name, p in plans.items()}
