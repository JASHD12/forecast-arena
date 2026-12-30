"""How it works and how it runs: guide, methods, stack, status, LLM observability, AWS (T576)."""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from pathlib import Path

from markupsafe import Markup

from arena.forecasters.catalog import INFORMATION_SETS, status_of
from arena.llm.otlp import otlp_names, write_otlp
from arena.llm.pricing import CACHE_READ_MULT, PRICE_SOURCE
from arena.naming import FORECASTER_NAMES, forecaster_name
from arena.ops.health import call_days
from arena.ops.jobs import LOCK as LOCK_TIME
from arena.ops.model_health import model_health
from arena.ops.official import STREAK
from arena.ops.weekly import summaries as weekly_summaries
from arena.scoring.core import counts
from arena.site.content import CAUSE_HELP, SKIP_HELP
from arena.site.diffchart import bars_svg
from arena.site.llm_obs import (
    UsageRow,
    load_spans,
    tool_use_rows,
    totals,
    traces_by_question,
    usage_rows,
)
from arena.site.methods_content import LIMITATIONS, PRINCIPLES
from arena.site.ops_status import (
    latest_health,
    llm_usage,
    missed_days,
    parse_failures,
    players_state,
    recent_days,
    run_start_times,
    source_freshness,
)
from arena.site.pages.context import Pages, SiteContext
from arena.site.recruiters import PROOFS, engine_sim_numbers
from arena.site.shaping import (
    _runs,
    anomaly_status,
    contract_status,
    grounding_rows,
    interval_coverage,
    library_versions,
    live_versions,
    template_changelog,
    version_changelog,
)


def pages(ctx: SiteContext, tmp: Path) -> Pages:
    """The pages about methods and operations."""
    rec, ledger = ctx.rec, ctx.ledger
    spans = load_spans(ledger)
    urows = usage_rows(spans)
    out: Pages = {
        "stack.html": (
            "Tech stack",
            {
                "libraries": library_versions(),
                "proofs": PROOFS,
                "live": live_versions(rec),
                "weekly": weekly_summaries(ledger)[:1],
                "sim": engine_sim_numbers(ctx.settings.evals_dir),
            },
        ),
        "methods.html": (
            "Methods",
            {
                "information_sets": INFORMATION_SETS,
                "status": {f[0]: status_of(f[0]) for f in INFORMATION_SETS},
                "changelog": version_changelog(rec),
                "template_changelog": template_changelog(rec),
                "principles": PRINCIPLES,
                "limitations": LIMITATIONS,
            },
        ),
        "status.html": ("Status", status(ctx)),
        "llm.html": (
            "LLM observability",
            {
                "rows": urows,
                "total": totals(urows),
                "chart": _calls_chart(urows),
                "price_source": PRICE_SOURCE,
                "cache_read_mult": CACHE_READ_MULT,
                "otlp_files": otlp_names(spans),
                "parse": parse_failures(rec),
                "tool_rows": tool_use_rows(
                    t for ts in traces_by_question(ledger).values() for t in ts
                ),
            },
        ),
    }
    if ctx.aws_page is not None:
        out["aws.html"] = ("Cloud (AWS)", {"aws": ctx.aws_page})
    return out


def _calls_chart(rows: Sequence[UsageRow]) -> Markup | None:
    """The model calls of the ten forecasters that made most of them."""
    calls: Counter[str] = Counter()
    for r in rows:
        calls[r.forecaster_id] += r.calls
    bars = [(forecaster_name(f), float(n), f"{n:,}") for f, n in calls.most_common(10)]
    return bars_svg(bars, "Model calls per AI forecaster") if bars else None


def status(ctx: SiteContext) -> dict[str, object]:
    """The values of `status.html`."""
    rec, ledger, now = ctx.rec, ctx.ledger, ctx.clock.now()
    missed = missed_days(ledger, now.date(), after_lock=now.time() >= LOCK_TIME)
    provider_days = [d for d in call_days(rec) if not d.ok]
    return {
        "counts": counts(rec),
        "runs": _runs(ledger),
        "skip_help": SKIP_HELP,
        "streak": ctx.decision,
        "streak_needed": STREAK,
        "missed": missed,
        "last_days": recent_days(
            ledger, _runs(ledger, 400), missed, now.date(), calls=provider_days
        ),
        "provider_days": provider_days,
        "cause_help": CAUSE_HELP,
        "health": latest_health(ledger),
        "usage": llm_usage(ledger, now.date()),
        "token_cap": ctx.settings.llm_token_cap,
        "parse": parse_failures(rec),
        "contracts": contract_status(ledger, rec),
        "anomaly": anomaly_status(ledger, rec),
        "health_rows": [
            r
            for r in model_health(
                rec.scored, sorted({x.forecaster_id for x in rec.scored}), now.date()
            )
            if r.status != "too few"
        ],
        "interval": interval_coverage(rec),
        "grounding": grounding_rows(ledger, rec, now.date(), FORECASTER_NAMES),
        "fresh": source_freshness(rec, now),
        "starts": run_start_times(ledger, now.date()),
        "players": players_state(ledger, now.date()),
        "now": now,
    }


def write(ctx: SiteContext, tmp: Path) -> None:
    """The OpenTelemetry export of the LLM spans."""
    write_otlp(load_spans(ctx.ledger), tmp / "data" / "otlp")
