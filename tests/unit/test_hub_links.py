"""T567: the site links the Hugging Face repositories only when switched on, as plain links."""

from __future__ import annotations

import re
from datetime import UTC, datetime
from pathlib import Path

import pytest

from arena.clock import FixedClock
from arena.hub.links import hub_links, site_namespace
from arena.hub.models import load_manifest
from arena.ledger import Ledger
from arena.site.build import build_site

ROOT = Path(__file__).resolve().parents[2]
CLOCK = FixedClock(datetime(2026, 11, 13, tzinfo=UTC))
REPO_LINK = re.compile(r"huggingface\.co/(?:spaces/|datasets/)?Jash700/")


def _site(tmp_path: Path, ns: str | None) -> dict[str, str]:
    res = build_site(
        Ledger(tmp_path / "l"), tmp_path / "site", CLOCK, ROOT / "site_content", hf_namespace=ns
    )
    return {p.name: p.read_text() for p in res.out_dir.rglob("*.html")}


def test_links_follow_the_manifest() -> None:
    links = hub_links("Jash700")
    urls = [link.url for link in links]
    assert urls[:2] == [
        "https://huggingface.co/spaces/Jash700/forecast-arena",
        "https://huggingface.co/datasets/Jash700/forecast-arena",
    ]
    names = [str(e["name"]) for e in load_manifest()["repos"]]
    assert len(links) == 2 + len(names)
    assert all(any(u.endswith("/" + n) for u in urls) for n in names)


@pytest.mark.parametrize(
    ("namespace", "on", "expected"),
    [("Jash700", True, "Jash700"), ("Jash700", False, None), (None, True, None)],
)
def test_the_site_links_only_when_switched_on(
    namespace: str | None, on: bool, expected: str | None
) -> None:
    assert site_namespace(namespace, on) == expected


def test_off_no_page_links_the_hub(tmp_path: Path) -> None:
    pages = _site(tmp_path, None)
    assert not [name for name, html in pages.items() if REPO_LINK.search(html)]
    assert 'id="hugging-face"' in pages["stack.html"]  # the section text stays, without links


def test_on_plain_links_on_stack_data_and_privacy(tmp_path: Path) -> None:
    pages = _site(tmp_path, "Jash700")
    for link in hub_links("Jash700"):
        assert f'href="{link.url}"' in pages["stack.html"]
    assert 'href="https://huggingface.co/datasets/Jash700/forecast-arena"' in pages["data.html"]
    assert "<h2>Hugging Face</h2>" in pages["privacy.html"]
    for name, html in pages.items():  # links only: nothing is loaded from the Hub
        for tag in re.findall(r"<(?:script|img|iframe|link|source|embed)\b[^>]*>", html):
            assert "huggingface.co" not in tag, (name, tag)
