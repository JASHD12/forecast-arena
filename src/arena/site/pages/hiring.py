"""Pages for people who hire: recruiters (three variants), German summary, case study (T576)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from arena.lab.results import load_lab_results
from arena.site.cards_page import headline_backtest
from arena.site.industry import mirror_rows
from arena.site.pages.context import REPO_ROOT, Pages, SiteContext
from arena.site.pages.data import AboutCounts, AboutData
from arena.site.pages.notes import flow_svg, serving_facts
from arena.site.pages.roles import ROLES, role_cards_all
from arena.site.recruiters import (
    DEFAULT_ROLE,
    case_results,
    hero_result,
    load_experience,
    load_facts,
)
from arena.site.shaping import eval_runs, json_validity_change
from arena.site.verdict import READOUT, load_verdict


def authorship() -> dict[str, Any] | None:
    """Counts from docs/data/authorship.json (T542), or None when the file is absent."""
    path = REPO_ROOT / "docs" / "data" / "authorship.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


SYSTEM_STEPS = (
    "Public data, as of the morning",
    "Questions about tomorrow",
    "Forecasters answer before the lock",
    "Append-only, hash-chained ledger",
    "Answers, scores and this site",
)

#: The role pages (T580) linked from the About-me page.
ROLE_PAGES = tuple((r.href, f"For {r.name} roles", r.line) for r in ROLES)


def proof_tiles(ctx: SiteContext) -> list[dict[str, str]]:
    """Three numbers for the first screen, each computed from a file or the ledger (I5)."""
    tiles = [
        {
            "n": f"{len(ctx.rec.forecasts):,}",
            "l": "forecasts locked before the answer",
            "href": "leaderboard.html",
        }
    ]
    change = json_validity_change(eval_runs(ctx.settings.evals_dir))
    if change:
        tiles.append(
            {
                "n": f"{change['before']} → {change['after']}",
                "l": "valid JSON after an eval fix",
                "href": "notes/the-eval-that-caught-a-bug.html",
            }
        )
    serving = serving_facts(ctx)
    if serving:
        tiles.append(
            {
                "n": f"{serving['p95_single']} ms",
                "l": "p95 latency of the model API",
                "href": "notes/serving.html",
            }
        )
    hero = hero_result(headline_backtest(ctx.settings.models_dir))
    if len(tiles) < 3 and hero:
        tiles.append(
            {"n": hero["diff"], "l": "Brier gain over persistence", "href": "backtests.html"}
        )
    return tiles[:3]


def pages(ctx: SiteContext, tmp: Path) -> Pages:
    """`recruiters.html` and its variants, `de.html`, `case-study.html`."""
    rec, evals_dir = ctx.rec, ctx.settings.evals_dir
    backtest = headline_backtest(ctx.settings.models_dir)
    counts = {"questions": len(rec.questions), "forecasts": len(rec.forecasts)}
    forecasters = len({f.forecaster_id for f in rec.forecasts})
    recruiters = AboutData(
        personal=ctx.read_content("recruiters.md"),
        value=ctx.value_page,
        mirror=mirror_rows(),
        facts=load_facts(ctx.content),
        experience=load_experience(ctx.content),
        default_role=DEFAULT_ROLE,
        authorship=authorship(),
        audit=ctx.audit_case,
        role_cards=role_cards_all(ctx),
        hero=hero_result(backtest),
        backtest=backtest,
        json_change=json_validity_change(eval_runs(evals_dir)),
        tiles=proof_tiles(ctx),
        verdict=load_verdict(REPO_ROOT / READOUT),
        system=flow_svg(SYSTEM_STEPS, "How Forecast Arena works", "me-flow"),
        role_pages=ROLE_PAGES,
        k=AboutCounts(
            questions=counts["questions"],
            forecasts=counts["forecasts"],
            forecasters=forecasters,
            days=len({q.batch_date for q in rec.questions.values()}),
        ),
    )
    out: Pages = {
        "de.html": (
            "Auf Deutsch",
            {
                "page_lang": "de",
                "audit": ctx.audit_case,
                "role_cards": role_cards_all(ctx),
                "k": {**counts, "forecasters": forecasters},
            },
        ),
        "recruiters.html": ("For recruiters", recruiters),
        "case-study.html": (
            "Case study",
            {
                "board": ctx.headline[0] if ctx.headline[0].rows else ctx.rehearsal_boards[0],
                "official": bool(ctx.headline[0].rows),
                "start": ctx.start_s,
                "hero": hero_result(backtest),
                "results": case_results(load_lab_results(evals_dir)),
                "k": counts,
                "about": ctx.read_content("about.md"),
            },
        ),
    }
    # T580: the ML version moved to the ML engineer role page; the old address stays.
    out["recruiters-ml.html"] = (
        "Moved: for ML engineer roles",
        {
            "template": "moved.html",
            "target": "for-ml-engineer.html",
            "target_name": "For ML engineer roles",
        },
    )
    # T543: the default page is for experienced hires; the working-student wording is a variant
    out["recruiters-student.html"] = (
        "For recruiters: working student",
        {**recruiters, "audience": "student"},
    )
    return out
