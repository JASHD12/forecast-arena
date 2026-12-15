"""Deterministic PNG charts from a question's as-of context (T411).

`render_charts(q, ctx)` returns the chart a vision forecaster is shown: the same series the
site plots (`arena.site.qchart.chart_data`), the question's threshold as a dashed line, and a
mark at the last day of data ("as of"). It never plots the answer or any day after the as-of
time. The drawing uses Pillow's `ImageDraw` with the built-in font and no randomness, so the
same context gives the same bytes; the renderer version (below) is part of every forecaster's
version string, and a change to the drawing needs a new `RENDERER_REV` (I8).
"""

from __future__ import annotations

import io
import math
from dataclasses import dataclass
from typing import Any

import PIL
from PIL import Image, ImageDraw, ImageFont

from arena.domains.chart_data import ChartData, chart_data
from arena.llm.client import ImageBlock
from arena.models import Question

#: Bump when the drawing changes (a new forecaster version, never a silent change).
RENDERER_REV = "chart-r1"
WIDTH, HEIGHT = 800, 450
MAX_CHARTS = 2
MAX_PNG_BYTES = 200_000

_BG = (255, 255, 255)
_INK = (33, 37, 41)
_GRID = (222, 226, 230)
_COLORS = [(31, 78, 121), (192, 80, 0)]
_REF = (170, 30, 30)
_MARGIN = (46, 24, 54, 78)  # top, right, bottom, left


def renderer_version() -> str:
    """The drawing revision plus the Pillow version (both change the bytes)."""
    return f"{RENDERER_REV}-pillow{PIL.__version__}"


@dataclass(frozen=True)
class ChartImage:
    """One rendered chart."""

    block: ImageBlock
    title: str
    last_day: str  # the last day of data drawn (never after the as-of date)

    def meta(self) -> dict[str, Any]:
        """What a forecast records about the image (no bytes)."""
        return {**self.block.meta(), "renderer": renderer_version()}


def _nice(v: float) -> str:
    a = abs(v)
    if a >= 1000:
        return f"{v:,.0f}"
    if a >= 10:
        return f"{v:.0f}"
    if a >= 1:
        return f"{v:.2f}"
    return f"{v:.4f}"


def _dashed(
    d: ImageDraw.ImageDraw,
    p0: tuple[float, float],
    p1: tuple[float, float],
    fill: tuple[int, int, int],
) -> None:
    length = math.dist(p0, p1)
    n = max(1, int(length // 10))
    for i in range(n):
        a = i / n
        b = (i + 0.55) / n
        d.line(
            [
                (p0[0] + (p1[0] - p0[0]) * a, p0[1] + (p1[1] - p0[1]) * a),
                (p0[0] + (p1[0] - p0[0]) * b, p0[1] + (p1[1] - p0[1]) * b),
            ],
            fill=fill,
            width=2,
        )


def _draw(cd: ChartData, subtitle: str) -> tuple[bytes, str] | None:
    days = sorted({d for _, pts in cd.series for d, _ in pts})
    vals = [v for _, pts in cd.series for _, v in pts]
    if cd.reference:
        vals.append(cd.reference[0])
    if len(days) < 2 or not vals:
        return None
    lo, hi = min(vals), max(vals)
    if hi == lo:
        lo, hi = lo - 1, hi + 1
    pad = (hi - lo) * 0.08
    lo, hi = lo - pad, hi + pad
    top, right, bottom, left = _MARGIN
    w, h = WIDTH - left - right, HEIGHT - top - bottom
    img = Image.new("RGB", (WIDTH, HEIGHT), _BG)
    d = ImageDraw.Draw(img)
    font = ImageFont.load_default()
    ix = {day: i for i, day in enumerate(days)}
    n = len(days) - 1

    def x(day: str) -> float:
        return left + ix[day] / n * w

    def y(v: float) -> float:
        return top + h - (v - lo) / (hi - lo) * h

    d.text((left, 8), f"{cd.title} ({cd.unit})", fill=_INK, font=font)
    d.text((left, 24), subtitle, fill=_INK, font=font)
    for k in range(5):
        v = lo + (hi - lo) * k / 4
        d.line([(left, y(v)), (left + w, y(v))], fill=_GRID, width=1)
        d.text((4, y(v) - 5), _nice(v), fill=_INK, font=font)
    d.line([(left, top), (left, top + h), (left + w, top + h)], fill=_INK, width=2)
    for day in (days[0], days[len(days) // 2], days[-1]):
        tw = d.textlength(day, font=font)
        tx = min(max(x(day) - tw / 2, 2), WIDTH - tw - 2)
        d.text((tx, top + h + 8), day, fill=_INK, font=font)
    if cd.reference:
        ry = y(cd.reference[0])
        _dashed(d, (left, ry), (left + w, ry), _REF)
        d.text(
            (left + 6, ry - 14), f"{cd.reference[1]} {_nice(cd.reference[0])}", fill=_REF, font=font
        )
    for si, (name, pts) in enumerate(cd.series):
        color = _COLORS[si % len(_COLORS)]
        xy = [(x(day), y(v)) for day, v in pts if day in ix]
        if len(xy) > 1:
            d.line(xy, fill=color, width=3)
        for px, py in xy:
            d.ellipse([px - 3, py - 3, px + 3, py + 3], fill=color)
        d.text((left + 8 + 150 * si, HEIGHT - 20), f"-- {name}", fill=color, font=font)
    last = days[-1]
    _dashed(d, (x(last), top), (x(last), top + h), _INK)
    d.text((x(last) - 80, top + 4), f"as of {last}", fill=_INK, font=font)
    buf = io.BytesIO()
    img.save(buf, "PNG", optimize=False, compress_level=6)
    return buf.getvalue(), last


def render_charts(
    q: Question, ctx: dict[str, Any], last_days: int | None = None
) -> tuple[ChartImage, ...]:
    """The charts for a question from its as-of context (at most `MAX_CHARTS`), or none.

    `last_days` keeps only the most recent days of each series (the `get_chart` tool)."""
    cd = chart_data(q, ctx, None)
    if cd is None:
        return ()
    if last_days is not None:
        cd.series = [(name, pts[-max(2, last_days) :]) for name, pts in cd.series]
    subtitle = f"{q.domain}: {q.entity}; the question is about {q.target_date.isoformat()}"
    drawn = _draw(cd, subtitle)
    if drawn is None:
        return ()
    png, last = drawn
    if len(png) > MAX_PNG_BYTES:
        raise ValueError(f"chart PNG of {len(png)} bytes exceeds {MAX_PNG_BYTES}")
    return (ChartImage(ImageBlock.from_png(png), cd.title, last),)[:MAX_CHARTS]
