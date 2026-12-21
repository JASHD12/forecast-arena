"""The two web fonts are vendored, licensed, small and served from this site (T532, T592)."""

from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
FONTS = ROOT / "src/arena/site/static/fonts"
CSS = ROOT / "src/arena/site/static/style.css"
#: file name -> (family, sha256, licence file)
PINNED = {
    "plus-jakarta-sans-latin-wght-normal.woff2": (
        "Plus Jakarta Sans",
        "153fc85b70298beeb1d61a5f723331649e7f23bb77302a66e61cb3e2fbdb5e79",
        "plus-jakarta-sans-OFL.txt",
    ),
    "dm-sans-latin-wght-normal.woff2": (
        "DM Sans",
        "9fea608a947e67020c33cad9a6fe3d60c54119dfb8cff87768a8117a15ed7543",
        "dm-sans-OFL.txt",
    ),
}


@pytest.mark.parametrize("name", sorted(PINNED))
def test_font_file_is_pinned_licensed_and_small(name: str) -> None:
    _family, sha, licence_file = PINNED[name]
    data = (FONTS / name).read_bytes()
    assert hashlib.sha256(data).hexdigest() == sha
    assert len(data) < 120_000
    licence = (ROOT / "third_party/licenses" / licence_file).read_text()
    assert "SIL Open Font License" in licence
    assert sha in (ROOT / "third_party/fonts.md").read_text()


def test_only_the_pinned_fonts_are_shipped() -> None:
    assert sorted(p.name for p in FONTS.iterdir()) == sorted(PINNED)


@pytest.mark.parametrize("name", sorted(PINNED))
def test_css_loads_each_font_from_this_site_only(name: str) -> None:
    family = PINNED[name][0]
    faces = CSS.read_text().split("@font-face")[1:]
    face = next(f.split("}", 1)[0] for f in faces if f'font-family: "{family}"' in f)
    assert f'url("fonts/{name}")' in face
    assert "font-display: swap" in face
    assert "http" not in face


@pytest.mark.parametrize("name", sorted(PINNED))
def test_each_font_has_a_scaled_stand_in_from_the_device(name: str) -> None:
    """T619: until the real font arrives, a device font of the same width is used (no jump)."""
    family = PINNED[name][0]
    css = CSS.read_text()
    faces = [f.split("}", 1)[0] for f in css.split("@font-face")[1:]]
    stand_ins = [f for f in faces if f'font-family: "{family} Stand-in"' in f]
    assert len(stand_ins) == 2  # regular and bold
    for face in stand_ins:
        assert all(k in face for k in ("size-adjust", "ascent-override", "descent-override"))
        assert 'local("Arial' in face and 'local("Liberation Sans' in face
        assert "url(" not in face
    assert f'"{family}", "{family} Stand-in", var(--system)' in css
