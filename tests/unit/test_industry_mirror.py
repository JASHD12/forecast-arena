"""T525: every mirror row has a dated public source and a number read from a result file."""

from __future__ import annotations

import json
from pathlib import Path

from arena.site.industry import mirror_rows

ROOT = Path(__file__).resolve().parents[2]


def test_rows_have_sources_dated_in_sources_md_and_numbers_from_files() -> None:
    rows = mirror_rows()
    raw = json.loads((ROOT / "site_content" / "industry_mirror.json").read_text())
    assert len(rows) == len(raw) >= 5
    sources = (ROOT / "docs" / "SOURCES.md").read_text()
    for r in rows:
        assert r["url"].startswith("https://") and r["read"] == "2026-12-07"
        assert (
            r["url"].rsplit("/", 2)[-1] in sources
            or r["url"].split("/")[-1] in sources
            or (r["who"].split(":")[0].split(",")[0] in sources)
        )
        assert r["number"] and "{" not in r["number"]
        assert (ROOT / r["code"]).exists()


def test_a_row_without_its_result_file_is_dropped(tmp_path: Path) -> None:
    (tmp_path / "site_content").mkdir()
    (tmp_path / "site_content" / "industry_mirror.json").write_text(
        json.dumps([{"result": {"file": "nope.json", "metric": "a", "field": "b", "text": "{v}"}}])
    )
    assert mirror_rows(tmp_path) == []
