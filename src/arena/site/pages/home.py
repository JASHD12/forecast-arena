"""The home page (T576: moved out of `build_site`)."""

from __future__ import annotations

from collections import defaultdict
from datetime import date
from pathlib import Path
from typing import Any

from arena.forecasters.catalog import RETIRED_FORECASTERS
from arena.ops.jobs import LOCK as LOCK_TIME
from arena.scoring.boards import MIN_COMMON, MIN_DAYS
from arena.scoring.core import clip, counts
from arena.site.cards_page import headline_backtest
from arena.site.llm_obs import traces_by_question
from arena.site.pages.context import REPO_ROOT, Pages, SiteContext
from arena.site.pages.data import HomeData
from arena.site.qchart import small_svg
from arena.site.shaping import (
    _question_chart,
    _rows,
    agent_trace_of_day,
    domain_stats,
    featured_row,
    pick_cards,
    race_data,
    split_outcomes,
)
from arena.site.verdict import READOUT, load_verdict

#: The forecasters on the home page's question cards (T582).
CARD_FORECASTERS = ("base_rate", "ml", "agent")


def forecaster_ids(ctx: SiteContext) -> list[str]:
    """Every forecaster with a forecast or a skip in the record."""
    rec = ctx.rec
    return sorted({f.forecaster_id for f in rec.forecasts} | {s.forecaster_id for s in rec.skips})


def forecast_examples(ctx: SiteContext) -> list[dict[str, Any]]:
    """Newest eligible batch by spread, plus a resolved replay if it is still pending.

    Group once for the whole archive. An evening batch may have no forecasts yet.
    A void, a late submission or a missing competitor cannot stand in for a prediction.
    """
    rec = ctx.rec
    questions = sorted(rec.questions.values(), key=lambda q: q.question_id)
    rows, _ = _rows(questions, rec, ctx.clock.now())
    valid = {
        (f.question_id, f.forecaster_id)
        for f in rec.forecasts
        if f.question_id in rec.questions and f.created_at < rec.questions[f.question_id].lock_time
    }
    by_day: dict[date, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        q = rec.questions[row["qid"]]
        pn = {f: p for f, p in row["pn"].items() if (q.question_id, f) in valid}
        if len(pn) < 2 or row["state"] != "open":
            continue
        row.update(
            pn=pn,
            batch=q.batch_date,
            official=ctx.start is not None and q.batch_date >= ctx.start,
            rule=q.resolution_rule,
            unit=q.unit,
        )
        by_day[q.batch_date].append(row)

    examples: list[dict[str, Any]] = []
    for day in sorted(by_day, reverse=True):
        group = by_day[day]
        if not examples:
            first = featured_row(group)
            if first is None:
                continue
            examples.append(first)
            if first["outcome"] is not None:
                break
        replay = featured_row([r for r in group if r["outcome"] is not None])
        if replay:
            examples.append(replay)
            break
    snaps: dict[tuple[str, date], dict[str, Any]] = {}
    for n, row in enumerate(examples):
        # the data as known at forecast time; the observed value stays out of the drawing
        chart = _question_chart(ctx.ledger, snaps, rec.questions[row["qid"]], None, uid=f"-ex{n}")
        row["chart"] = chart and {**chart, "svg": small_svg(chart["data"])}
        outcome = row["outcome"]
        row["scores"] = {
            f: (clip(p) - outcome) ** 2 if outcome is not None else None
            for f, p in row["pn"].items()
        }
    return examples


def next_batch(ctx: SiteContext) -> dict[str, Any] | None:
    """The batch that is published but not answered yet, while its lock is still ahead (T616)."""
    day = ctx.latest_b
    if day is None or day == ctx.answered_b:
        return None
    questions = ctx.by_batch[day]
    if ctx.clock.now() >= min(q.lock_time for q in questions):
        return None
    return {"day": day, "questions": len(questions)}


def pages(ctx: SiteContext, tmp: Path) -> Pages:
    """`index.html`."""
    rec, now = ctx.rec, ctx.clock.now()
    latest_b, previous_b = ctx.answered_b, ctx.prev_b
    latest, previous = ctx.rows_of(latest_b), ctx.rows_of(previous_b)
    examples = forecast_examples(ctx)
    spotlight_ids = {row["qid"] for row in examples}
    return {
        "index.html": (
            "Home",
            HomeData(
                verdict=load_verdict(REPO_ROOT / READOUT),
                race=race_data(ctx.scored_view),
                race_scope=ctx.scope,
                featured=examples[0] if examples else None,
                demos=examples,
                min_days=MIN_DAYS,
                min_common=MIN_COMMON,
                topics=domain_stats(rec),
                forecast_count=len(rec.forecasts),
                ml_live=any(f.forecaster_id == "ml" for f in rec.forecasts),
                backtest=headline_backtest(ctx.settings.models_dir),
                agent_card=agent_trace_of_day(traces_by_question(ctx.ledger), rec, latest_b),
                days_live=len(ctx.batches),
                counts=counts(rec),
                verify_ok=ctx.rep.ok,
                verify_summary=ctx.rep.summary(),
                latest_batch=latest_b,
                next_batch=next_batch(ctx),
                no_batch_today=bool(latest_b and latest_b < now.date() and now.time() >= LOCK_TIME),
                latest=latest,
                # questions are published the evening before; the morning run writes forecasts
                awaiting_forecasts=bool(latest) and not any(r["pn"] for r in latest),
                cards=pick_cards([r for r in latest if r["qid"] not in spotlight_ids]),
                # the cards show three headline forecasters; the question page has every one
                card_forecasters=CARD_FORECASTERS,
                outcomes=split_outcomes(previous),
                # a retired forecaster is listed only while the latest batch has its rows
                forecasters=[
                    f
                    for f in forecaster_ids(ctx)
                    if f not in RETIRED_FORECASTERS or any(f in r["pn"] for r in latest)
                ],
                previous_batch=previous_b,
                previous=previous,
                headline=ctx.headline[0],
                rehearsal_board=ctx.rehearsal_boards[0],
                official_days=ctx.off_days,
            ),
        ),
    }
