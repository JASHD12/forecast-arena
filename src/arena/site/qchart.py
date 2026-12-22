"""The data chart on a question page (T131): the series the forecasters saw at forecast
time (from the morning snapshot), the question's threshold, and the observed value.

Only data from the as-of context is plotted, plus the published observed value once the
question is resolved, so the chart shows exactly what was known and what happened.
"""

from __future__ import annotations

import html

from markupsafe import Markup

from arena.domains.chart_data import ChartData, chart_data  # noqa: F401 (re-exported)

W, H = 640, 240
PAD = (14, 16, 30, 54)  # top, right, bottom, left
SMALL = (260, 108, (10, 18, 26, 42))  # the home card: one drawing for both widths
NARROW = (300, 240, (14, 20, 28, 40))  # phones: text in viewBox units stays readable


def _fmt(v: float) -> str:
    a = abs(v)
    if a >= 1000:
        return f"{v:,.0f}"
    if a >= 10:
        return f"{v:.0f}"
    if a >= 1:
        return f"{v:.2f}"
    return f"{v:.4f}"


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
    lo, hi = min(vals), max(vals)
    if hi == lo:
        lo, hi = lo - 1, hi + 1
    pad = (hi - lo) * 0.08
    lo, hi = lo - pad, hi + pad
    top, right, bottom, left = PAD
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
    for k in range(ticks):
        v = lo + (hi - lo) * k / (ticks - 1)
        p.append(
            f'<line class="grid" x1="{left}" x2="{left + w}" y1="{y(v):.1f}" y2="{y(v):.1f}"/>'
        )
        p.append(
            f'<text class="tick" x="{left - 6}" y="{y(v) + 4:.1f}" text-anchor="end">'
            f"{e(_fmt(v))}</text>"
        )
    for d in (days[0], days[-1]):
        p.append(
            f'<text class="tick" x="{x(d):.1f}" y="{H - 8}" text-anchor="middle">{e(d[5:])}</text>'
        )
    if cd.reference:
        ry = y(cd.reference[0])
        p.append(
            f'<line class="ref-line" x1="{left}" x2="{left + w}" y1="{ry:.1f}" y2="{ry:.1f}"/>'
        )
        label = f"{e(cd.reference[1])} {e(_fmt(cd.reference[0]))}"
        p.append(
            f'<text class="tick ref-label" x="{left + 6}" y="{ry - 5:.1f}" '
            f'text-anchor="start">{label}</text>'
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
    if cd.observed is not None:
        ox, oy = x(cd.target_day), y(cd.observed)
        label = f"observed on {e(cd.target_day)}: {e(_fmt(cd.observed))}"
        p.append(
            f'<circle class="qobs" cx="{ox:.1f}" cy="{oy:.1f}" r="5">'
            f"<title>{label}</title></circle>"
        )
    p.append("</svg>")
    return Markup("".join(p))  # noqa: S704
