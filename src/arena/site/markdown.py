"""A small Markdown subset to HTML (T578; promoted from `scripts/tech_report.py`).

Headings, paragraphs, bullet lists, pipe tables, fenced code, **bold**, *italics*, `code`
and [links](url). Text is escaped first, so a note or report cannot inject markup.
"""

from __future__ import annotations

import html
import re


def inline(text: str) -> str:
    """Escape, then turn **bold**, `code`, [links](url) and *italics* into HTML."""
    t = html.escape(text, quote=False)
    t = re.sub(r"`([^`]+)`", r"<code>\1</code>", t)
    t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", r'<a href="\2">\1</a>', t)
    return re.sub(r"(?<![*\w])\*([^*]+)\*(?![*\w])", r"<em>\1</em>", t)


def body_html(md_text: str, table_attrs: str = "") -> str:
    """The HTML of the blocks in `md_text` (no page around it)."""
    body = []
    for raw in re.split(r"\n\s*\n", md_text.strip()):
        block = raw.strip()
        if block.startswith("```"):
            code = "\n".join(block.splitlines()[1:-1])
            body.append(f"<pre>{html.escape(code)}</pre>")
        elif block.startswith("#"):
            level = len(block) - len(block.lstrip("#"))
            body.append(f"<h{level}>{inline(block.lstrip('#').strip())}</h{level}>")
        elif block.startswith("|"):
            rows = [r for r in block.splitlines() if not set(r) <= set("|- ")]
            cells = [[inline(c.strip()) for c in r.strip("|").split("|")] for r in rows]
            head = "".join(f"<th>{c}</th>" for c in cells[0])
            rest = "".join(
                "<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in cells[1:]
            )
            body.append(f"<table{table_attrs}><tr>{head}</tr>{rest}</table>")
        elif block.startswith("- "):
            items = re.split(r"\n(?=- )", block)
            lis = "".join(f"<li>{inline(' '.join(i[2:].split()))}</li>" for i in items)
            body.append(f"<ul>{lis}</ul>")
        else:
            body.append(f"<p>{inline(' '.join(block.split()))}</p>")
    return "\n".join(body)
