"""Changes to a finished page: long tables start folded, table cells carry their column name.

There is no contents list any more: every page has a few open sections and the rest in folds
under "Details" (T656)."""

from __future__ import annotations

import re
from html import escape

_TAG = re.compile(r"<[^>]+>")

#: Pages whose long tables start folded (T582): the summary stays in view, the rows one click
#: away. Without JavaScript a `<details>` still opens, so nothing is hidden for good.
FOLD_TABLE_PAGES = (
    "llm.html",
    "stack.html",
    "experiments.html",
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
        before = m.string[: m.start()]
        already = before.count("<details") > before.count("</details>")  # inside a fold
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
