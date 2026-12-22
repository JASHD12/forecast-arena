"""T628: one stylesheet, and no class in it that nothing on the site writes."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SITE = ROOT / "src" / "arena" / "site"

#: Classes whose last part is filled in when a page is built or by a script.
BUILT = re.compile(
    r"(chip-(power|weather|attention|markets|crypto)|s-(\d+|ref)|podium-[123]|hyp-[a-z-]+"
    r"|hm-[br][123]|m-(fc|orc|yest)|(audit|forest|qchart)-(narrow|wide)|(me|note)-flow)"
)
#: Where the templates, the Python code and the scripts name classes.
WRITTEN = (
    r'class=\\?"((?:\{\{.*?\}\}|\{%.*?%\}|[^"])*)"',
    r"class='([^']*)'",
    r"className\s*=\s*([^;]*);",
    r"classList\.\w+\(([^)]*)\)",
    r"\bel\(\s*'\w+',\s*'([^']*)'",
    r"'?class'?:\s*([^,}]*)",
    r"cls\w*\s*=\s*([^\n]*)",
)


def _css_classes(css: str) -> set[str]:
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.DOTALL)
    css = re.sub(r'url\([^)]*\)|"[^"]*"', "", css)
    selectors = re.findall(r"(?:^|[{};])([^{};@]+)(?=\{)", css)
    return {c for s in selectors for c in re.findall(r"\.([A-Za-z][\w-]*)", s)}


def _written_classes() -> set[str]:
    files = [f for ext in ("*.html", "*.py") for f in SITE.rglob(ext)]
    files += [*(ROOT / "site_ts").glob("*.ts"), *(ROOT / "site_content").rglob("*.md")]
    words: set[str] = set()
    for f in files:
        text = f.read_text(encoding="utf-8")
        for pattern in WRITTEN:
            for found in re.findall(pattern, text, flags=re.DOTALL):
                words |= set(re.findall(r"[A-Za-z][\w-]*", found))
    return words


def test_there_is_one_stylesheet() -> None:
    assert [p.name for p in (SITE / "static").glob("*.css")] == ["style.css"]
    base = (SITE / "templates" / "base.html").read_text(encoding="utf-8")
    assert base.count('rel="stylesheet"') == 1


def test_every_class_in_the_stylesheet_is_written_somewhere() -> None:
    css = _css_classes((SITE / "static" / "style.css").read_text(encoding="utf-8"))
    assert len(css) > 300  # the reader found the rules
    unused = sorted(c for c in css - _written_classes() if not BUILT.fullmatch(c))
    assert unused == [], "remove these rules from style.css, or name the class in BUILT"


def test_a_leftover_class_is_found() -> None:
    css = "@media (min-width: 1px) { .card, .left-over:hover { color: red; } } /* .gone {} */"
    assert _css_classes(css) - _written_classes() == {"left-over"}
