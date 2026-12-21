"""T182: the post-deploy smoke test, against the offline demo build served locally."""

import functools
import http.server
import importlib.util
import shutil
import threading
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("smoke_site", ROOT / "scripts" / "smoke_site.py")
assert spec and spec.loader
smoke = importlib.util.module_from_spec(spec)
spec.loader.exec_module(smoke)


@pytest.fixture
def served(tmp_path):
    """The e2e site build (make site-e2e), copied and served on localhost."""
    src = ROOT / "_site_e2e"
    if not (src / "index.html").exists():
        pytest.skip("run `make site-e2e` first")
    site = tmp_path / "site"
    shutil.copytree(src, site)

    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a) -> None:
            pass

    handler = functools.partial(Quiet, directory=str(site))
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}/", site
    srv.shutdown()


def built_time(site: Path) -> datetime:

    m = smoke.BUILT.search((site / "index.html").read_text())
    assert m
    return datetime.strptime(m.group(1), "%Y-%m-%d %H:%M").replace(tzinfo=UTC)


def test_a_healthy_site_passes_and_a_stale_one_does_not(served) -> None:
    url, site = served
    now = built_time(site) + timedelta(hours=1)
    assert smoke.check(url, now) == []
    problems = smoke.check(url, now + timedelta(hours=30))
    assert len(problems) == 1 and "older than" in problems[0]


def test_missing_pages_assets_and_data_are_reported(served) -> None:
    url, site = served
    now = built_time(site) + timedelta(hours=1)
    (site / "leaderboard.html").unlink()
    (site / "static" / "app.js").unlink()
    (site / "data" / "game.json").unlink()
    problems = " | ".join(smoke.check(url, now))
    assert "leaderboard.html: HTTP 404" in problems
    assert "static/app.js: HTTP 404" in problems and "data/game.json: HTTP 404" in problems
    assert "asset static/app.js: HTTP 404" in problems  # referenced by every page


def test_sitemap_addresses_are_sampled_and_checked(served) -> None:
    url, site = served
    now = built_time(site) + timedelta(hours=1)
    xml = (site / "sitemap.xml").read_text()
    root = xml.split("<loc>")[1].split("about.html")[0]
    many = "".join(
        f"<loc>{root}questions/{i}{'%2526' * (i % 9 == 0)}.html</loc>" for i in range(900)
    )
    sample = smoke.sitemap_sample(f"<loc>{root}</loc>" + many)
    assert len(sample) == 20 and sum("%2526" in p for p in sample) == 10
    assert all(p == "" or p.startswith("questions/") for p in sample)
    (site / "sitemap.xml").write_text(
        xml.replace("</urlset>", f"<url><loc>{root}a%2526b.html</loc></url></urlset>")
    )
    problems = smoke.check(url, now)
    assert problems == ["sitemap address a%2526b.html: HTTP 404"]


def test_a_page_without_the_csp_or_the_name_is_reported(served) -> None:
    url, site = served
    now = built_time(site) + timedelta(hours=1)
    (site / "play.html").write_text("<html><body>hello</body></html>")
    problems = " | ".join(smoke.check(url, now))
    assert "play.html: does not look like a Forecast Arena page" in problems
    assert "play.html: no Content-Security-Policy meta tag" in problems


def test_a_page_that_grows_past_the_limit_is_reported_before_that_noted(served) -> None:
    """T620: the real record makes larger pages than the demo build that CI measures."""
    url, site = served
    now = built_time(site) + timedelta(hours=1)
    pages = {name: site / name for name in ("status.html", "methods.html", "play.html")}
    texts = {name: p.read_text() for name, p in pages.items()}
    room = {"status.html": 380, "methods.html": 700, "play.html": 700}
    for name, p in pages.items():
        p.write_text(texts[name] + f"<!--{'x' * room[name] * 1024}-->")
    notes: list[str] = []
    problems = smoke.check(url, now, notes=notes)
    assert len(problems) == 1 and problems[0].startswith("methods.html: ")
    assert "more than 600 KB" in problems[0]
    # status.html comes close; play.html only gets a note until T623
    assert sorted(n.split(":")[0] for n in notes) == ["play.html", "status.html"]
