"""Search and sharing basics (T577): per-page head values, structured data, sitemap, robots.

Structured data is a JSON data block (`application/ld+json`), which a browser never runs,
so it passes the site's content-security policy. It is built only from published facts.
"""

from __future__ import annotations

import json
import urllib.parse
from pathlib import Path

from markupsafe import Markup

from arena.site.content import (
    DEFAULT_DESCRIPTION,
    MAIN_PAGES,
    NAV,
    PAGE_DESCRIPTION,
    PAGE_GROUP,
    ROW_SHOWS_ALL,
    SHORT_NAMES,
    SITE_PAGES,
)

OWNER_NAME = "Jashdeep Singh"  # as on the case study and the recruiter page
STUDENT_PREFIX = "Jashdeep Singh: AI / ML / Data Science Werkstudent portfolio. "
NOT_INDEXED = ("404.html",)


def group_of(page: str) -> str:
    """The menu item a page belongs to (its href), or "" for pages outside the menu."""
    if page in PAGE_GROUP:
        return PAGE_GROUP[page]
    if page.startswith(("recruiters", "for-")):
        return "recruiters.html"
    if page.startswith(("notes/", "lab/")):
        return "guide.html"
    if page.startswith(("forecasters/", "topics/")):
        return "leaderboard.html"
    if page.startswith("questions/"):
        return "index.html"
    return ""


def section_rows(built: set[str]) -> dict[str, dict[str, list[tuple[str, str]]]]:
    """The pages of each menu section as (href, short name), for the row under the header (T652):
    `main` is always visible, `more` opens on a click (T659). One or two pages need no row."""
    rows: dict[str, list[tuple[str, str]]] = {}
    for href, group, name, _ in SITE_PAGES:
        if group and href in built:
            rows.setdefault(group, []).append((href, SHORT_NAMES.get(href, name)))
    out = {}
    for group, row in rows.items():
        if len(row) > 2:
            short = len(row) <= ROW_SHOWS_ALL
            main = [p for p in row if short or p[0] in MAIN_PAGES]
            out[group] = {"main": main, "more": [p for p in row if p not in main]}
    return out


def description(path: str) -> str:
    """The meta description and share text of a page."""
    if path == "recruiters-student.html":
        return STUDENT_PREFIX + DEFAULT_DESCRIPTION
    if path == "recruiters-ml.html":
        return PAGE_DESCRIPTION["recruiters.html"]
    return PAGE_DESCRIPTION.get(path, DEFAULT_DESCRIPTION)


def canonical(site_url: str, path: str) -> str:
    """The public address of a built file (the site root for the home page).

    Some question files carry a literal `%26` in their name, which a browser would read as "&";
    quoting the path once more gives the address that reaches the file (T618)."""
    return site_url + ("" if path == "index.html" else urllib.parse.quote(path, safe="/"))


def _block(data: dict[str, object]) -> Markup:
    text = json.dumps(data, ensure_ascii=False, sort_keys=True)
    return Markup(text.replace("</", "<\\/"))  # a data block cannot be ended early  # noqa: S704


def structured(path: str, site_url: str, repo_url: str, facts: dict[str, str]) -> Markup | None:
    """schema.org data for the home page (the site and its code) and the About-me page."""
    if path == "index.html":
        return _block(
            {
                "@context": "https://schema.org",
                "@graph": [
                    {"@type": "WebSite", "name": "Forecast Arena", "url": site_url},
                    {
                        "@type": "SoftwareSourceCode",
                        "name": "Forecast Arena",
                        "codeRepository": repo_url,
                        "programmingLanguage": "Python",
                        "author": {"@type": "Person", "name": OWNER_NAME},
                    },
                ],
            }
        )
    if path == "recruiters.html":
        same = [repo_url] + ([facts["linkedin"]] if facts.get("linkedin") else [])
        return _block(
            {
                "@context": "https://schema.org",
                "@type": "Person",
                "name": OWNER_NAME,
                "jobTitle": facts.get("role") or "ML / AI engineer",
                "url": site_url + "recruiters.html",
                "sameAs": same,
            }
        )
    return None


def write_sitemap(tmp: Path, site_url: str) -> None:
    """`sitemap.xml` with every built page, and `robots.txt` that points at it."""
    paths = sorted(
        p.relative_to(tmp).as_posix()
        for p in tmp.rglob("*.html")
        if p.relative_to(tmp).as_posix() not in NOT_INDEXED
        and 'name="robots" content="noindex"' not in p.read_text(encoding="utf-8")
    )
    urls = "".join(f"<url><loc>{canonical(site_url, p)}</loc></url>\n" for p in paths)
    (tmp / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + urls + "</urlset>\n",
        encoding="utf-8",
    )
    (tmp / "robots.txt").write_text(
        f"User-agent: *\nAllow: /\nSitemap: {site_url}sitemap.xml\n", encoding="utf-8"
    )


def all_pages(built: set[str]) -> list[tuple[str, list[tuple[str, str, str]]]]:
    """The groups of the "All pages" page: one per menu item, then the rest."""
    labels = [(href, label) for href, label in NAV] + [("", "Also on this site")]
    return [
        (
            label,
            [(h, name, text) for h, g, name, text in SITE_PAGES if g == group and h in built],
        )
        for group, label in labels
    ]
