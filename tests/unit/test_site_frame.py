"""T652: the row of section pages, one breadcrumb style, neighbours and phone tables."""

from __future__ import annotations

import re
from datetime import UTC, datetime
from pathlib import Path

from arena.clock import FixedClock
from arena.ledger import Ledger
from arena.site.build import build_site
from arena.site.content import SITE_PAGES
from arena.site.tables import label_cells

ROOT = Path(__file__).resolve().parents[2]


def test_every_page_of_a_section_shows_its_neighbours(tmp_path: Path) -> None:
    clock = FixedClock(datetime(2026, 11, 13, tzinfo=UTC))
    out = build_site(
        Ledger(tmp_path / "l"), tmp_path / "site", clock, ROOT / "site_content",
        evals_dir=ROOT / "evals" / "results",
    ).out_dir  # fmt: skip
    for href, group, *_ in SITE_PAGES:
        page = out / href
        if not page.is_file():
            continue
        text = page.read_text(encoding="utf-8")
        assert 'class="trail"' not in text and text.count('class="crumbs"') <= 1
        row = re.search(r'<nav class="section-row".*?</nav>', text, re.S)
        assert bool(row) == (group not in ("", "index.html")), href
        if row:
            assert row.group(0).count("aria-current") == 1, href
            shown = row.group(0).split("<details")[0]  # "More" names the open page (T659)
            assert shown.count("<li>") <= 6, href
            assert "aria-current" in shown or 'class="row-more here"' in row.group(0), href
            for link in re.findall(r'href="([^"]+)"', row.group(0)):
                assert (page.parent / link).resolve().is_file(), (href, link)
    deep = (out / "lab" / "qlora-r1.html").read_text(encoding="utf-8")
    assert 'class="section-row"' in deep and 'class="crumbs"' in deep and 'class="pager"' in deep


def test_a_word_table_names_its_cells() -> None:
    out = label_cells(
        '<table class="word-table"><thead><tr><th scope="col">Skill</th><th scope="col">Where'
        '</th></tr></thead><tbody><tr><th scope="row">SQL</th><td>in <b>dbt</b></td></tr></tbody>'
        '</table><table class="board"><tbody><tr><td>1</td></tr></tbody></table>'
    )
    assert '<td role="cell" data-label="Where">in <b>dbt</b></td>' in out
    assert '<th scope="row" role="rowheader">SQL</th>' in out
    assert '<table class="board"><tbody><tr><td>1</td>' in out  # other tables are untouched
