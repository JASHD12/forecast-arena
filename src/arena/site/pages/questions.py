"""Question, topic and forecaster pages, the feed and the JSON API (T576)."""

from __future__ import annotations

from datetime import date
from functools import partial
from pathlib import Path
from typing import Any

from jinja2 import Environment

from arena.forecasters.catalog import (
    CORE_FORECASTERS,
    EXPERIMENTAL_FORECASTERS,
    INFORMATION_SETS,
    RETIRED_FORECASTERS,
)
from arena.ledger import layout
from arena.models import Question, Resolution, Void
from arena.naming import FORECASTER_NAMES, domain_name, forecaster_name, plain_title
from arena.scoring.boards import COMMON_GROUP
from arena.scoring.core import excluded
from arena.site import archive
from arena.site.agent_run import timeline
from arena.site.api import build_api
from arena.site.by_question import ByQuestion
from arena.site.cards_page import load_cards
from arena.site.chatpack import _estimate_gate
from arena.site.content import FEED_BATCHES
from arena.site.llm_obs import load_spans, traces_by_question, usage_rows
from arena.site.pages.context import REPO_ROOT, Pages, SiteContext
from arena.site.pages.home import forecaster_ids
from arena.site.participation import sample_links
from arena.site.profiles import profile
from arena.site.shaping import (
    _question_chart,
    question_href,
    question_scores,
    race_data,
    version_changelog,
)
from arena.site.topics import standing, topic
from arena.site.what_if import threshold_tool


def _archive_values(ctx: SiteContext, current: str | None = None) -> dict[str, Any]:
    """What `questions_index.html` needs for all questions or one topic: the newest days, and a
    link to each week that has older ones."""
    every = archive.by_day(
        q for q in ctx.rec.questions.values() if current is None or q.domain == current
    )
    weeks = {w.name for w in archive.older_weeks(every)}
    return {
        "days": every[: archive.RECENT_DAYS],
        "older": [w for w in _weeks(ctx) if w.name in weeks],
        "total": sum(len(qs) for _, qs in every),
        "current": current,
        **_archive_common(ctx),
    }


def _archive_common(ctx: SiteContext) -> dict[str, Any]:
    return {
        "week": None,
        "domains": ctx.domains,
        "state_of": partial(archive.answer_state, ctx.rec),
        "week_title": _week_title,
    }


def _weeks(ctx: SiteContext) -> list[archive.Week]:
    return ctx.memo("weeks", lambda: archive.by_week(archive.by_day(ctx.rec.questions.values())))


def _week_title(w: archive.Week) -> str:
    return f"{w.monday:%d %b} to {w.sunday:%d %b %Y}"


def profiles(ctx: SiteContext) -> list[dict[str, Any]]:
    """One profile per forecaster, with links only to model cards that exist."""
    return ctx.memo("profiles", lambda: _profiles(ctx))


def _profiles(ctx: SiteContext) -> list[dict[str, Any]]:
    rec = ctx.rec
    info = {fid: (sees, cadence) for fid, sees, cadence in INFORMATION_SETS}
    changelog = version_changelog(rec)
    urows = usage_rows(load_spans(ctx.ledger))
    out = [
        profile(fid, rec, FORECASTER_NAMES, changelog, urows, info) for fid in forecaster_ids(ctx)
    ]
    card_stems = {card["stem"] for card in load_cards(ctx.settings.models_dir)}
    for p in out:
        p["cards"] = [(label, path) for label, path in p["cards"] if Path(path).stem in card_stems]
    return out


def _groups(ctx: SiteContext) -> list[tuple[str, list[dict[str, Any]]]]:
    """The forecasters in four groups; the headline forecasters come first (T655)."""
    main = [f for b in ctx.headline[:1] for f in b.forecasters] or sorted(CORE_FORECASTERS)

    def group(fid: str) -> str:
        if fid in main:
            return "In the headline comparison"
        if fid in RETIRED_FORECASTERS:
            return "Retired"
        return "Experimental" if fid in EXPERIMENTAL_FORECASTERS else "Also forecasting live"

    names = ("In the headline comparison", "Also forecasting live", "Experimental", "Retired")
    found = {name: [p for p in profiles(ctx) if group(p["fid"]) == name] for name in names}
    return [(name, ps) for name, ps in found.items() if ps]


def pages(ctx: SiteContext, tmp: Path) -> Pages:
    """The index pages of questions, forecasters and topics."""
    return {
        "questions/index.html": (
            "Questions",
            _archive_values(ctx),
        ),
        "forecasters/index.html": ("Forecasters", {"groups": _groups(ctx)}),
        "topics/index.html": (
            "Topics",
            {
                "topics": [{**topic(d, ctx.rec), **standing(d, ctx.boards)} for d in ctx.domains],
                "scope": ctx.scope,
            },
        ),
    }


def _write(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8")


def write(ctx: SiteContext, env: Environment, tmp: Path) -> None:
    """The pages that exist once per question, topic or forecaster, the feed and the API."""
    _archive_parts(ctx, env, tmp)
    _feed(ctx, env, tmp)
    _question_pages(ctx, env, tmp)
    ftpl = env.get_template("forecaster.html")
    order = [(f"{p['fid']}.html", forecaster_name(p["fid"])) for p in profiles(ctx)]
    for i, p in enumerate(profiles(ctx)):
        _write(
            tmp / "forecasters" / f"{p['fid']}.html",
            ftpl.render(
                {
                    **ctx.head(f"forecasters/{p['fid']}.html", "forecasters/index.html"),
                    "title": forecaster_name(p["fid"]),
                    "p": p,
                    "prev": order[i - 1] if i else None,
                    "next": order[i + 1] if i + 1 < len(order) else None,
                }
            ),
        )
    head_all = [b for b in ctx.boards if b.kind == "all" and b.domain == "overall"]
    build_api(
        tmp,
        ctx.rec,
        head_all[0] if head_all else None,
        "official" if ctx.off else "rehearsal",
        ctx.clock.now(),
        question_href,
        ctx.boards[0],
    )
    ttpl = env.get_template("topic.html")
    for dom in ctx.domains:
        _write(
            tmp / "topics" / f"{dom}.html",
            ttpl.render(
                **ctx.head(f"topics/{dom}.html", "topics/index.html"),
                title=domain_name(dom),
                t={**topic(dom, ctx.rec), **standing(dom, ctx.boards)},
                boards=[b for b in ctx.boards if b.domain == dom],
                scope=ctx.scope,
                race=race_data([s for s in ctx.scored_view if s.domain == dom]),
            ),
        )


def _archive_parts(ctx: SiteContext, env: Environment, tmp: Path) -> None:
    """The topic lists, one part per week and the file that the search reads (T620)."""
    itpl = env.get_template("questions_index.html")

    def page(name: str, title: str, values: dict[str, Any]) -> None:
        head = ctx.head(f"questions/{name}", "questions/index.html")
        _write(tmp / "questions" / name, itpl.render({**head, "title": title, **values}))

    for dom in ctx.domains:
        page(f"topic-{dom}.html", f"Questions: {domain_name(dom)}", _archive_values(ctx, dom))
    weeks = _weeks(ctx)
    for i, w in enumerate(weeks):
        values = {
            **_archive_common(ctx),
            "days": w.days,
            "older": [],
            "total": w.total,
            "current": None,
            "week": w,
            "later": weeks[i - 1] if i else None,
            "earlier": weeks[i + 1] if i + 1 < len(weeks) else None,
        }
        page(w.page, f"Questions: {_week_title(w)}", values)
    index = archive.search_index(archive.by_day(ctx.rec.questions.values()), ctx.rec)
    _write(tmp / "data" / "questions-index.json", index + "\n")


def _feed(ctx: SiteContext, env: Environment, tmp: Path) -> None:
    feed = env.get_template("feed.xml").render(
        **ctx.common,
        updated=ctx.clock.now().strftime("%Y-%m-%dT%H:%M:%SZ"),
        batches=[
            (b, sorted(ctx.by_batch[b], key=lambda q: q.question_id))
            for b in reversed(ctx.batches[-FEED_BATCHES:])
        ],
    )
    _write(tmp / "feed.xml", feed)


def _neighbours(ctx: SiteContext) -> dict[str, tuple[Question | None, Question | None]]:
    ordered = sorted(
        ctx.rec.questions.values(), key=lambda q: (q.domain, q.batch_date, q.question_id)
    )
    return {
        q.question_id: (
            ordered[i - 1] if i > 0 and ordered[i - 1].domain == q.domain else None,
            ordered[i + 1] if i + 1 < len(ordered) and ordered[i + 1].domain == q.domain else None,
        )
        for i, q in enumerate(ordered)
    }


def _question_pages(ctx: SiteContext, env: Environment, tmp: Path) -> None:
    rec, now = ctx.rec, ctx.clock.now()
    qtpl = env.get_template("question.html")
    qtraces = traces_by_question(ctx.ledger)
    neighbours = _neighbours(ctx)
    rows = ByQuestion.of(rec)
    gate = _estimate_gate(REPO_ROOT / "evals" / "results")
    # Files are partitioned by *write* day, which can differ from the target day.
    outcomes = {
        row.record_id: path
        for path, row in ctx.ledger.iter_family("resolutions")
        if isinstance(row, Resolution | Void)
    }
    files = set(ctx.ledger.list_files())
    snaps: dict[tuple[str, date], dict[str, Any]] = {}
    for q in rec.questions.values():
        fs = sorted(rows.forecasts.get(q.question_id, []), key=lambda f: f.forecaster_id)
        sk = sorted(rows.skips.get(q.question_id, []), key=lambda s: s.forecaster_id)
        res_q = None if excluded(rec, q.question_id) else rec.resolutions.get(q.question_id)
        outcome = res_q or rec.voids.get(q.question_id)
        day = q.batch_date
        evidence = {
            "Question": layout.questions_path(day),
            "Morning inputs": f"{layout.snapshot_dir(q.domain, day)}/morning_context.json.gz",
            "Forecasts": layout.forecasts_path(day),
            "Player forecasts": layout.players_path(day),
            "Batch seal": layout.batch_seal_path(day),
            "Day seal": layout.day_seal_path(day),
            "Outcome": outcomes.get(outcome.record_id, "") if outcome else "",
        }
        _write(
            tmp / "questions" / f"{q.question_id}.html",
            qtpl.render(
                **ctx.head(f"questions/{q.question_id}.html", "questions/index.html"),
                title=plain_title(q),
                scores=question_scores(fs, None if res_q is None else res_q.outcome),
                q=q,
                forecasts=fs,
                evidence_files={k: v for k, v in evidence.items() if v in files},
                verified=ctx.rep.ok,
                official=ctx.start is not None and q.batch_date >= ctx.start,
                graph_samples=sample_links(rows, q),
                skips=sk,
                headline=COMMON_GROUP,
                resolution=res_q,
                void=rec.voids.get(q.question_id),
                before_lock=now < q.lock_time,
                traces=[{**t, "run": timeline(t)} for t in qtraces.get(q.question_id, [])],
                chart=_question_chart(ctx.ledger, snaps, q, res_q),
                what_if=threshold_tool(q, fs, gate),
                prev_q=neighbours[q.question_id][0],
                next_q=neighbours[q.question_id][1],
            ),
        )
