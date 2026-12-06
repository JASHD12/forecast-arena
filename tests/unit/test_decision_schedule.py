"""The schedulers: optimality against brute force on small cases, edge cases, ties."""

from __future__ import annotations

import itertools

import pytest

from arena.decision.schedule import (
    battery_plan,
    cheapest_block,
    cheapest_hours,
    earliest_hours,
    plan_cost,
)


def test_cheapest_hours_picks_the_cheapest_and_fills_the_last_one_partly() -> None:
    plan = cheapest_hours([30, 10, 20, 5, 40], need_kwh=15, power_kw=10, start=0, end=5)
    assert plan == [0.0, 10.0, 0.0, 5.0, 0.0] or plan == [0.0, 5.0, 0.0, 10.0, 0.0]
    assert sum(plan) == pytest.approx(15)
    assert plan[3] == 10.0 and plan[1] == 5.0  # the cheapest hour gets the full power


def test_cheapest_hours_respects_the_window_and_ties_go_early() -> None:
    plan = cheapest_hours([1, 7, 7, 7, 1], need_kwh=10, power_kw=10, start=1, end=4)
    assert plan == [0.0, 10.0, 0.0, 0.0, 0.0]
    with pytest.raises(ValueError):
        cheapest_hours([1, 2], need_kwh=30, power_kw=10, start=0, end=2)


def test_cheapest_hours_is_optimal_against_brute_force() -> None:
    prices = [12.0, -3.0, 40.0, 8.0, 8.0, 55.0]
    for need in (10.0, 20.0, 30.0):
        best = min(
            plan_cost([float(k) * 10 for k in combo], prices)
            for combo in itertools.product((0, 1), repeat=6)
            if sum(combo) * 10 == need
        )
        got = plan_cost(cheapest_hours(prices, need, 10.0, 0, 6), prices)
        assert got == pytest.approx(best)


def test_earliest_hours_is_the_status_quo() -> None:
    assert earliest_hours(6, 25, 10, 1, 6) == [0.0, 10.0, 10.0, 5.0, 0.0, 0.0]


def test_cheapest_block_is_contiguous_and_ties_go_early() -> None:
    plan = cheapest_block([9, 1, 1, 9, 1, 1, 9], length=2, power_kw=3.0, start=0, end=7)
    assert plan == [0.0, 3.0, 3.0, 0.0, 0.0, 0.0, 0.0]


def test_battery_plan_is_optimal_against_brute_force() -> None:
    prices = [30.0, 10.0, 25.0, 60.0, 5.0, 45.0]
    cap, power, rt = 2.0, 1.0, 0.81
    eta = rt**0.5

    def feasible_value(actions: tuple[int, ...]) -> float | None:
        soc, value = 0.0, 0.0
        for a, p in zip(actions, prices, strict=True):
            if a > 0:  # charge `a` kWh from the grid
                soc += eta * a
                value -= a * p / 1000
            elif a < 0:  # deliver `-a` kWh to the grid
                soc += a / eta
                value += -a * p / 1000
            if soc < -1e-9 or soc > cap + 1e-9:
                return None
        return value if abs(soc) < 1e-9 else None

    # the LP optimum may use fractional energies, so the brute force is only a lower bound
    # on the value; the plan must at least match it and stay feasible
    grid = [v for v in (itertools.product((-1, 0, 1), repeat=6)) if feasible_value(v) is not None]
    brute = max(feasible_value(v) or 0.0 for v in grid)
    plan = battery_plan(prices, prices, cap, power, rt)
    value = -plan_cost(plan, prices)
    assert value >= brute - 1e-9
    soc = 0.0
    for k in plan:
        soc += eta * k if k > 0 else k / eta
        assert -1e-7 <= soc <= cap + 1e-7
        assert abs(k) <= power + 1e-7
    assert soc == pytest.approx(0.0, abs=1e-7)


def test_battery_does_nothing_when_prices_are_flat_or_losses_eat_the_spread() -> None:
    assert battery_plan([50.0] * 8, [50.0] * 8, 5.0, 2.0, 0.9) == [0.0] * 8
    assert battery_plan([50.0, 51.0], [50.0, 51.0], 5.0, 2.0, 0.8) == [0.0, 0.0]


def test_battery_uses_negative_prices() -> None:
    plan = battery_plan([-20.0, 80.0, 70.0], [-20.0, 80.0, 70.0], 2.0, 2.0, 1.0)
    assert plan[0] > 0 and plan[1] < 0
