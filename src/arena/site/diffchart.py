"""Two small charts for results: differences around zero with intervals, and plain bars (T653)."""

from __future__ import annotations

import textwrap
from collections.abc import Sequence
from html import escape
from typing import Any

from markupsafe import Markup

from arena.site.qchart import nice_ticks

WIDE = (680, 32, (30, 190, 50, 210))  # width, row height, pad (top, right, bottom, left)
NARROW = (360, 58, (30, 14, 50, 14))  # phones: the label stands above its interval
ZERO = "no difference"


def signed(v: float) -> str:
    """A difference with a real minus sign, three decimals."""
    return f"{v:+.3f}".replace("-", "\u2212")


def reading(low: float, high: float) -> str:
    """What a 95% interval of a Brier difference says, in a word: lower is better."""
    return "better" if high < 0 else "worse" if low > 0 else "none"


def diff_svg(rows: Sequence[dict[str, Any]], uid: str, left_is: str = "better") -> Markup:
    """Each comparison as a dot with its 95% interval on one axis around zero, in a wide layout
    and a phone layout. `rows` have label, diff, lo, hi and n."""
    if not rows:
        return Markup("")
    return Markup(  # noqa: S704
        _one(rows, uid, left_is, *WIDE, narrow=False)
        + _one(rows, uid, left_is, *NARROW, narrow=True)
    )


def _lines(label: str, narrow: bool) -> list[str]:
    """A label on at most three lines (two on a phone, where it has the full width)."""
    width, most = (44, 2) if narrow else (28, 3)
    lines = textwrap.wrap(label, width) or [label]
    if len(lines) > most:
        rest = " ".join(lines[most - 1 :])
        lines = [*lines[: most - 1], textwrap.shorten(rest, width, placeholder="\u2026")]
    return lines


def _one(
    rows: Sequence[dict[str, Any]],
    uid: str,
    left_is: str,
    width: int,
    row_h: int,
    pad: tuple[int, int, int, int],
    *,
    narrow: bool,
) -> str:
    top, right, bottom, left = pad
    row_h += 16 * (max(len(_lines(r["label"], narrow)) for r in rows) - 1)
    w, h = width - left - right, top + bottom + row_h * len(rows)
    ticks = nice_ticks(min(0.0, *(r["lo"] for r in rows)), max(0.0, *(r["hi"] for r in rows)), 5)
    lo, hi = ticks[0], ticks[-1]
    decimals = 3 if ticks[1] - ticks[0] < 0.0099 else 2

    def x(v: float) -> float:
        return left + (v - lo) / (hi - lo) * w

    sfx = f"{uid}-{'n' if narrow else 'w'}"
    p = [
        f'<svg class="forest {"forest-narrow" if narrow else "forest-wide"}" '
        f'viewBox="0 0 {width} {h}" role="img" aria-labelledby="df-t-{sfx} df-d-{sfx}">',
        f'<title id="df-t-{sfx}">Brier differences with 95% intervals</title>',
        f'<desc id="df-d-{sfx}">Each dot is a difference in Brier score, each line its 95% '
        f"interval. Left of zero is {left_is}. An interval that crosses zero shows no "
        "difference. The same numbers are in the table below.</desc>",
    ]
    for t in ticks:
        p.append(
            f'<line class="grid" x1="{x(t):.1f}" x2="{x(t):.1f}" y1="{top - 6}" y2="{h - bottom}"/>'
        )
        anchor = "middle" if 24 < x(t) < width - 24 else "start" if x(t) <= 24 else "end"
        text = "0" if abs(t) < 1e-9 else f"{t:+.{decimals}f}".replace("-", "\u2212")
        p.append(
            f'<text class="tick" x="{x(t):.1f}" y="{h - bottom + 18}" text-anchor="{anchor}">'
            f"{text}</text>"
        )
    p.append(
        f'<line class="zeroline" x1="{x(0):.1f}" x2="{x(0):.1f}" y1="{top - 12}" '
        f'y2="{h - bottom + 4}"/>'
    )
    p.append(
        f'<text class="tick" x="{left}" y="{h - 8}" text-anchor="start">'
        f"\u2190 further left is {left_is}</text>"
    )
    for i, r in enumerate(rows):
        y0 = top + row_h * i
        cy = y0 + (row_h - 18 if narrow else row_h / 2)
        kind = reading(r["lo"], r["hi"])
        span = f"{signed(r['diff'])} ({signed(r['lo'])} to {signed(r['hi'])})"
        lines = _lines(r["label"], narrow)
        first = y0 + 18 if narrow else cy + 4 - 8 * (len(lines) - 1)
        at = f'x="{left}"' if narrow else f'x="{left - 14}" text-anchor="end"'
        for k, line in enumerate(lines):
            p.append(f'<text class="rowlabel" {at} y="{first + 16 * k:.1f}">{escape(line)}</text>')
        if not narrow:
            p.append(f'<text class="tick" x="{left + w + 14}" y="{cy + 4:.1f}">{span}</text>')
        p.append(
            f'<g class="pt diff-{kind}"><title>{escape(r["label"])}: {span}, n = {r["n"]}</title>'
            f'<rect class="hit" x="{left}" y="{cy - 12:.1f}" width="{w}" height="24"/>'
            f'<line class="whisker" x1="{x(r["lo"]):.1f}" x2="{x(r["hi"]):.1f}" '
            f'y1="{cy:.1f}" y2="{cy:.1f}"/>'
            f'<circle class="dot" cx="{x(r["diff"]):.1f}" cy="{cy:.1f}" r="5"/></g>'
        )
    p.append("</svg>")
    return "".join(p)


def bars_svg(rows: Sequence[tuple[str, float, str]], label: str) -> Markup:
    """One bar per row, name above and value beside it: (name, value, value as text)."""
    width, left, right, row, top = 360, 4, 60, 38, 4
    h = top + row * len(rows) + 4
    vmax = max((v for _, v, _ in rows), default=0) or 1.0
    p = [
        f'<svg class="llm-chart bar-chart" viewBox="0 0 {width} {h}" role="img" '
        f'aria-label="{escape(label)}. The same numbers are in the table below.">'
    ]
    for i, (name, v, text) in enumerate(rows):
        y = top + i * row
        bar = max(1.0, (width - left - right) * v / vmax)
        short = textwrap.shorten(name, 60, placeholder="\u2026")
        p.append(f'<text class="lc-name" x="{left}" y="{y + 13}">{escape(short)}</text>')
        p.append(
            f'<rect class="lc-bar" x="{left}" y="{y + 18}" width="{bar:.1f}" height="12" rx="3"/>'
        )
        p.append(
            f'<text class="lc-val" x="{left + bar + 6:.1f}" y="{y + 29}">{escape(text)}</text>'
        )
    p.append("</svg>")
    return Markup("".join(p))  # noqa: S704
