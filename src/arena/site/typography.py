"""Dates on the pages: readable for visitors, and never broken over two lines."""

from __future__ import annotations

import re
from datetime import date, datetime

from markupsafe import Markup

_DATE = re.compile(r"(?<![\w\"'=/#.\-])(\d{4}-\d{2}-\d{2})(?![\w\-])")
#: Parts that keep their text as it is, and tags, whose attributes hold dates too.
_KEEP = re.compile(r"<(script|style|pre|textarea)\b.*?</\1", re.IGNORECASE | re.DOTALL)


def short_day(day: str) -> str:
    """`2026-12-29` as `29 Dec`, for the axis of a chart."""
    d = date.fromisoformat(day)
    return f"{d.day} {d:%b}"


def day_html(value: date | str, today: date | None = None) -> Markup:
    """A day for a visitor: `Tue 29 Dec`, with the year when it is not the year of `today`.

    The ISO date stays in the `datetime` attribute; tables and evidence print it as text."""
    d = date.fromisoformat(value) if isinstance(value, str) else value
    d = d.date() if isinstance(d, datetime) else d
    year = "" if today is not None and d.year == today.year else f" {d.year}"
    text = f"{d:%a} {d.day} {d:%b}{year}"
    return Markup(f'<time datetime="{d.isoformat()}" class="nw">{text}</time>')  # noqa: S704


def nowrap_dates(html: str) -> str:
    """Wrap ISO dates in the page body in `<span class="nw">` (text only, never attributes).

    It looks at the few dates of a page, not at each of its tags (T629)."""
    start, end = html.find("<main"), html.find("</main>")
    if start < 0 or end < start:
        return html
    body = html[start:end]
    kept = [m.span() for m in _KEEP.finditer(body)]

    def wrap(m: re.Match[str]) -> str:
        at = m.start()
        in_tag = body.rfind("<", 0, at) > body.rfind(">", 0, at)
        if in_tag or any(a <= at < b for a, b in kept):
            return m[0]
        return f'<span class="nw">{m[0]}</span>'

    return html[:start] + _DATE.sub(wrap, body) + html[end:]
