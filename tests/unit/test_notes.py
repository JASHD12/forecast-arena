"""T578: the engineering notes are built, have one diagram each, and type no numbers (I5)."""

from __future__ import annotations

import re
from datetime import UTC, datetime
from pathlib import Path

from arena.clock import FixedClock
from arena.ledger import Ledger
from arena.site.build import build_site
from arena.site.markdown import body_html, inline
from arena.site.pages.notes import NOTES, source

ROOT = Path(__file__).resolve().parents[2]

#: Numbers that belong to the method, not to the data: the 09:30 UTC lock, SHA-256, the Brier
#: of a coin flip, the gaps the power calculation looks for, its power and level.
METHOD = {"09", "30", "256", "0.25", "0.01", "0.02", "80", "5"}


def test_no_number_is_typed_into_a_note() -> None:
    for note in NOTES:
        text = re.sub(r"`[^`]*`|\([^)]*\)|\{[a-z_0-9]+\}", "", source(note.slug))
        numbers = set(re.findall(r"(?<![\w.])\d+(?:[.,]\d+)?", text))
        assert numbers <= METHOD, (note.slug, sorted(numbers - METHOD))


def test_notes_are_short_and_each_has_one_diagram(tmp_path) -> None:
    clock = FixedClock(datetime(2026, 11, 13, tzinfo=UTC))
    res = build_site(Ledger(tmp_path / "l"), tmp_path / "site", clock, ROOT / "site_content",
                     evals_dir=ROOT / "evals" / "results")  # fmt: skip
    index = (res.out_dir / "notes" / "index.html").read_text()
    for note in NOTES:
        page = res.out_dir / "notes" / f"{note.slug}.html"
        assert page.exists(), note.slug
        assert f'href="{note.slug}.html"' in index
        text = page.read_text()
        assert text.count('<svg class="note-flow"') == 1
        assert "{" not in text.split('id="main"')[1].split("<footer")[0].replace("{%", "")
        words = len(
            re.sub(r"<[^>]+>", " ", text.split("<article")[1].split("</article>")[0]).split()
        )
        assert 450 <= words <= 900, (note.slug, words)


def test_markdown_escapes_and_links() -> None:
    assert inline("<b> **x** `y` [a](b.html)") == (
        '&lt;b&gt; <strong>x</strong> <code>y</code> <a href="b.html">a</a>'
    )
    html = body_html("# T\n\n- a\n- b\n\n| h |\n|---|\n| c |")
    assert "<h1>T</h1>" in html and "<li>a</li>" in html and "<td>c</td>" in html
