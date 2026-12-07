"""The one web font is vendored, licensed, small and served from this site (T532)."""

from __future__ import annotations

import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FONT = ROOT / "src/arena/site/static/fonts/source-serif-4-latin-wght-normal.woff2"
CSS = ROOT / "src/arena/site/static/style.css"
SHA256 = "382475f38242c52d42a3e5ff8dc69b5d73f10d0d21e4550b5fe232984688779a"


def test_font_file_is_pinned_licensed_and_small() -> None:
    data = FONT.read_bytes()
    assert hashlib.sha256(data).hexdigest() == SHA256
    assert len(data) < 120_000
    licence = (ROOT / "third_party/licenses/source-serif-4-OFL.txt").read_text()
    assert "SIL Open Font License" in licence
    assert SHA256 in (ROOT / "third_party/fonts.md").read_text()


def test_css_loads_the_font_from_this_site_only() -> None:
    css = CSS.read_text()
    assert 'url("fonts/source-serif-4-latin-wght-normal.woff2")' in css
    assert "font-display: swap" in css
    assert "http" not in css.split("@font-face", 1)[1].split("}", 1)[0]
