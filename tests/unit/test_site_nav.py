"""T185: one-row header: primary links plus a "More" disclosure; rehearsal as a pill."""

from datetime import UTC, datetime
from pathlib import Path

from arena.clock import FixedClock
from arena.ledger import Ledger
from arena.site.build import build_site
from arena.site.content import NAV, SITE_PAGES

ROOT = Path(__file__).resolve().parents[2]


def test_five_menu_items_and_every_page_on_all_pages(tmp_path) -> None:
    """T577: five menu items; every built top-level page is linked from "All pages"."""
    clock = FixedClock(datetime(2026, 11, 13, tzinfo=UTC))
    res = build_site(Ledger(tmp_path / "l"), tmp_path / "site", clock, ROOT / "site_content")
    assert [h for h, _ in NAV] == [
        "index.html",
        "leaderboard.html",
        "guide.html",
        "play.html",
        "recruiters.html",
    ]
    hrefs = [h for h, *_ in SITE_PAGES]
    assert len(hrefs) == len(set(hrefs))
    listing = (res.out_dir / "pages.html").read_text()
    stubs = {
        "about.html",
        "recruiters-ml.html",
        "recruiters-student.html",
        "404.html",
        "pages.html",
    }
    for page in sorted(res.out_dir.glob("*.html")):
        if page.name not in stubs:
            assert f'href="{page.name}"' in listing, page.name
    for h in ("backtests.html", "experiments.html", "evals.html", "llm.html", "data.html"):
        assert f'href="{h}"' in listing  # the strongest pages are one click from every page
    home = (res.out_dir / "index.html").read_text()
    assert 'href="pages.html"' in home and 'class="phase-pill"' in home
    assert 'class="nav-more"' not in home and 'class="banner"' not in home
    board = (res.out_dir / "leaderboard.html").read_text()
    assert "Rehearsal phase." in board  # the full sentence where it matters
    methods = (res.out_dir / "methods.html").read_text()
    assert 'id="official-start"' in methods
    # a page inside a group marks its menu item
    exp = (res.out_dir / "experiments.html").read_text()
    assert 'href="leaderboard.html" aria-current="true"' in exp
    assert 'href="leaderboard.html" aria-current="page"' in board
    for deep in res.out_dir.glob("topics/*.html"):
        if deep.name != "index.html":
            assert 'class="crumbs"' in deep.read_text()


def test_search_basics(tmp_path) -> None:
    """T577: sitemap, robots, one canonical link and a page's own description."""
    clock = FixedClock(datetime(2026, 11, 13, tzinfo=UTC))
    url = "https://example.invalid/fa/"
    res = build_site(
        Ledger(tmp_path / "l"), tmp_path / "site", clock, ROOT / "site_content", site_url=url
    )
    sitemap = (res.out_dir / "sitemap.xml").read_text()
    assert f"<loc>{url}</loc>" in sitemap and f"<loc>{url}leaderboard.html</loc>" in sitemap
    assert "404.html" not in sitemap
    assert (res.out_dir / "robots.txt").read_text().endswith(f"Sitemap: {url}sitemap.xml\n")
    board = (res.out_dir / "leaderboard.html").read_text()
    assert board.count('rel="canonical"') == 1
    assert f'<link rel="canonical" href="{url}leaderboard.html">' in board
    assert "scored against the base rate" in board.split("</head>")[0]
    assert "application/ld+json" in (res.out_dir / "index.html").read_text()
    me = (res.out_dir / "recruiters.html").read_text()
    assert '"@type": "Person"' in me and "@gmail" not in me.split("</head>")[0]
    assert "application/ld+json" not in board


def test_official_start_rule_names_the_not_before_date() -> None:
    """T200: the rehearsal text must not promise an automatic start."""
    from arena.site.build import START_RULE

    assert "not before a start date" in START_RULE
    assert "automatically" not in START_RULE


def test_social_preview_and_base_rate_note(tmp_path) -> None:
    """T214 / T221: og/twitter meta point at a real 1200x630 image; Methods explains base rates."""
    import struct
    from datetime import UTC, datetime
    from pathlib import Path

    from arena.clock import FixedClock
    from arena.ledger import Ledger
    from arena.site.build import build_site

    root = Path(__file__).resolve().parents[2]
    res = build_site(
        Ledger(tmp_path / "l"),
        tmp_path / "site",
        FixedClock(datetime(2026, 11, 13, tzinfo=UTC)),
        root / "site_content",
    )
    home = (res.out_dir / "index.html").read_text()
    assert 'property="og:image" content="' in home and "static/og.png" in home
    assert 'name="twitter:card" content="summary_large_image"' in home
    png = (res.out_dir / "static" / "og.png").read_bytes()
    assert struct.unpack(">II", png[16:24]) == (1200, 630)
    methods = (res.out_dir / "methods.html").read_text()
    assert "Why a base rate can score worse than 0.25" in methods


def test_phase_line_is_computed_from_the_streak_and_the_not_before_date() -> None:
    from datetime import date
    from types import SimpleNamespace as NS

    from arena.site.shaping import phase_line

    fb = "static text"
    four = NS(existing=None, streak=4, rule=None)
    line = phase_line(four, 5, date(2026, 11, 23), fb)
    assert "4 of 5 clean days" in line and "not before 2026-11-23" in line
    assert "not set yet" in phase_line(four, 5, date(2099, 12, 31), fb)  # the workflow default
    assert "not set yet" in phase_line(four, 5, None, fb)
    done = phase_line(
        NS(existing=None, streak=5, rule=date(2026, 11, 22)), 5, date(2026, 11, 23), fb
    )
    assert "5 clean days are complete" in done and "2026-11-23" in done
    assert phase_line(None, 5, None, fb) == fb
