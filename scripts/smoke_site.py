"""Smoke test of the published site (T182): `python scripts/smoke_site.py URL`.

Checks over plain HTTP, with no browser and no third-party requests:
- the key pages and data files answer 200 and look like Forecast Arena pages;
- every stylesheet, script and image a page references from its own origin answers 200;
- 20 addresses of the sitemap, those with a quoted character first, answer 200 (T618);
- no key page loads more than MAX_KB with its stylesheets, scripts, pictures and fonts; the
  pages of the real record are larger than those of the demo build that CI measures (T620);
- the footer's build time is recent (default: at most 26 hours old), so a stale deploy
  shows up even when every page loads;
- the security headers or meta the site relies on are present (CSP meta tag).

Used after every Pages deploy in the workflows (the agent sandbox cannot reach
github.io, so this runs where it can). Retries for up to two minutes because a fresh deploy
needs a moment to propagate. Exit code 1 and a list of problems on failure.
"""

from __future__ import annotations

import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import UTC, datetime, timedelta

PAGES = (
    "index.html",
    "leaderboard.html",
    "questions/index.html",
    "play.html",
    "recruiters.html",
    "backtests.html",
    "status.html",
    "methods.html",
)
FILES = (
    "data/game.json",
    "data/questions-index.json",
    "api/v1/leaderboard.json",
    "static/app.js",
    "static/style.css",
)
BUILT = re.compile(r"Built (\d{4}-\d{2}-\d{2} \d{2}:\d{2}) UTC")
LOC = re.compile(r"<loc>([^<]+)</loc>")
SITEMAP_SAMPLE = 20
ASSET = re.compile(r'(?:href|src)="([^"#:?]+\.(?:css|js|png|svg|ico|xml))"')
FONT = re.compile(r"url\(\s*[\"']?([^\"')]+\.woff2)")
ROUND = re.compile(r'<option value="(\d{4}-\d{2}-\d{2})"')
WEEK = re.compile(r'href="(week-[^"]+\.html)"')
#: A page's own bytes and its files: a note above WARN_KB, a problem above MAX_KB.
WARN_KB, MAX_KB = 500, 600
USER_AGENT = "ForecastArena-smoke/1 (+https://github.com/JASHD12/forecast-arena)"


def fetch_bytes(url: str, timeout: float = 20.0) -> tuple[int, bytes]:
    """(status, body) of a GET; HTTP errors return their status instead of raising."""
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})  # noqa: S310
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:  # noqa: S310
            return r.status, r.read()
    except urllib.error.HTTPError as exc:
        return exc.code, b""


def fetch(url: str) -> tuple[int, str]:
    """(status, text) of a GET."""
    status, body = fetch_bytes(url)
    return status, body.decode("utf-8", "replace")


def sitemap_sample(xml: str, k: int = SITEMAP_SAMPLE) -> list[str]:
    """`k` sitemap addresses below the site root, spread evenly over the list; half of them carry
    a `%`, if there are enough, because a file name with a quoted character is the one that breaks
    (T618). The home page is the shortest entry, so it names the root the sitemap was built for."""
    urls = LOC.findall(xml)
    root = min(urls, key=len, default="")
    urls = [u[len(root) :] for u in urls]

    def spread(items: list[str], n: int) -> list[str]:
        return items if len(items) <= n else [items[i * len(items) // n] for i in range(n)]

    quoted = spread([u for u in urls if "%" in u], k // 2)
    return quoted + spread([u for u in urls if "%" not in u], k - len(quoted))


def _sitemap_problems(base: str) -> list[str]:
    status, sitemap = fetch(base + "sitemap.xml")
    if status != 200:
        return [f"sitemap.xml: HTTP {status}"]
    answers = [(path, fetch(base + path)[0]) for path in sitemap_sample(sitemap)]
    return [f"sitemap address {path}: HTTP {status}" for path, status in answers if status != 200]


def _asset_sizes(base: str, assets: set[str], problems: list[str]) -> dict[str, int]:
    """The size of each file, a stylesheet with the fonts it names; adds what does not answer."""
    sizes: dict[str, int] = {}
    for url in sorted(a for a in assets if a.startswith(base)):
        status, body = fetch_bytes(url)
        if status != 200:
            problems.append(f"asset {url[len(base) :]}: HTTP {status}")
        sizes[url] = len(body)
        if url.endswith(".css"):
            fonts = {
                urllib.parse.urljoin(url, f) for f in FONT.findall(body.decode("utf-8", "replace"))
            }
            sizes[url] += sum(_asset_sizes(base, fonts, problems).values())
    return sizes


def _weight_problems(weights: dict[str, int], notes: list[str]) -> list[str]:
    problems = []
    for page, size in weights.items():
        kb = round(size / 1024)
        if kb > MAX_KB:
            problems.append(f"{page}: {kb} KB before a click, more than {MAX_KB} KB")
        elif kb > WARN_KB:
            notes.append(f"{page}: {kb} KB before a click; the limit is {MAX_KB} KB")
    return problems


def check(
    base: str,
    now: datetime,
    max_age: timedelta = timedelta(hours=26),
    notes: list[str] | None = None,
) -> list[str]:
    """Every problem found on the site at `base` (empty list = pass). Pages that come close to
    the weight limit are added to `notes`."""
    base = base.rstrip("/") + "/"
    problems: list[str] = []
    pages: dict[str, tuple[int, set[str]]] = {}
    built: datetime | None = None
    queue, files = list(PAGES), list(FILES)
    for page in queue:
        status, body = fetch(base + page)
        if status != 200:
            problems.append(f"{page}: HTTP {status}")
            continue
        if "Forecast Arena" not in body:
            problems.append(f"{page}: does not look like a Forecast Arena page")
        if "Content-Security-Policy" not in body:
            problems.append(f"{page}: no Content-Security-Policy meta tag")
        used = {urllib.parse.urljoin(base + page, a) for a in ASSET.findall(body)}
        pages[page] = (len(body.encode()), used)
        if page == "questions/index.html":
            queue += [f"questions/{w}" for w in WEEK.findall(body)[:1]]
        if page == "play.html":
            files += [f"data/play/{day}.json" for day in ROUND.findall(body)[:1]]
        m = BUILT.search(body)
        if m and built is None:
            built = datetime.strptime(m.group(1), "%Y-%m-%d %H:%M").replace(tzinfo=UTC)
    for f in files:
        status, _ = fetch(base + f)
        if status != 200:
            problems.append(f"{f}: HTTP {status}")
    sizes = _asset_sizes(base, set().union(*(used for _, used in pages.values())), problems)
    weights = {
        page: size + sum(sizes.get(a, 0) for a in used) for page, (size, used) in pages.items()
    }
    problems += _weight_problems(weights, notes if notes is not None else [])
    problems += _sitemap_problems(base)
    if built is None:
        problems.append("no build time found in the page footer")
    elif now - built > max_age:
        problems.append(f"site built {built:%Y-%m-%d %H:%M} UTC, older than {max_age}")
    return problems


def main(argv: list[str]) -> int:
    args = [a for a in argv if not a.startswith("--")]
    if not args:
        print(__doc__)
        return 2
    wait = 120.0 if "--no-retry" not in argv else 0.0
    deadline = time.monotonic() + wait
    while True:
        notes: list[str] = []
        problems = check(args[0], datetime.now(UTC), notes=notes)
        if not problems or time.monotonic() >= deadline:
            break
        time.sleep(15)
    for n in notes:
        print(f"smoke-site: note: {n}")
    for p in problems:
        print(f"smoke-site: {p}")
    if not problems:
        print(f"smoke-site: ok ({args[0]})")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
