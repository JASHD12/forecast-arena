"""Small typographic post-processing of built pages: dates never break at their hyphens."""

from __future__ import annotations

import re

_DATE = re.compile(r"(?<![\w\"'=/#.\-])(\d{4}-\d{2}-\d{2})(?![\w\-])")
#: Parts that keep their text as it is, and tags, whose attributes hold dates too.
_KEEP = re.compile(r"<(script|style|pre|textarea)\b.*?</\1", re.IGNORECASE | re.DOTALL)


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
