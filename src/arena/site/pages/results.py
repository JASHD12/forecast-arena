"""Results pages: leaderboard, calibration, findings, backtests, experiments (T576)."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

from arena.naming import FORECASTER_NAMES
from arena.ops.weekly import summaries as weekly_summaries
from arena.scoring.boards import MIN_COMMON, MIN_DAYS, TOO_EARLY
from arena.scoring.findings import findings, power_table
from arena.site.cards_page import challenger_backtests, load_cards
from arena.site.evidence_view import backtest_boards, finding_views, retrain_grid
from arena.site.forecast_audit import lineage
from arena.site.matrices import MIN_N, head_to_head, heatmap
from arena.site.pages.context import REPO_ROOT, Pages, SiteContext
from arena.site.pages.data import LeaderboardData
from arena.site.shaping import (
    calibration_panels,
    drift_badge,
    experimental_live,
    model_timeline,
    race_data,
)
from arena.site.verdict import READOUT, load_verdict


def readout_from(batches: list[date], start: str | None, days: int = MIN_DAYS) -> str | None:
    """The day of the `days`-th official batch: taken from the ledger when it exists, otherwise
    the latest official batch plus the batches still missing at one a day (the earliest it
    can be; a missed day moves it later)."""
    if not start:
        return None
    official = sorted({b for b in batches if b >= date.fromisoformat(start)})
    if len(official) >= days:
        return official[days - 1].isoformat()
    last = official[-1] if official else date.fromisoformat(start) - timedelta(days=1)
    return (last + timedelta(days=days - len(official))).isoformat()


def model_ids(ctx: SiteContext) -> list[str]:
    """Forecasters on the matrices: those with scores in the shown record."""
    return sorted({s.forecaster_id for s in ctx.scored_view})


def pages(ctx: SiteContext, tmp: Path) -> Pages:
    """The results pages."""
    view, mfids = ctx.scored_view, model_ids(ctx)
    runs_w = weekly_summaries(ctx.ledger)
    models_dir = ctx.settings.models_dir
    out: Pages = {
        "leaderboard.html": (
            "Leaderboard",
            LeaderboardData(
                verdict=load_verdict(REPO_ROOT / READOUT),
                race=race_data(view),
                race_scope=ctx.scope,
                headline=ctx.headline,
                rehearsal=ctx.rehearsal_boards,
                official_days=ctx.off_days,
                too_early=TOO_EARLY,
                min_days=MIN_DAYS,
                min_common=MIN_COMMON,
                readout_from=readout_from(
                    [q.batch_date for q in ctx.rec.questions.values()], ctx.start_s
                ),
                heat=heatmap(view, mfids, ctx.domains),
                h2h=head_to_head(view, mfids),
                matrix_scope=ctx.scope,
                min_n=MIN_N,
                experimental=experimental_live(ctx.rec, FORECASTER_NAMES),
            ),
        ),
        "calibration.html": (
            "Calibration",
            {
                "panels": calibration_panels(view),
                "headline_ids": [f for b in ctx.headline[:1] for f in b.forecasters],
                "scope": "official record"
                if ctx.off
                else "rehearsal days (not the official record)",
            },
        ),
        "findings.html": (
            "Findings",
            {
                "findings": finding_views(
                    findings(ctx.off, ctx.off_days),
                    [f for b in ctx.headline[:1] for f in b.forecasters],
                ),
                "human": ctx.read_content("findings.md"),
                "official_days": ctx.off_days,
                "min_days": MIN_DAYS,
                "min_common": MIN_COMMON,
                "power": power_table(ctx.rec.scored),
            },
        ),
        "experiments.html": (
            "Weekly retraining",
            {
                "runs": runs_w,
                "grid": retrain_grid(model_timeline(runs_w)),
                "drift_badge": drift_badge,
                "challengers": challenger_backtests(models_dir),
            },
        ),
        "backtests.html": (
            "Backtests",
            {"cards": load_cards(models_dir), "boards": backtest_boards(models_dir)},
        ),
    }
    if ctx.audit_case is not None:
        out["audit.html"] = (
            "Forecast audit",
            {
                "audit": ctx.audit_case,
                "lineage": lineage(ctx.rec, "power-evening_gt-DE_LU-2026-11-17-v2"),
            },
        )
    return out
