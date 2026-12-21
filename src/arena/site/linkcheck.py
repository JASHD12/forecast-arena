"""Internal link check for the built site.

Every relative href/src must resolve to a file, and so must every public address the site gives
to others: the sitemap, the canonical link and `og:url` of each page (T618)."""

from __future__ import annotations

import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit


class _Links(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.links: list[str] = []
        self.ids: set[str] = set()
        self.public: list[str] = []  # addresses for search engines and shared links

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        named = dict(attrs)
        if tag == "link" and named.get("rel") == "canonical":
            self.public.append(named.get("href") or "")
        if tag == "meta" and named.get("property") == "og:url":
            self.public.append(named.get("content") or "")
        for k, v in attrs:
            if k in ("href", "src") and v:
                self.links.append(v)
            if k == "id" and v:
                self.ids.add(v)


def _reached(url: str, base: str) -> str | None:
    """The file a web server returns for a public address (it unquotes the path once)."""
    if not url.startswith(base):
        return None
    return unquote(urlsplit(url[len(base) :]).path) or "index.html"


def _public_addresses(root: Path, parsed: dict[Path, _Links]) -> list[str]:
    """Sitemap entries without a file, and pages whose own address leads elsewhere."""
    sitemap = root / "sitemap.xml"
    home = parsed.get((root / "index.html").resolve())
    if not sitemap.is_file() or home is None or not home.public:
        return []
    base = home.public[0]
    errors = [
        f"sitemap.xml: no page at {url}"
        for url in re.findall(r"<loc>([^<]+)</loc>", sitemap.read_text(encoding="utf-8"))
        if (rel := _reached(url, base)) is None or not (root / rel).is_file()
    ]
    for page, links in parsed.items():
        own = page.relative_to(root.resolve()).as_posix()
        errors += [
            f"{own}: its address leads elsewhere: {url}"
            for url in links.public
            if _reached(url, base) != own
        ]
    return errors


def check_site(root: Path) -> list[str]:
    """Return a list of broken internal links (empty when everything resolves)."""
    errors: list[str] = []
    pages = sorted(root.rglob("*.html"))
    parsed: dict[Path, _Links] = {}
    for page in pages:
        p = _Links()
        p.feed(page.read_text(encoding="utf-8"))
        parsed[page.resolve()] = p
    for page in pages:
        for link in parsed[page.resolve()].links:
            parts = urlsplit(link)
            if parts.scheme or parts.netloc or link.startswith("mailto:"):
                continue
            target = page if not parts.path else (page.parent / unquote(parts.path)).resolve()
            if parts.path and not target.is_file():
                errors.append(f"{page.relative_to(root)}: broken link {link}")
                continue
            # "#q=…" carries values for a script and names no element (T620)
            if parts.fragment and "=" not in parts.fragment and target.suffix == ".html":
                ids = parsed.get(target.resolve())
                if ids is not None and parts.fragment not in ids.ids:
                    errors.append(f"{page.relative_to(root)}: missing anchor {link}")
    errors += _public_addresses(root, parsed)
    if not pages:
        errors.append("no pages found")
    return errors


def main(argv: list[str] | None = None) -> int:
    """CLI: `python -m arena.site.linkcheck site/`."""
    args = argv if argv is not None else sys.argv[1:]
    root = Path(args[0] if args else "site")
    errors = check_site(root)
    for e in errors:
        print(e)  # noqa: T201
    print(f"link check: {'FAIL' if errors else 'PASS'} ({len(list(root.rglob('*.html')))} pages)")  # noqa: T201
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
