"""The experiments lab, the LLM evals and the LLM engineering page (T561)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from arena.lab.results import (
    BUDGET_LIMIT_USD,
    COLUMNS,
    PLANNED,
    budget_spent,
    grouped,
    lab_cards,
    load_lab_results,
    total_cost,
)
from arena.naming import FORECASTER_NAMES
from arena.site.featured import featured_five
from arena.site.pages.context import REPO_ROOT, Pages, SiteContext
from arena.site.shaping import eval_runs, experimental_live


def lab_svgs(cards: list[dict[str, Any]], lab_docs: Path) -> list[dict[str, Any]]:
    """Attach the committed Pareto charts (`docs/lab/pareto/*.svg`, drawn by `arena lab pareto`)
    to the Pareto card, each with a caption naming its question set (T505)."""
    folder = lab_docs / "pareto"
    for card in cards:
        card["svgs"] = []
        if card.get("experiment") != "pareto" or not folder.is_dir():
            continue
        for path in sorted(folder.glob("*.svg")):
            caption = path.stem.replace("-jsonl-n-", ".jsonl, n=")
            svg = path.read_text(encoding="utf-8").replace(
                'aria-label="Cost against Brier score, one point per variant"',
                f'aria-label="Cost against Brier score, one point per variant, {caption}"',
                1,
            )
            card["svgs"].append({"caption": caption, "svg": svg})
    return cards


def pages(ctx: SiteContext, tmp: Path) -> Pages:
    """`lab.html`, `evals.html` and, when its results exist, `llm-engineering.html`."""
    lab_all = load_lab_results(ctx.settings.evals_dir)
    out: Pages = {
        "evals.html": ("LLM evals", {"runs": eval_runs(ctx.settings.evals_dir)}),
        "lab.html": (
            "Experiments lab",
            {
                "results": lab_svgs(lab_cards(lab_all), REPO_ROOT / "docs" / "lab"),
                "featured": featured_five(lab_all),
                "groups": [
                    (g, [(r.experiment, r.title) for r in rs]) for g, rs in grouped(lab_all)
                ],
                "planned": PLANNED,
                "limit": BUDGET_LIMIT_USD,
                "spent": budget_spent(REPO_ROOT / "docs" / "project" / "LAB_BUDGET.md")
                or total_cost(lab_all),
                "colnames": COLUMNS,
                "live": experimental_live(ctx.rec, FORECASTER_NAMES),
            },
        ),
    }
    if ctx.llm_page is not None:
        out["llm-engineering.html"] = ("LLM engineering", {"llm": ctx.llm_page})
    return out
