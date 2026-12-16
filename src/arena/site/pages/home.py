"""The home page (T561: moved out of `build_site`)."""

from __future__ import annotations

from pathlib import Path

from arena.ops.jobs import LOCK as LOCK_TIME
from arena.scoring.core import counts
from arena.site.cards_page import headline_backtest
from arena.site.content import RETIRED_FORECASTERS, SKIP_HELP
from arena.site.llm_obs import traces_by_question
from arena.site.pages.context import Pages, SiteContext
from arena.site.shaping import (
    agent_trace_of_day,
    domain_stats,
    featured_row,
    pick_cards,
    race_data,
    split_outcomes,
)

#: The forecasters on the home page's question cards (T567).
CARD_FORECASTERS = ("base_rate", "ml", "agent")


def forecaster_ids(ctx: SiteContext) -> list[str]:
    """Every forecaster with a forecast or a skip in the record."""
    rec = ctx.rec
    return sorted({f.forecaster_id for f in rec.forecasts} | {s.forecaster_id for s in rec.skips})


def pages(ctx: SiteContext, tmp: Path) -> Pages:
    """`index.html`."""
    rec, now, latest = ctx.rec, ctx.clock.now(), ctx.latest
    latest_b = ctx.latest_b
    return {
        "index.html": (
            "Home",
            {
                "race": race_data(ctx.scored_view),
                "race_scope": ctx.scope,
                "featured": featured_row(latest),
                "skip_help": SKIP_HELP,
                "topics": domain_stats(rec),
                "forecast_count": len(rec.forecasts),
                "ml_live": any(f.forecaster_id == "ml" for f in rec.forecasts),
                "backtest": headline_backtest(ctx.settings.models_dir),
                "agent_card": agent_trace_of_day(traces_by_question(ctx.ledger), rec, latest_b),
                "days_live": len(ctx.batches),
                "counts": counts(rec),
                "verify_ok": ctx.rep.ok,
                "verify_summary": ctx.rep.summary(),
                "latest_batch": latest_b,
                "no_batch_today": bool(
                    latest_b and latest_b < now.date() and now.time() >= LOCK_TIME
                ),
                "latest": latest,
                # questions are published the evening before; the morning run writes forecasts
                "awaiting_forecasts": bool(latest) and not any(r["pn"] for r in latest),
                "cards": pick_cards(latest),
                # the cards show three headline forecasters; the question page has every one
                "card_forecasters": CARD_FORECASTERS,
                "outcomes": split_outcomes(ctx.previous),
                # a retired forecaster is listed only while the latest batch has its rows
                "forecasters": [
                    f
                    for f in forecaster_ids(ctx)
                    if f not in RETIRED_FORECASTERS or any(f in r["pn"] for r in latest)
                ],
                "previous_batch": ctx.prev_b,
                "previous": ctx.previous,
                "headline": ctx.headline[0],
                "rehearsal_board": ctx.rehearsal_boards[0],
                "official_days": ctx.off_days,
            },
        ),
    }
