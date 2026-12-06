"""Scheduling functions used by the decision study.

`cheapest_hours` is the owner's hand-written piece (see `docs/owner/defend.md`, exercise O2);
until it is replaced here it is the reference implementation, and the same tests run against it.
"""

from __future__ import annotations

from arena.decision.schedule_reference import (
    battery_plan,
    cheapest_block,
    cheapest_hours,
    earliest_hours,
    plan_cost,
)

__all__ = ["battery_plan", "cheapest_block", "cheapest_hours", "earliest_hours", "plan_cost"]
