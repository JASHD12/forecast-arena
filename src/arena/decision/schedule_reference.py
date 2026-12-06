"""Reference schedulers for a flexible load (pure functions, no I/O).

`cheapest_hours` is the piece the repository owner is asked to write by hand
(`docs/owner/defend.md`); `schedule.py` re-exports this reference until they do. The other
functions here are not part of that exercise.
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np


def cheapest_hours(
    prices: Sequence[float], need_kwh: float, power_kw: float, start: int, end: int
) -> list[float]:
    """Energy (kWh) to draw in each hour so that `need_kwh` is delivered inside the hours
    `start <= h < end` at least total cost: the cheapest hours first at full power, the last
    one partly. Ties go to the earlier hour. Raises ValueError if the window is too short."""
    if need_kwh < 0 or power_kw <= 0 or not 0 <= start <= end <= len(prices):
        raise ValueError("invalid arguments")
    if need_kwh > power_kw * (end - start) + 1e-9:
        raise ValueError("the window cannot deliver the requested energy")
    plan = [0.0] * len(prices)
    left = need_kwh
    for h in sorted(range(start, end), key=lambda i: (prices[i], i)):
        if left <= 1e-12:
            break
        take = min(power_kw, left)
        plan[h] = take
        left -= take
    return plan


def earliest_hours(
    n_hours: int, need_kwh: float, power_kw: float, start: int, end: int
) -> list[float]:
    """The status quo: draw at full power from `start` on until the need is met."""
    if need_kwh > power_kw * (end - start) + 1e-9:
        raise ValueError("the window cannot deliver the requested energy")
    plan = [0.0] * n_hours
    left = need_kwh
    for h in range(start, end):
        if left <= 1e-12:
            break
        plan[h] = min(power_kw, left)
        left -= plan[h]
    return plan


def cheapest_block(
    prices: Sequence[float], length: int, power_kw: float, start: int, end: int
) -> list[float]:
    """Run `power_kw` for `length` consecutive hours inside [start, end) at least total cost
    (a heat-pump block). Ties go to the earlier start."""
    if length <= 0 or power_kw <= 0 or end - start < length:
        raise ValueError("invalid arguments")
    best = min(range(start, end - length + 1), key=lambda s: (sum(prices[s : s + length]), s))
    plan = [0.0] * len(prices)
    for h in range(best, best + length):
        plan[h] = power_kw
    return plan


def battery_plan(
    buy: Sequence[float],
    sell: Sequence[float],
    capacity_kwh: float,
    power_kw: float,
    round_trip: float,
) -> list[float]:
    """One day of battery arbitrage as a linear programme (scipy HiGHS, deterministic).

    `buy[h]` / `sell[h]` are the prices the plan believes in when charging and discharging in
    hour h. Returns the net grid flow in kWh per hour: positive = charge from the grid,
    negative = discharge to the grid. The battery starts and ends empty; the losses
    (sqrt(round_trip) each way) are taken on charging and on discharging."""
    from scipy.optimize import linprog

    n = len(buy)
    if len(sell) != n or capacity_kwh <= 0 or power_kw <= 0 or not 0 < round_trip <= 1:
        raise ValueError("invalid arguments")
    eta = round_trip**0.5
    # variables: c_0..c_{n-1} (grid kWh charged), d_0..d_{n-1} (grid kWh delivered)
    cost = np.concatenate([np.asarray(buy, float), -np.asarray(sell, float)]) / 1000.0
    a_ub, b_ub = [], []
    for t in range(n):  # 0 <= soc_t <= capacity, soc_t = sum_{s<=t} eta*c_s - d_s/eta
        row = np.zeros(2 * n)
        row[: t + 1] = eta
        row[n : n + t + 1] = -1.0 / eta
        a_ub.append(row)
        b_ub.append(capacity_kwh)
        a_ub.append(-row)
        b_ub.append(0.0)
    a_eq = np.zeros((1, 2 * n))
    a_eq[0, :n] = eta
    a_eq[0, n:] = -1.0 / eta
    res = linprog(
        cost,
        A_ub=np.asarray(a_ub),
        b_ub=b_ub,
        A_eq=a_eq,
        b_eq=[0.0],
        bounds=[(0.0, power_kw)] * (2 * n),
        method="highs",
    )
    if not res.success:
        raise RuntimeError(f"battery LP failed: {res.message}")
    x = np.where(np.abs(res.x) < 1e-9, 0.0, res.x)
    return [float(x[t] - x[n + t]) for t in range(n)]


def plan_cost(plan: Sequence[float], prices: Sequence[float]) -> float:
    """EUR for a plan (kWh per hour, negative = sold) at hourly prices in EUR per MWh."""
    return float(sum(k * p for k, p in zip(plan, prices, strict=True)) / 1000.0)
