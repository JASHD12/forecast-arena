"""`arena site build`: render the static site from the ledger (SPEC 11).

Every number on the site is computed here from the ledger by code (integrity rule I5).
"""

from __future__ import annotations

import json
import re
import shutil
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

from jinja2 import Environment, PackageLoader, select_autoescape
from markupsafe import Markup

from arena.analytics.sql import (
    COLUMN_DOCS,
    column_types,
    export_parquet,
    export_sqlite,
    run_dbt_marts,
    run_queries,
)
from arena.analytics.sql import connect as sql_connect
from arena.clock import Clock
from arena.config import DEFAULT_REPO_URL, DEFAULT_SITE_URL
from arena.forecasters.catalog import status_of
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
from arena.ledger import Ledger
from arena.ledger.verify import verify
from arena.llm.otlp import otlp_names, write_otlp
from arena.models import Question
from arena.ops.jobs import LOCK as LOCK_TIME
from arena.ops.model_health import model_health
from arena.ops.official import STREAK, update_official_start
from arena.ops.weekly import summaries as weekly_summaries
from arena.scoring.boards import MIN_DAYS, all_boards, official, settling_rule
from arena.scoring.core import counts, excluded, load
from arena.scoring.findings import findings, power_table
from arena.site.api import ENDPOINTS, build_api
from arena.site.aws_page import load_page as load_aws_page
from arena.site.cards_page import challenger_backtests, headline_backtest, load_cards
from arena.site.charts import forest_svg, race_svg, series_class
from arena.site.chatpack import build_pack, write_pack
from arena.site.content import (
    AI_FORECASTERS,
    ATTRIBUTIONS,
    FEED_BATCHES,
    INFORMATION_SETS,
    NAV,
    NAV_MORE,
    PLACEHOLDER,
    RETIRED_FORECASTERS,
    SKIP_HELP,
)
from arena.site.featured import featured_five
from arena.site.forecast_audit import CHART_CLASS, lineage, load_case
from arena.site.forecast_audit import NAMES as AUDIT_NAMES
from arena.site.game import live_deck, practice_deck
from arena.site.industry import mirror_rows
from arena.site.llm_engineering import load_page as load_llm_page
from arena.site.llm_obs import (
    CACHE_READ_MULT,
    PRICE_SOURCE,
    load_spans,
    tool_use_rows,
    totals,
    traces_by_question,
    usage_rows,
)
from arena.site.matrices import MIN_N, head_to_head, heatmap
from arena.site.methods_content import LIMITATIONS, PRINCIPLES
from arena.site.ops_status import (
    latest_health,
    llm_usage,
    missed_days,
    parse_failures,
    players_state,
    run_start_times,
    source_freshness,
)
from arena.site.participation import participants, sample_links
from arena.site.profiles import profile
from arena.site.recruiters import (
    DEFAULT_ROLE,
    PROOFS,
    ROLE_PATHS,
    case_results,
    engine_sim_numbers,
    hero_result,
    load_experience,
    load_facts,
    measured_numbers,
    role_cards,
)
from arena.site.shaping import (
    _question_chart,
    _rows,
    _runs,
    agent_trace_of_day,
    anomaly_status,
    calibration_panels,
    contract_status,
    domain_stats,
    drift_badge,
    eval_runs,
    experimental_live,
    featured_row,
    grounding_rows,
    interval_coverage,
    json_validity_change,
    library_versions,
    live_versions,
    model_timeline,
    official_start,
    phase_line,
    pick_cards,
    question_href,
    question_scores,
    race_data,
    simple_markdown,
    split_outcomes,
    template_changelog,
    version_changelog,
)
from arena.site.standings import build_snapshot, render_svg
from arena.site.titles import FORECASTER_NAMES, domain_name, forecaster_name, plain_title
from arena.site.toc import FOLD_PAGES, TOC_PAGES, add_toc, mark_fold
from arena.site.topics import topic
from arena.site.typography import nowrap_dates
from arena.site.value_page import load_page as load_value_page

REPO_ROOT = Path(__file__).resolve().parents[3]


@dataclass(frozen=True)
class SiteResult:
    """What was built."""

    out_dir: Path
    pages: list[str]


START_RULE = (
    "The official record starts after five clean days in a row, and not before a start date "
    "the owner fixes in advance; until then results are shown but don't count "
    "towards headline scores."
)


def _env() -> Environment:
    env = Environment(
        loader=PackageLoader("arena.site", "templates"),
        autoescape=select_autoescape(["html", "xml"]),
        trim_blocks=True,
        lstrip_blocks=True,
    )
    env.globals.update(
        plain_title=plain_title,
        fname=forecaster_name,
        dname=domain_name,
        qhref=question_href,
        is_ai=lambda fid: fid in AI_FORECASTERS,
        race_svg=race_svg,
        forest_svg=forest_svg,
        series_class=series_class,
        all_names=FORECASTER_NAMES,
        audit_names=AUDIT_NAMES,
        audit_class=CHART_CLASS,
    )
    # T556: one number format on every page (scores to 3 decimals).
    env.filters.update(score=fmt_score, signed=fmt_signed, plain_ids=plain_ids)
    return env


def fmt_score(v: float | None) -> str:
    """A Brier, log or calibration score for display: 3 decimals, "–" when missing."""
    return "–" if v is None else f"{v:.3f}"


def fmt_signed(v: float | None) -> str:
    """A score difference for display: sign and 3 decimals, "–" when missing."""
    return "–" if v is None else f"{v:+.3f}"


def plain_ids(text: str) -> str:
    """Replace forecaster ids in a sentence by their display names (longest id first)."""
    for fid in sorted(FORECASTER_NAMES, key=len, reverse=True):
        text = re.sub(rf"(?<![\w-]){re.escape(fid)}(?![\w-])", FORECASTER_NAMES[fid], text)
    return text


def _https_origin(url: str | None) -> str | None:
    """`https://host` of an endpoint URL, or None when it is empty or not HTTPS (fail closed)."""
    from urllib.parse import urlparse

    if not url:
        return None
    u = urlparse(url)
    return f"https://{u.netloc}" if u.scheme == "https" and u.netloc else None


def _authorship() -> dict[str, Any] | None:
    """Counts from docs/data/authorship.json (T542), or None when the file is absent."""
    path = REPO_ROOT / "docs" / "data" / "authorship.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def build_site(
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
) -> SiteResult:
    """Render every page into `out_dir` (built aside, then moved into place)."""
    rec = load(ledger)
    rep = verify(ledger)
    audit_case = load_case(audit_dir)
    by_batch: dict[date, list[Question]] = {}
    for q in rec.questions.values():
        by_batch.setdefault(q.batch_date, []).append(q)
    batches = sorted(by_batch)
    latest_b = batches[-1] if batches else None
    prev_b = batches[-2] if len(batches) > 1 else None
    latest, fids = (
        _rows(sorted(by_batch[latest_b], key=lambda q: q.question_id), rec, clock.now())
        if latest_b
        else ([], [])
    )
    previous, _ = (
        _rows(sorted(by_batch[prev_b], key=lambda q: q.question_id), rec, clock.now())
        if prev_b
        else ([], [])
    )
    content = content_dir or Path("site_content")

    def read_content(name: str) -> Markup | None:
        path = content / name
        if not path.is_file():
            return None
        text = path.read_text(encoding="utf-8")
        if PLACEHOLDER in text:  # an unfinished draft is never published
            return None
        return simple_markdown(text)

    start_s = official_start(ledger)
    decision = update_official_start(ledger, clock.now(), official_not_before, write=False)
    start = date.fromisoformat(start_s) if start_s else None
    off = official(rec.scored, start)
    rehearsal = [s for s in rec.scored if start is None or s.batch_date < start]
    off_days = len({s.batch_date for s in off})
    domains = sorted({q.domain for q in rec.questions.values()})
    headline = all_boards(off, domains, off_days, settling_rule(rec.scored, start))
    rehearsal_boards = all_boards(rehearsal, domains)
    llm_page = load_llm_page(evals_dir, None)
    aws_page = load_aws_page()
    value_page = load_value_page()
    common = {
        "nav": tuple(x for x in NAV if value_page or x[0] != "value.html"),
        "llm_page_available": llm_page is not None,
        "has_aws_page": aws_page is not None,
        "has_value_page": value_page is not None,
        "nav_more": tuple(
            x
            for x in NAV_MORE
            if (audit_case or x[0] != "audit.html")
            and (llm_page or x[0] != "llm-engineering.html")
            and (aws_page or x[0] != "aws.html")
        ),
        "root": "",
        "attributions": ATTRIBUTIONS,
        "built_at": clock.now().strftime("%Y-%m-%d %H:%M UTC"),
        "official_start": start_s,
        "start_rule": phase_line(decision, STREAK, official_not_before, START_RULE),
        "qhref": question_href,
        "plain_title": plain_title,
        "fname": forecaster_name,
        "has_crypto": any(q.domain == "crypto" for q in rec.questions.values()),
        "dname": domain_name,
        "site_url": site_url.rstrip("/") + "/",
        "repo_url": DEFAULT_REPO_URL,
        "dashboard_url": dashboard_url,
        "participants": participants(rec),
    }
    archive = sorted(
        rec.questions.values(), key=lambda q: (q.batch_date, q.question_id), reverse=True
    )
    all_spans = load_spans(ledger)
    urows = usage_rows(all_spans)
    otlp_files = otlp_names(all_spans)
    runs_w = weekly_summaries(ledger)
    game = {"live": live_deck(rec), "practice": practice_deck(golden_path)}
    info = {fid: (sees, cadence) for fid, sees, cadence in INFORMATION_SETS}
    mfids = sorted({s.forecaster_id for s in (off if off else rehearsal)})
    changelog = version_changelog(rec)
    fids = sorted({f.forecaster_id for f in rec.forecasts} | {s.forecaster_id for s in rec.skips})
    profiles = [profile(fid, rec, FORECASTER_NAMES, changelog, urows, info) for fid in fids]
    cards = load_cards(models_dir)
    card_stems = {card["stem"] for card in cards}
    for p in profiles:
        p["cards"] = [(label, path) for label, path in p["cards"] if Path(path).stem in card_stems]
    game_payload = json.dumps({**game, "names": FORECASTER_NAMES}, sort_keys=True)
    # A JSON data block is never executed; "</" is escaped so it cannot end the element.
    game_json = Markup(game_payload.replace("</", "<\\/"))
    lab_all = load_lab_results(evals_dir)
    pages: dict[str, tuple[str, dict[str, Any]]] = {
        "index.html": (
            "Home",
            {
                "race": race_data(off if off else rehearsal),
                "race_scope": "official record" if off else "rehearsal days",
                "featured": featured_row(latest),
                "skip_help": SKIP_HELP,
                "topics": domain_stats(rec),
                "forecast_count": len(rec.forecasts),
                "ml_live": any(f.forecaster_id == "ml" for f in rec.forecasts),
                "backtest": headline_backtest(models_dir),
                "agent_card": agent_trace_of_day(traces_by_question(ledger), rec, latest_b),
                "days_live": len(batches),
                "counts": counts(rec),
                "verify_ok": rep.ok,
                "verify_summary": rep.summary(),
                "latest_batch": latest_b,
                "no_batch_today": bool(
                    latest_b and latest_b < clock.now().date() and clock.now().time() >= LOCK_TIME
                ),
                "latest": latest,
                # questions are published the evening before; the morning run writes forecasts
                "awaiting_forecasts": bool(latest) and not any(r["pn"] for r in latest),
                "cards": pick_cards(latest),
                "outcomes": split_outcomes(previous),
                # a retired forecaster is listed only while the latest batch has its rows
                "forecasters": [
                    f
                    for f in fids
                    if f not in RETIRED_FORECASTERS or any(f in r["pn"] for r in latest)
                ],
                "previous_batch": prev_b,
                "previous": previous,
                "headline": headline[0],
                "rehearsal_board": rehearsal_boards[0],
                "official_days": off_days,
            },
        ),
        "leaderboard.html": (
            "Leaderboard",
            {
                "headline": headline,
                "rehearsal": rehearsal_boards,
                "official_days": off_days,
                "heat": heatmap(off if off else rehearsal, mfids, domains),
                "h2h": head_to_head(off if off else rehearsal, mfids),
                "matrix_scope": "official record" if off else "rehearsal days",
                "min_n": MIN_N,
                "experimental": experimental_live(rec, FORECASTER_NAMES),
            },
        ),
        "calibration.html": (
            "Calibration",
            {
                "panels": calibration_panels(off if off else rehearsal),
                "scope": "official record" if off else "rehearsal days (not the official record)",
            },
        ),
        "questions/index.html": (
            "Questions",
            {"archive": archive, "rec": rec, "domains": domains, "current": None},
        ),
        "guide.html": ("Guide", {}),
        "stack.html": (
            "Tech stack",
            {
                "libraries": library_versions(),
                "proofs": PROOFS,
                "live": live_versions(rec),
                "weekly": weekly_summaries(ledger)[:1],
                "sim": engine_sim_numbers(evals_dir),
            },
        ),
        "privacy.html": (
            "Privacy",
            {
                "owner_privacy": read_content("privacy.md"),
                "ask_api_on": _https_origin(ask_api_url) is not None,
            },
        ),
        "imprint.html": (
            "Imprint",
            {"imprint": read_content("imprint.md") or read_content("legal.md")},
        ),
        "404.html": ("Page not found", {"base_href": site_url.rstrip("/") + "/"}),
        "findings.html": (
            "Findings",
            {
                "findings": findings(off, off_days),
                "human": read_content("findings.md"),
                "official_days": off_days,
                "min_days": MIN_DAYS,
                "power": power_table(rec.scored),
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
        "experiments.html": (
            "Experiments",
            {
                "runs": runs_w,
                "timeline": model_timeline(runs_w),
                "drift_badge": drift_badge,
                "challengers": challenger_backtests(models_dir),
            },
        ),
        "status.html": (
            "Status",
            {
                "counts": counts(rec),
                "runs": _runs(ledger),
                "skip_help": SKIP_HELP,
                "streak": decision,
                "streak_needed": STREAK,
                "missed": missed_days(
                    ledger, clock.now().date(), after_lock=clock.now().time() >= LOCK_TIME
                ),
                "health": latest_health(ledger),
                "usage": llm_usage(ledger, clock.now().date()),
                "token_cap": llm_token_cap,
                "parse": parse_failures(rec),
                "contracts": contract_status(ledger, rec),
                "anomaly": anomaly_status(ledger, rec),
                "health_rows": [
                    r
                    for r in model_health(
                        rec.scored,
                        sorted({x.forecaster_id for x in rec.scored}),
                        clock.now().date(),
                    )
                    if r.status != "too few"
                ],
                "interval": interval_coverage(rec),
                "grounding": grounding_rows(ledger, rec, clock.now().date(), FORECASTER_NAMES),
                "fresh": source_freshness(rec, clock.now()),
                "starts": run_start_times(ledger, clock.now().date()),
                "players": players_state(ledger, clock.now().date()),
                "now": clock.now(),
            },
        ),
        "llm.html": (
            "LLM observability",
            {
                "rows": urows,
                "total": totals(urows),
                "price_source": PRICE_SOURCE,
                "cache_read_mult": CACHE_READ_MULT,
                "otlp_files": otlp_files,
                "parse": parse_failures(rec),
                "tool_rows": tool_use_rows(
                    t for ts in traces_by_question(ledger).values() for t in ts
                ),
            },
        ),
        "evals.html": ("LLM evals", {"runs": eval_runs(evals_dir)}),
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
                "live": experimental_live(rec, FORECASTER_NAMES),
            },
        ),
        "backtests.html": ("Backtests", {"cards": cards}),
        "api.html": ("JSON API", {"endpoints": ENDPOINTS}),
        "de.html": (
            "Auf Deutsch",
            {
                "page_lang": "de",
                "audit": audit_case,
                "role_cards": role_cards(
                    ROLE_PATHS,
                    hero_result(headline_backtest(models_dir)),
                    json_validity_change(eval_runs(evals_dir)),
                    {"questions": len(rec.questions), "forecasts": len(rec.forecasts)},
                    engine_sim_numbers(evals_dir),
                    measured_numbers(evals_dir),
                    frozenset() if value_page else frozenset({"value.html"}),
                ),
                "k": {
                    "questions": len(rec.questions),
                    "forecasts": len(rec.forecasts),
                    "forecasters": len({f.forecaster_id for f in rec.forecasts}),
                },
            },
        ),
        "recruiters.html": (
            "For recruiters",
            {
                "personal": read_content("recruiters.md"),
                "value": value_page,
                "mirror": mirror_rows(),
                "facts": load_facts(content),
                "experience": load_experience(content),
                "default_role": DEFAULT_ROLE,
                "authorship": _authorship(),
                "audit": audit_case,
                "role_cards": role_cards(
                    ROLE_PATHS,
                    hero_result(headline_backtest(models_dir)),
                    json_validity_change(eval_runs(evals_dir)),
                    {"questions": len(rec.questions), "forecasts": len(rec.forecasts)},
                    engine_sim_numbers(evals_dir),
                    measured_numbers(evals_dir),
                    frozenset() if value_page else frozenset({"value.html"}),
                ),
                "hero": hero_result(headline_backtest(models_dir)),
                "backtest": headline_backtest(models_dir),
                "json_change": json_validity_change(eval_runs(evals_dir)),
                "k": {
                    "questions": len(rec.questions),
                    "forecasts": len(rec.forecasts),
                    "forecasters": len({f.forecaster_id for f in rec.forecasts}),
                    "days": len({q.batch_date for q in rec.questions.values()}),
                },
            },
        ),
        "case-study.html": (
            "Case study",
            {
                "board": headline[0] if headline[0].rows else rehearsal_boards[0],
                "official": bool(headline[0].rows),
                "start": start_s,
                "hero": hero_result(headline_backtest(models_dir)),
                "results": case_results(lab_all),
                "k": {"questions": len(rec.questions), "forecasts": len(rec.forecasts)},
            },
        ),
        "forecasters/index.html": ("Forecasters", {"profiles": profiles}),
        "topics/index.html": ("Topics", {"topics": [topic(d, rec) for d in domains]}),
        "play.html": (
            "Can you beat the AI?",
            {
                "players": players_state(ledger, clock.now().date()),
                "live": game["live"],
                "live_n": len(game["live"]),
                "practice_n": len(game["practice"]),
                "game_json": game_json,
            },
        ),
        "about.html": (
            "About",
            {"about": read_content("about.md"), "legal": read_content("legal.md")},
        ),
    }
    env = _env()
    con = sql_connect(rec)
    tmp = out_dir.with_name(out_dir.name + ".building")
    if tmp.exists():
        shutil.rmtree(tmp)
    (tmp / "static").mkdir(parents=True)
    (tmp / "questions").mkdir()
    (tmp / "forecasters").mkdir()
    (tmp / "topics").mkdir()
    (tmp / "data").mkdir(exist_ok=True)
    write_otlp(all_spans, tmp / "data" / "otlp")
    if rec.scored:  # the README's standings chart is this file, so it is as fresh as the site
        snap = build_snapshot(rec.scored, start, clock.now().date())
        (tmp / "standings.svg").write_text(render_svg(snap), encoding="utf-8")
    prof = REPO_ROOT / "docs" / "profile"  # the GitHub profile README links these SVGs
    if prof.is_dir():
        (tmp / "profile").mkdir()
        for svg in sorted(prof.glob("*.svg")):
            shutil.copyfile(svg, tmp / "profile" / svg.name)
    (tmp / "data" / "game.json").write_text(game_payload + "\n", encoding="utf-8")
    pages["data.html"] = (
        "Open data & SQL",
        {
            "files": export_parquet(con, tmp / "data"),
            "sqlite_bytes": export_sqlite(con, tmp / "data" / "record.sqlite"),
            "results": run_queries(con),
            "dictionary": COLUMN_DOCS,
            "types": column_types(),
            "marts": run_dbt_marts(con, marts_dir),
        },
    )
    if audit_case is not None:
        pages["audit.html"] = (
            "Forecast audit",
            {
                "audit": audit_case,
                "lineage": lineage(rec, "power-evening_gt-DE_LU-2026-11-17-v2"),
            },
        )
        ml_ctx = {**pages["recruiters.html"][1], "audience": "engineer"}
        pages["recruiters-ml.html"] = ("For recruiters: ML engineering", ml_ctx)
    # T543: the default page is for experienced hires; the working-student wording is a variant
    pages["recruiters-student.html"] = (
        "For recruiters: working student",
        {**pages["recruiters.html"][1], "audience": "student"},
    )
    ask_origin = _https_origin(ask_api_url)
    pages["ask.html"] = (
        "Ask the Arena",
        {"ask_api_url": ask_api_url if ask_origin else None, "ask_api_origin": ask_origin},
    )
    if llm_page is not None:
        pages["llm-engineering.html"] = ("LLM engineering", {"llm": llm_page})
    if aws_page is not None:
        pages["aws.html"] = ("Cloud (AWS)", {"aws": aws_page})
    if value_page is not None:
        pages["value.html"] = ("What a forecast is worth in euros", {"value": value_page})
        (tmp / "data" / "decision-value-r1-days.json").write_bytes(
            value_page["days_source"].read_bytes()
        )
        for name, src in ((value_page.get("tsfm") or {}).get("files") or {}).items():
            (tmp / "data" / name).write_bytes(src.read_bytes())
    for name, (title, ctx) in pages.items():
        root = "../" if "/" in name else ""
        nav_page = "questions/index.html" if name == "questions/index.html" else name
        html_text = env.get_template(name.replace("/", "_")).render(
            title=title, page=nav_page, **{**common, "root": root}, **ctx
        )
        if name in TOC_PAGES:
            html_text = add_toc(html_text)
        if name in FOLD_PAGES:
            html_text = mark_fold(html_text)
        (tmp / name).write_text(html_text, encoding="utf-8")
    itpl = env.get_template("questions_index.html")
    for dom in domains:
        html_text = itpl.render(
            title=f"Questions: {domain_name(dom)}",
            page="questions/index.html",
            **{**common, "root": "../"},
            archive=[q for q in archive if q.domain == dom],
            rec=rec,
            domains=domains,
            current=dom,
        )
        (tmp / "questions" / f"topic-{dom}.html").write_text(html_text, encoding="utf-8")
    feed = env.get_template("feed.xml").render(
        **common,
        updated=clock.now().strftime("%Y-%m-%dT%H:%M:%SZ"),
        batches=[
            (b, sorted(by_batch[b], key=lambda q: q.question_id))
            for b in reversed(batches[-FEED_BATCHES:])
        ],
    )
    (tmp / "feed.xml").write_text(feed, encoding="utf-8")
    qtpl = env.get_template("question.html")
    qtraces = traces_by_question(ledger)
    ordered = sorted(rec.questions.values(), key=lambda q: (q.domain, q.batch_date, q.question_id))
    neighbours = {
        q.question_id: (
            ordered[i - 1] if i > 0 and ordered[i - 1].domain == q.domain else None,
            ordered[i + 1] if i + 1 < len(ordered) and ordered[i + 1].domain == q.domain else None,
        )
        for i, q in enumerate(ordered)
    }
    snaps: dict[tuple[str, date], dict[str, Any]] = {}
    for q in rec.questions.values():
        fs = sorted(
            (f for f in rec.forecasts if f.question_id == q.question_id),
            key=lambda f: f.forecaster_id,
        )
        sk = sorted(
            (s for s in rec.skips if s.question_id == q.question_id), key=lambda s: s.forecaster_id
        )
        res_q = None if excluded(rec, q.question_id) else rec.resolutions.get(q.question_id)
        html_text = qtpl.render(
            title=plain_title(q),
            scores=question_scores(fs, None if res_q is None else res_q.outcome),
            page="questions/index.html",
            **{**common, "root": "../"},
            q=q,
            forecasts=fs,
            graph_samples=sample_links(rec, q),
            skips=sk,
            resolution=res_q,
            void=rec.voids.get(q.question_id),
            before_lock=clock.now() < q.lock_time,
            traces=qtraces.get(q.question_id, []),
            chart=_question_chart(ledger, snaps, q, res_q),
            prev_q=neighbours[q.question_id][0],
            next_q=neighbours[q.question_id][1],
        )
        (tmp / "questions" / f"{q.question_id}.html").write_text(html_text, encoding="utf-8")
    ftpl = env.get_template("forecaster.html")
    for p in profiles:
        html_text = ftpl.render(
            title=forecaster_name(p["fid"]),
            page="forecasters/index.html",
            **{**common, "root": "../"},
            p=p,
        )
        (tmp / "forecasters" / f"{p['fid']}.html").write_text(html_text, encoding="utf-8")
    head_all = [
        b
        for b in (headline if off else rehearsal_boards)
        if b.kind == "all" and b.domain == "overall"
    ]
    build_api(
        tmp,
        rec,
        head_all[0] if head_all else None,
        "official" if off else "rehearsal",
        clock.now(),
        question_href,
        (headline if off else rehearsal_boards)[0],
    )
    ttpl = env.get_template("topic.html")
    scope = "official record" if off else "rehearsal days"
    for dom in domains:
        boards_d = [b for b in (headline if off else rehearsal_boards) if b.domain == dom]
        html_text = ttpl.render(
            title=domain_name(dom),
            page="topics/index.html",
            **{**common, "root": "../"},
            t=topic(dom, rec),
            boards=boards_d,
            scope=scope,
            race=race_data([s for s in (off if off else rehearsal) if s.domain == dom]),
        )
        (tmp / "topics" / f"{dom}.html").write_text(html_text, encoding="utf-8")
    for page_file in tmp.rglob("*.html"):
        page_file.write_text(nowrap_dates(page_file.read_text(encoding="utf-8")), encoding="utf-8")
    pack = build_pack(
        rec,
        list(headline if off else rehearsal_boards),
        phase_line(decision, STREAK, official_not_before, START_RULE),
        REPO_ROOT,
        clock.now().date(),
    )
    write_pack(pack, tmp)
    static = Path(__file__).parent / "static"
    for f in static.iterdir():
        if f.is_dir():
            shutil.copytree(f, tmp / "static" / f.name)
        else:
            shutil.copy(f, tmp / "static" / f.name)
    (tmp / ".nojekyll").write_text("", encoding="utf-8")
    if out_dir.exists():
        shutil.rmtree(out_dir)
    tmp.rename(out_dir)
    return SiteResult(out_dir, sorted(pages))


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
