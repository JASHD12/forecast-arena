"""What a question's chart shows: the plottable series from its as-of context (T560).

Moved from `site/qchart.py` so that `arena.vision` (used by live forecasters) does not import
the site. Drawing stays in `site/qchart.py`.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any

from arena.models import Question


@dataclass
class ChartData:
    """What to draw."""

    title: str
    unit: str
    series: list[tuple[str, list[tuple[str, float]]]] = field(default_factory=list)
    reference: tuple[float, str] | None = None
    observed: float | None = None
    target_day: str = ""
    #: Prefix of the element ids, so several charts can share one page without duplicate ids.
    uid: str = ""


def _points(rows: Sequence[dict[str, Any]], key: str, value: str) -> list[tuple[str, float]]:
    out = []
    for r in rows:
        v = r.get(value)
        if isinstance(v, int | float) and math.isfinite(v):
            out.append((str(r[key]), float(v)))
    return out


def _weather_var(template: str) -> str:
    if "gust" in template:
        return "gust_max"
    if "tmin" in template or "frost" in template:
        return "tmin"
    if "wet" in template or "rain" in template or "precip" in template:
        return "precip"
    return "tmax"


def chart_data(q: Question, ctx: dict[str, Any], observed: float | None) -> ChartData | None:
    """The chart for a question, or None when its context has no plottable series."""
    td = q.target_date.isoformat()
    thr = q.params.get("reference_mean") if q.template == "up_vs_today" else q.threshold
    ref = None if thr is None else (float(thr), "threshold")
    if q.domain == "power":
        stat = str(q.params.get("stat", "mean"))
        pts = _points(ctx.get("daily", []), "day", stat)
        return ChartData(f"Daily {stat} price", q.unit, [(stat, pts)], ref, observed, td)
    if q.domain == "weather":
        var = _weather_var(q.template)
        if "city_a" in ctx:
            series = []
            for k in ("city_a", "city_b"):
                rows = ctx[k].get("observed_daily", [])
                series.append((str(q.params.get(k, k)), _points(rows, "day", var)))
            return ChartData(f"Observed {var}", q.unit, series, None, None, td)
        pts = _points(ctx.get("observed_daily", []), "day", var)
        return ChartData(
            f"Observed {var} at {ctx.get('station', q.entity)}",
            q.unit,
            [(var, pts)],
            ref,
            observed,
            td,
        )
    if q.domain == "attention":
        pts = _points(ctx.get("daily_views", []), "day", "views")
        return ChartData("Daily page views", "views", [("views", pts)], ref, observed, td)
    if q.domain == "markets":  # the question is about a change, so no level threshold
        pts = _points(ctx.get("fixings", []), "day", "rate")
        return ChartData(f"ECB reference rate {q.entity}", "rate", [("rate", pts)], None, None, td)
    if q.domain == "crypto":
        pts = _points(ctx.get("daily_usd_00utc", []), "day", "price")
        return ChartData("Daily price at 00:00 UTC", "USD", [("price", pts)], None, None, td)
    return None
