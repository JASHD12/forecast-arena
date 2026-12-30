"""A table of contents for the long reference pages (no JavaScript needed).

Post-processes a rendered page: finds its `<h2>` headings after the page head, gives each a
unique id (an existing id is kept), and inserts an "On this page" list after the head.
Pages with fewer than `MIN_SECTIONS` headings are left alone."""

from __future__ import annotations

import re
from html import escape

MIN_SECTIONS = 4
MAX_LABEL = 48
_H2 = re.compile(r"<h2(?P<attrs>(?:\s[^>]*)?)>(?P<inner>.*?)</h2>", re.S)
_ID = re.compile(r'\sid="([^"]+)"')
_TAG = re.compile(r"<[^>]+>")
#: Long reference pages whose sections fold on phones (script-driven; open without it).
FOLD_PAGES = ("methods.html", "backtests.html", "experiments.html", "stack.html")
#: Pages that get a table of contents (the long ones).
TOC_PAGES = (
    "methods.html",
    "backtests.html",
    "experiments.html",
    "stack.html",
    "status.html",
    "data.html",
    "findings.html",
    "guide.html",
    "about.html",
    "evals.html",
    "llm.html",
    "llm-engineering.html",
    "aws.html",
    "audit.html",
    "calibration.html",
    "value.html",
    "case-study.html",
)


_SUFFIX = re.compile(r"\s+backtest$", re.I)
_PAREN = re.compile(r"\s*\([^()]*\)$")


def short_label(label: str) -> str:
    """A contents-list label without a trailing "backtest" or a trailing parenthesised id."""
    short = _SUFFIX.sub("", label)
    trimmed = _PAREN.sub("", short)
    label = trimmed if len(trimmed) >= 3 else short
    if len(label) > MAX_LABEL:  # a long heading (a hypothesis sentence) stays whole in the page
        label = label[:MAX_LABEL].rsplit(" ", 1)[0].rstrip(",;:") + "\u2026"
    return label


def _slug(text: str, taken: set[str]) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:40] or "section"
    slug, n = base, 2
    while slug in taken:
        slug, n = f"{base}-{n}", n + 1
    taken.add(slug)
    return slug


def add_toc(html: str) -> str:
    """Return `html` with ids on its h2 headings and a contents list after the page head."""
    end_head, close = html.find("</header>", html.find('<header class="page-head">')), "</header>"
    if end_head < 0 or '<header class="page-head">' not in html:
        start = html.find('<section class="hero')  # pages with a hero instead of a page head
        end_head, close = (html.find("</section>", start), "</section>") if start >= 0 else (-1, "")
    if end_head < 0:
        return html
    head, body = html[: end_head + len(close)], html[end_head + len(close) :]
    taken = set(_ID.findall(html))
    items: list[tuple[str, str]] = []

    def repl(m: re.Match[str]) -> str:
        attrs, inner = m.group("attrs"), m.group("inner")
        label = " ".join(_TAG.sub("", inner).split())
        if not label:
            return m.group(0)
        found = _ID.search(attrs)
        if found:
            slug = found.group(1)
        else:
            slug = _slug(label, taken)
            attrs = f'{attrs} id="{slug}"'
        items.append((slug, label))
        return f"<h2{attrs}>{inner}</h2>"

    new_body = _H2.sub(repl, body)
    if len(items) < MIN_SECTIONS:
        return html
    links = "".join(
        f'<li><a href="#{escape(s)}">{escape(short_label(t))}</a></li>' for s, t in items
    )
    toc = (
        f'\n<nav class="toc" aria-label="On this page"><details open><summary>On this page '
        f"({len(items)} sections)</summary><ol>{links}</ol></details></nav>\n"
    )
    return head + toc + new_body


def mark_fold(html: str) -> str:
    """Flag `<main>` so the phone script folds its sections (without it everything stays open)."""
    return html.replace('<main id="main">', '<main id="main" data-fold>', 1)


#: Pages whose long tables start folded (T582): the summary stays in view, the rows one click
#: away. Without JavaScript a `<details>` still opens, so nothing is hidden for good.
FOLD_TABLE_PAGES = (
    "llm.html",
    "stack.html",
    "experiments.html",
    "data.html",
    "backtests.html",
    "methods.html",
    "status.html",
    "evals.html",
)
#: A table with more body rows than this is folded.
MAX_OPEN_ROWS = 15
_TABLE = re.compile(
    r'<div class="table-scroll"(?P<attrs>[^>]*)>\s*<table.*?</table>\s*</div>', re.S
)
_LABEL = re.compile(r'\saria-label="([^"]*)"')


def fold_tables(html: str, max_rows: int = MAX_OPEN_ROWS) -> str:
    """Wrap every scrolling table with more than `max_rows` body rows in a closed
    `<details>` whose summary names the table and its row count."""

    def fold(m: re.Match[str]) -> str:
        block = m.group(0)
        rows = block.count("<tr") - block.count("<thead")
        already = m.string[: m.start()].endswith("</summary>")
        if rows <= max_rows or already or "<details" in block:
            return block
        found = _LABEL.search(m.group("attrs"))
        name = found.group(1) if found else "the table"
        name = re.sub(r"\s*\(scrolls sideways[^)]*\)", "", name)
        return (
            f'<details class="fold-table"><summary>Show {escape(name, quote=False)} '
            f"({rows} rows)</summary>{block}</details>"
        )

    return _TABLE.sub(fold, html)


_WORDS = re.compile(r'<table class="(?P<cls>[^"]*\bword-table\b[^"]*)">(?P<body>.*?)</table>', re.S)
_HEAD = re.compile(r"<thead.*?</thead>", re.S)
_CELL = re.compile(r"<(?P<tag>t[hdr]|thead|tbody)(?P<attrs>(?:\s[^>]*)?)>")


def label_cells(html: str) -> str:
    """Give every cell of a `word-table` its column name, which a phone shows in front of it
    (T652). The roles keep it a table for screen readers although CSS draws it as blocks."""

    def table(m: re.Match[str]) -> str:
        head = _HEAD.search(m.group("body"))
        names = re.findall(r"<th\b[^>]*>(.*?)</th>", head.group(0), re.S) if head else []
        names = [" ".join(_TAG.sub("", n).split()) for n in names]
        column = -1

        def cell(c: re.Match[str]) -> str:
            nonlocal column
            tag, attrs = c.group("tag"), c.group("attrs")
            if tag in ("thead", "tbody"):
                return f'<{tag}{attrs} role="rowgroup">'
            if tag == "tr":
                column = -1
                return f'<tr{attrs} role="row">'
            column += 1
            if tag == "th":
                role = "rowheader" if 'scope="row"' in attrs else "columnheader"
                return f'<th{attrs} role="{role}">'
            name = f' data-label="{names[column]}"' if column < len(names) and names[column] else ""
            return f'<td{attrs} role="cell"{name}>'

        body = _CELL.sub(cell, m.group("body"))
        return f'<table class="{m.group("cls")}" role="table">{body}</table>'

    return _WORDS.sub(table, html)
