"""Month-to-date AWS cost per service from Cost Explorer, as a committed result file (T493).

Read-only and informational (I5): the figures on the site's AWS page come from this file by code.
One Cost Explorer request per run; check the current per-request price before running it often.
"""

from __future__ import annotations

from datetime import date
from typing import Any


def month_window(today: date) -> tuple[str, str]:
    """`[first of the month, today + 1)` as ISO dates (Cost Explorer's end date is exclusive)."""
    first = today.replace(day=1)
    end = date.fromordinal(today.toordinal() + 1)
    return first.isoformat(), end.isoformat()


def fetch(client: Any, today: date) -> dict[str, Any]:
    """One `get_cost_and_usage` call grouped by service; returns the raw response."""
    start, end = month_window(today)
    resp: dict[str, Any] = client.get_cost_and_usage(
        TimePeriod={"Start": start, "End": end},
        Granularity="MONTHLY",
        Metrics=["UnblendedCost"],
        GroupBy=[{"Type": "DIMENSION", "Key": "SERVICE"}],
    )
    return resp


def summarise(resp: dict[str, Any], today: date, cap_usd: float) -> dict[str, Any]:
    """Cost per service (US$, 4 decimals, largest first), the total and its share of the cap."""
    per: dict[str, float] = {}
    for period in resp.get("ResultsByTime", []):
        for g in period.get("Groups", []):
            amount = float(g["Metrics"]["UnblendedCost"]["Amount"])
            per[g["Keys"][0]] = per.get(g["Keys"][0], 0.0) + amount
    total = sum(per.values())
    return {
        "kind": "aws-cost",
        "month": today.strftime("%Y-%m"),
        "as_of": today.isoformat(),
        "cap_usd": cap_usd,
        "total_usd": round(total, 4) + 0.0,  # + 0.0 turns -0.0 into 0.0
        "share_of_cap": round(total / cap_usd, 4) + 0.0 if cap_usd else None,
        "services": [
            {"service": k, "usd": round(v, 4) + 0.0}
            for k, v in sorted(per.items(), key=lambda kv: -kv[1])
        ],
        "note": "Unblended cost from Cost Explorer; month to date; not a bill.",
    }
