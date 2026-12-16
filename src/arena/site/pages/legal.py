"""Privacy, imprint, about and the 404 page (T561)."""

from __future__ import annotations

from pathlib import Path

from arena.site.pages.context import Pages, SiteContext
from arena.site.pages.tools import https_origin


def pages(ctx: SiteContext, tmp: Path) -> Pages:
    """The legal and about pages."""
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
        "about.html": (
            "About",
            {"about": ctx.read_content("about.md"), "legal": ctx.read_content("legal.md")},
        ),
    }
