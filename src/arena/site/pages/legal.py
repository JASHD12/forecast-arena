"""Privacy, imprint, about and the 404 page (T576)."""

from __future__ import annotations

from pathlib import Path

from arena.site.pages.context import Pages, SiteContext
from arena.site.pages.tools import https_origin


def pages(ctx: SiteContext, tmp: Path) -> Pages:
    """The legal pages, and the old address of the About page."""
    return {
        "privacy.html": (
            "Privacy",
            {
                "owner_privacy": ctx.read_content("privacy.md"),
                "ask_api_on": https_origin(ctx.settings.ask_api_url) is not None,
            },
        ),
        "imprint.html": (
            "Imprint",
            {"imprint": ctx.read_content("imprint.md") or ctx.read_content("legal.md")},
        ),
        "404.html": ("Page not found", {"base_href": ctx.settings.site_url.rstrip("/") + "/"}),
        # T657: the case study says what this page said; the old address stays.
        "about.html": (
            "Moved: about the project",
            {
                "template": "moved.html",
                "target": "case-study.html",
                "target_name": "Case study",
            },
        ),
    }
