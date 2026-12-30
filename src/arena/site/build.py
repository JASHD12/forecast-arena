"""`arena site build`: render the static site from the ledger (SPEC 11).

Every number on the site is computed here from the ledger by code (integrity rule I5). The
pages live in `arena.site.pages`, one module per family (T576); this module loads the shared
`SiteContext`, renders what the families return and copies the static files.
"""

from __future__ import annotations

import re
import shutil
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

from jinja2 import Environment, PackageLoader, select_autoescape

from arena.clock import Clock
from arena.config import DEFAULT_SITE_URL
from arena.forecasters.catalog import AI_FORECASTERS
from arena.ledger import Ledger
from arena.ledger.meta import official_start  # noqa: F401 (re-exported)
from arena.naming import FORECASTER_NAMES, domain_name, forecaster_name, plain_title
from arena.site import faq, record_check, seo
from arena.site.charts import forest_svg, mark_svg, race_svg, series_class, strip_svg
from arena.site.chatpack import build_pack, write_pack
from arena.site.content import skip_text
from arena.site.forecast_audit import CHART_CLASS
from arena.site.forecast_audit import NAMES as AUDIT_NAMES
from arena.site.pages import (
    hiring,
    home,
    lab,
    legal,
    notes,
    operations,
    questions,
    results,
    roles,
    tools,
)
from arena.site.pages.context import REPO_ROOT, START_RULE, Pages, SiteContext, SiteSettings
from arena.site.pages.lab import lab_svgs  # noqa: F401 (re-exported)
from arena.site.shaping import (  # noqa: F401 (re-exported for tests and callers)
    featured_row,
    json_validity_change,
    live_versions,
    question_href,
    question_scores,
    race_data,
    simple_markdown,
    version_changelog,
)
from arena.site.standings import build_snapshot, render_svg
from arena.site.toc import (
    FOLD_PAGES,
    FOLD_TABLE_PAGES,
    TOC_PAGES,
    add_toc,
    fold_tables,
    label_cells,
    mark_fold,
)
from arena.site.typography import day_html, nowrap_dates
from arena.site.what_if import load_table

__all__ = ["START_RULE", "SiteResult", "build_site"]

# The page families, in the order their pages are collected.
FAMILIES = (home, results, questions, operations, notes, legal, lab, hiring, tools)


@dataclass(frozen=True)
class SiteResult:
    """What was built."""

    out_dir: Path
    pages: list[str]


def _env(today: date | None = None) -> Environment:
    env = Environment(
        loader=PackageLoader("arena.site", "templates"),
        autoescape=select_autoescape(["html", "xml"]),
        trim_blocks=True,
        lstrip_blocks=True,
    )
    env.globals.update(
        strip_svg=strip_svg,
        mark_svg=mark_svg,
        plain_title=plain_title,
        fname=forecaster_name,
        dname=domain_name,
        qhref=question_href,
        is_ai=lambda fid: fid in AI_FORECASTERS,
        race_svg=race_svg,
        forest_svg=forest_svg,
        series_class=series_class,
        skip_text=skip_text,
        all_names=FORECASTER_NAMES,
        audit_names=AUDIT_NAMES,
        audit_class=CHART_CLASS,
    )
    # T571: one number format on every page (scores to 3 decimals).
    env.filters.update(
        score=fmt_score, signed=fmt_signed, plain_ids=plain_ids, plain_arms=plain_arms
    )
    env.filters["day"] = lambda value: day_html(value, today)  # T642: dates for visitors
    return env


def fmt_score(v: float | None) -> str:
    """A Brier, log or calibration score for display: 3 decimals, "–" when missing."""
    return "–" if v is None else f"{v:.3f}"


def fmt_signed(v: float | None) -> str:
    """A score difference for display: sign and 3 decimals, "–" when missing."""
    return "–" if v is None else f"{v:+.3f}"


def plain_ids(text: str) -> str:
    """Replace forecaster ids in a sentence by their display names, in one pass: a name
    may itself contain an id ("AI agent with tools" contains "agent")."""
    ids = "|".join(re.escape(f) for f in sorted(FORECASTER_NAMES, key=len, reverse=True))
    pattern = rf"(?<![\w-])(?:{ids})(?![\w-])"
    return re.sub(pattern, lambda m: FORECASTER_NAMES[m.group(0)], text)


def plain_arms(text: str) -> str:
    """`plain_ids`, and the arms of a lab experiment as words: `qlora_1_5b` is `qlora 1.5B`."""
    return re.sub(r"(?<=\w)_(?=\w)", " ", plain_ids(re.sub(r"_(\d)_(\d)b\b", r" \1.\2B", text)))


def build_site(  # noqa: PLR0913
    ledger: Ledger,
    out_dir: Path,
    clock: Clock,
    content_dir: Path | None = None,
    site_url: str = DEFAULT_SITE_URL,
    llm_token_cap: int | None = None,
    evals_dir: Path | None = None,
    golden_path: Path | None = None,
    models_dir: Path | None = None,
    dashboard_url: str | None = None,
    marts_dir: Path | None = None,
    official_not_before: date | None = None,
    audit_dir: Path | None = None,
    ask_api_url: str | None = None,
    hf_namespace: str | None = None,
) -> SiteResult:
    """Render every page into `out_dir` (built aside, then moved into place)."""
    settings = SiteSettings(
        content_dir, site_url, llm_token_cap, evals_dir, golden_path, models_dir,
        dashboard_url, marts_dir, official_not_before, audit_dir, ask_api_url, hf_namespace,
    )  # fmt: skip
    ctx = SiteContext.load(ledger, clock, settings)
    env = _env(clock.now().date())
    tmp = _fresh_folder(out_dir)
    pages: Pages = {}
    for family in FAMILIES:
        pages.update(family.pages(ctx, tmp))
    sealed = record_check.sealed_day(ledger)
    _add_role_pages(ctx, tmp, pages, sealed)
    short = faq.answers(ctx, {*pages, "guide.html"})
    pages["guide.html"] = (
        "Guide",
        {"faq": faq.grouped(short), "sealed": sealed, "names": FORECASTER_NAMES},
    )
    pages["pages.html"] = ("All pages", {"groups": seo.all_pages(set(pages))})
    # Include only destinations available in this build (also works in the slim image).
    ctx.common |= {"directory": seo.all_pages({*pages}), "section_rows": seo.section_rows({*pages})}
    _render(env, ctx, tmp, pages)
    questions.write(ctx, env, tmp)
    operations.write(ctx, tmp)
    tools.write(ctx, tmp)
    record_check.write(ledger, sealed, tmp)
    _write_charts(ctx, tmp)
    _render_load(env, ctx, tmp, pages)
    for page_file in tmp.rglob("*.html"):
        page_file.write_text(
            label_cells(nowrap_dates(page_file.read_text(encoding="utf-8"))), encoding="utf-8"
        )
    pack = build_pack(
        ctx.rec, list(ctx.boards), ctx.phase(), REPO_ROOT, clock.now().date(),
        faq=short, repo_url=ctx.common["repo_url"],
    )  # fmt: skip
    write_pack(pack, tmp)
    _copy_static(tmp)
    seo.write_sitemap(tmp, ctx.common["site_url"])
    if out_dir.exists():
        shutil.rmtree(out_dir)
    tmp.rename(out_dir)
    return SiteResult(out_dir, sorted(pages))


def _fresh_folder(out_dir: Path) -> Path:
    """An empty build folder next to `out_dir`, with the sub-folders the pages write into."""
    tmp = out_dir.with_name(out_dir.name + ".building")
    if tmp.exists():
        shutil.rmtree(tmp)
    (tmp / "static").mkdir(parents=True)
    for sub in ("questions", "forecasters", "topics", "data"):
        (tmp / sub).mkdir()
    return tmp


def _render(env: Environment, ctx: SiteContext, tmp: Path, pages: Pages) -> None:
    """Render each single page with the shared values and its own."""
    for name, (title, values) in pages.items():
        template = values.get("template") or name.replace("/", "_")
        html_text = env.get_template(template).render({**ctx.head(name), "title": title, **values})
        if name in TOC_PAGES:
            html_text = add_toc(html_text)
        if name in FOLD_PAGES:
            html_text = mark_fold(html_text)
        if name in FOLD_TABLE_PAGES:
            html_text = fold_tables(html_text)
        (tmp / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp / name).write_text(html_text, encoding="utf-8")


def _add_role_pages(
    ctx: SiteContext, tmp: Path, pages: Pages, sealed: dict[str, Any] | None
) -> None:
    """The role pages, and their links to try on `recruiters.html`: both need the other pages."""
    tries = roles.try_links(ctx, {*pages, "guide.html", *_sections(ctx, pages, sealed)})
    title, about = pages["recruiters.html"]
    pages["recruiters.html"] = (title, {**about, "tries": tries})
    pages.update(roles.pages(ctx, tmp, set(pages), tries))


def _sections(ctx: SiteContext, pages: Pages, sealed: dict[str, Any] | None) -> set[str]:
    """The sections that exist only when the record has enough data for them."""
    results = REPO_ROOT / "evals" / "results"

    def value(page: str, key: str) -> object:
        return pages[page][1].get(key) if page in pages else None

    there = {
        "guide.html#cheat": sealed,
        "llm-engineering.html#l-run": value("llm-engineering.html", "run"),
        "findings.html#pw-title": value("findings.html", "power"),
        "case-study.html#cs-load": load_table(ctx.ledger, ctx.rec, 1, results, REPO_ROOT),
    }
    return {address for address, data in there.items() if data}


def _render_load(env: Environment, ctx: SiteContext, tmp: Path, pages: Pages) -> None:
    """The case study again, now that the size of the site is known (T626)."""
    size = sum(f.stat().st_size for f in tmp.rglob("*") if f.is_file())
    load = load_table(ctx.ledger, ctx.rec, size, REPO_ROOT / "evals" / "results", REPO_ROOT)
    title, values = pages["case-study.html"]
    _render(env, ctx, tmp, {"case-study.html": (title, {**values, "load": load})})


def _write_charts(ctx: SiteContext, tmp: Path) -> None:
    """The README's standings chart and the profile README's SVGs."""
    if ctx.rec.scored:  # the README's standings chart is this file, so it is as fresh as the site
        snap = build_snapshot(ctx.rec.scored, ctx.start, ctx.clock.now().date())
        (tmp / "standings.svg").write_text(render_svg(snap), encoding="utf-8")
    prof = REPO_ROOT / "docs" / "profile"  # the GitHub profile README links these SVGs
    if prof.is_dir():
        (tmp / "profile").mkdir()
        for svg in sorted(prof.glob("*.svg")):
            shutil.copyfile(svg, tmp / "profile" / svg.name)


def _copy_static(tmp: Path) -> None:
    static = Path(__file__).parent / "static"
    for f in static.iterdir():
        if f.is_dir():
            shutil.copytree(f, tmp / "static" / f.name)
        else:
            shutil.copy(f, tmp / "static" / f.name)
    (tmp / ".nojekyll").write_text("", encoding="utf-8")
