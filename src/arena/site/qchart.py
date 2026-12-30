"""The data chart on a question page (T131): the series the forecasters saw at forecast
time (from the morning snapshot), the question's threshold, and the observed value.

Only data from the as-of context is plotted, plus the published observed value once the
question is resolved, so the chart shows exactly what was known and what happened.
"""

from __future__ import annotations

import html
import math
from itertools import pairwise

from markupsafe import Markup

from arena.domains.chart_data import ChartData, chart_data  # noqa: F401 (re-exported)
from arena.site.typography import short_day

W, H = 640, 240
PAD = (14, 16, 30, 54)  # top, right, bottom, left
SMALL = (260, 108, (10, 20, 26, 50))  # the home card: one drawing for both widths
NARROW = (300, 240, (14, 20, 28, 40))  # phones: text in viewBox units stays readable


def _fmt(v: float) -> str:
    a = abs(v)
    if a == 0:
        return "0"
    if a >= 1000:
        return f"{v:,.0f}"
    if a >= 10:
        return f"{v:.1f}".removesuffix(".0")
    if a >= 1:
        return f"{v:.2f}"
    return f"{v:.4f}"


def nice_ticks(lo: float, hi: float, count: int) -> list[float]:
    """About `count` round values (steps of 1, 2 or 5 times a power of ten) around `lo` to `hi`.

    They start at or below `lo` and end at or above `hi`, and stay at zero or above when no
    value is below zero."""
    if hi == lo:
        pad = abs(lo) * 0.1 or 1.0
        lo, hi = (max(0.0, lo - pad) if lo >= 0 else lo - pad), hi + pad
    raw = (hi - lo) / max(1, count - 1)
    size = 10.0 ** math.floor(math.log10(raw))
    step = next(m * size for m in (1, 2, 5, 10) if m * size >= raw * 0.999)
    first, last = math.floor(lo / step + 1e-9), math.ceil(hi / step - 1e-9)
    return [k * step for k in range(first, last + 1)]


def _tick(v: float, step: float) -> str:
    decimals = max(0, -math.floor(math.log10(step) + 1e-9))
    return f"{v + 0.0:,.{decimals}f}"


def series_svg(cd: ChartData) -> Markup:
    """The line chart in a laptop layout and a phone layout (CSS shows one of them)."""
    wide = _series_one(cd, W, H, PAD, "wide")
    return Markup(f"{wide}{_series_one(cd, *NARROW, 'narrow')}") if wide else Markup("")  # noqa: S704


def chart_key(cd: ChartData) -> Markup:
    """The names of the lines, where a chart has more than one."""
    if len(cd.series) < 2:
        return Markup("")
    names = [html.escape(name[:1].upper() + name[1:]) for name, _ in cd.series]
    items = "".join(
        f'<li><span class="dot-key s-{i}" aria-hidden="true"></span>{name}</li>'
        for i, name in enumerate(names, 1)
    )
    return Markup(f'<ul class="legend">{items}</ul>')  # noqa: S704 - names are escaped above


def small_svg(cd: ChartData) -> Markup:
    """The compact drawing of the home card."""
    return _series_one(cd, *SMALL, "small", ticks=3)


def _description(cd: ChartData, sfx: str) -> str:
    parts = [f"{cd.title} in {cd.unit} as known at forecast time"]
    parts += [", with the threshold"] if cd.reference else []
    parts += [" and the observed value"] if cd.observed is not None else []
    parts += ["."] if sfx == "small" else [". The values are also in the table below."]
    return "".join(parts)


def _label_spot(
    lines: list[list[tuple[float, float]]],
    ref_y: float,
    plot: tuple[float, float, float, float],
    chars: int,
) -> tuple[float, float]:
    """Where the threshold label crosses the lines least: above or below, left, middle or right."""
    left, right, top, bottom = plot
    wide = 6.2 * chars
    drawn = [
        (x0 + (x1 - x0) * k / 10, y0 + (y1 - y0) * k / 10)
        for line in lines
        for (x0, y0), (x1, y1) in pairwise(line)
        for k in range(11)
    ]
    spots = [
        (x, y)
        for y in (ref_y - 6, ref_y + 14)
        for x in (left + 6, (left + right - wide) / 2, right - wide - 6)
        if y - 10 >= top - 6 and y <= bottom
    ] or [(left + 6, ref_y - 6)]

    def crossed(spot: tuple[float, float]) -> int:
        x, y = spot
        return sum(x - 4 <= px <= x + wide + 4 and y - 13 <= py <= y + 5 for px, py in drawn)

    return min(spots, key=crossed)


def _series_one(  # noqa: C901
    cd: ChartData, W: int, H: int, PAD: tuple[int, int, int, int], sfx: str, ticks: int = 5
) -> Markup:
    """A small line chart; days on x (target day last when observed), values on y."""
    days = sorted({d for _, pts in cd.series for d, _ in pts})
    if cd.observed is not None and cd.target_day not in days:
        days.append(cd.target_day)
    vals = [v for _, pts in cd.series for _, v in pts]
    vals += [x for x in (cd.reference[0] if cd.reference else None, cd.observed) if x is not None]
    if not days or not vals:
        return Markup("")
    marks = nice_ticks(min(vals), max(vals), ticks)
    lo, hi = marks[0], marks[-1]
    top, right, bottom, left = PAD
    names = [_tick(v, marks[1] - marks[0]) for v in marks]
    left = max(left, math.ceil(6.6 * max(map(len, names))) + 8)  # the longest number fits
    w, h = W - left - right, H - top - bottom
    n = max(1, len(days) - 1)
    ix = {d: i for i, d in enumerate(days)}

    def x(d: str) -> float:
        return left + ix[d] / n * w

    def y(v: float) -> float:
        return top + h - (v - lo) / (hi - lo) * h

    e = html.escape
    p = [
        f'<svg class="qchart qchart-{sfx}" viewBox="0 0 {W} {H}" role="img" '
        f'aria-labelledby="qc{cd.uid}-t-{sfx} qc{cd.uid}-d-{sfx}">',
        f'<title id="qc{cd.uid}-t-{sfx}">{e(cd.title)}</title>',
        f'<desc id="qc{cd.uid}-d-{sfx}">{e(_description(cd, sfx))}</desc>',
    ]
    for v, name in zip(marks, names, strict=True):
        p.append(
            f'<line class="grid" x1="{left}" x2="{left + w}" y1="{y(v):.1f}" y2="{y(v):.1f}"/>'
        )
        p.append(
            f'<text class="tick" x="{left - 6}" y="{y(v) + 4:.1f}" text-anchor="end">'
            f"{e(name)}</text>"
        )
    for d, anchor in ((days[0], "start"), (days[-1], "end")):
        p.append(
            f'<text class="tick" x="{x(d):.1f}" y="{H - 8}" text-anchor="{anchor}">'
            f"{e(short_day(d))}</text>"
        )
    if cd.reference:
        ry = y(cd.reference[0])
        p.append(
            f'<line class="ref-line" x1="{left}" x2="{left + w}" y1="{ry:.1f}" y2="{ry:.1f}"/>'
        )
    for i, (name, pts) in enumerate(cd.series):
        if not pts:
            continue
        path = " ".join(
            f"{'M' if j == 0 else 'L'}{x(d):.1f},{y(v):.1f}" for j, (d, v) in enumerate(pts)
        )
        p.append(f'<path class="qline s-{i + 1}" d="{path}"><title>{e(name)}</title></path>')
        for d, v in pts:
            p.append(
                f'<circle class="qdot s-{i + 1}" cx="{x(d):.1f}" cy="{y(v):.1f}" r="2.5">'
                f"<title>{e(d)}: {e(_fmt(v))}</title></circle>"
            )
    if cd.reference:  # last, so that its halo covers the line where the two must cross
        text = f"{cd.reference[1]} {_fmt(cd.reference[0])}"
        lines = [[(x(d), y(v)) for d, v in pts] for _, pts in cd.series]
        lx, ly = _label_spot(lines, y(cd.reference[0]), (left, left + w, top, top + h), len(text))
        p.append(f'<text class="tick ref-label" x="{lx:.1f}" y="{ly:.1f}">{e(text)}</text>')
    if cd.observed is not None:
        ox, oy = x(cd.target_day), y(cd.observed)
        label = f"observed on {e(cd.target_day)}: {e(_fmt(cd.observed))}"
        p.append(
            f'<circle class="qobs" cx="{ox:.1f}" cy="{oy:.1f}" r="5">'
            f"<title>{label}</title></circle>"
        )
    p.append("</svg>")
    return Markup("".join(p))  # noqa: S704
