"""Four role pages for people who hire (T580): what the role asks for, and where this project
shows it, with a number, a page and the code for each row.

Row wording follows the job postings read on 2026-12-15 (`docs/SOURCES.md`). Every number is
computed here from the ledger or a committed result file (I5); a row whose number, page or code
is missing is left out rather than shown with a gap.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from arena.analytics.readout import WINDOWS
from arena.config import Settings
from arena.layers import LAYERS
from arena.ops.weekly import summaries as weekly_summaries
from arena.scoring.findings import power_table
from arena.site.cards_page import headline_backtest
from arena.site.chatpack import _estimate_gate
from arena.site.industry import mirror_rows
from arena.site.llm_obs import load_spans, totals, usage_rows
from arena.site.ops_status import source_freshness
from arena.site.pages.context import REPO_ROOT, Pages, SiteContext
from arena.site.pages.notes import NOTES, serving_facts
from arena.site.recruiters import (
    ROLE_PATHS,
    engine_sim_numbers,
    hero_result,
    measured_numbers,
    role_cards,
)
from arena.site.shaping import eval_runs, json_validity_change, question_href, version_changelog
from arena.site.what_if import threshold_tool


@dataclass(frozen=True)
class Row:
    """One line of a role table: what the role asks, the sentence, the number key, links."""

    asks: str
    shown: str
    number: str
    page: str
    code: str


@dataclass(frozen=True)
class Role:
    """A role page."""

    href: str
    name: str
    line: str
    intro: str
    rows: tuple[Row, ...]
    dives: tuple[str, ...]
    cards: tuple[str, ...]
    differently: tuple[str, ...]
    ask_me: tuple[str, ...]


ROLES: tuple[Role, ...] = (
    Role(
        "for-ai-engineer.html",
        "AI engineer",
        "Evaluation, cost and agents inside a budget.",
        "AI engineer postings ask for someone who owns an evaluation loop, knows what each call "
        "costs and keeps agents inside limits. This is where the project shows each of those.",
        (
            Row("An evaluation loop that catches regressions",
                "A frozen golden set replays the AI forecasters; it caught answers cut off by an "
                "output cap.", "json_change", "evals.html", "src/arena/evals/run.py"),
            Row("Cost, tokens and latency per call",
                "Every model call is a span with tokens, latency and list-price cost, exported "
                "as OpenTelemetry.", "tokens_per_call", "llm.html", "src/arena/site/llm_obs.py"),
            Row("Hard budgets, no silent fallback",
                "Daily caps are checked before each call; running out is a recorded skip.",
                "request_cap", "status.html", "src/arena/llm/budget.py"),
            Row("Agents with tools inside a harness",
                "The agent's tool calls are limited by the harness, not the prompt; tool text is "
                "data.", "tool_calls", "llm-engineering.html", "src/arena/agent/forecaster.py"),
            Row("Prompt and model versioning",
                "Model, prompt and caps are part of each forecaster's version string, shown on "
                "the site.", "versions", "methods.html", "src/arena/forecasters/registry.py"),
        ),
        ("the-eval-that-caught-a-bug", "agent-budget"),
        ("AI engineering", "LLM inference", "Evaluation engineering"),
        (
            "Build the golden set wider earlier: one topic and a small sample can show a broken "
            "path, not a small gain in skill.",
            "Record the stop reason in the live spans from the start, not only in evaluations.",
            "Put a cost-per-forecast budget next to the daily cap, so an expensive forecaster "
            "is visible before it reaches the cap.",
        ),
        (
            "How would you tell a better prompt from a lucky week?",
            "Where would you put an LLM-as-judge here, and how would you check the judge?",
            "What would you cache first, and how would you measure it?",
        ),
    ),
    Role(
        "for-ml-engineer.html",
        "ML engineer",
        "Serving, leakage control, retraining and monitoring.",
        "ML engineer postings ask for models in production: low latency, no leakage, retraining "
        "that cannot quietly make things worse, and monitoring. This is where the project shows "
        "each of those.",
        (
            Row("Low-latency serving, measured under load",
                "The power model is served from ONNX Runtime; a load test with hypotheses "
                "written first.", "serving_p95", "notes/serving.html", "scripts/serve_load.py"),
            Row("No leakage between training and forecast time",
                "All forecaster data goes through one as-of gateway; the ledger refuses late "
                "forecasts.", "late", "notes/no-look-ahead.html", "src/arena/domains/base.py"),
            Row("Retraining with promotion by rule",
                "A weekly job retrains champion and challengers and promotes only by a written "
                "rule.", "weekly_runs", "experiments.html", "src/arena/ops/weekly.py"),
            Row("Backtests kept apart from the live record",
                "A year of replayed days, labelled as backtests everywhere.", "backtest_days",
                "backtests.html", "src/arena/backtest/"),
            Row("Monitoring of sources, runs and models",
                "The status page checks data freshness, run times, budgets and model health.",
                "sources", "status.html", "src/arena/ops/health.py"),
        ),
        ("serving", "no-look-ahead"),
        ("ML and MLOps", "Models from scratch"),
        (
            "Serve with several worker processes from the start; one Python process was the "
            "ceiling in the load test.",
            "Write the availability time into every source adapter on day one, not after the "
            "first backtest.",
            "Track feature drift per input, not only score drift, so a broken source shows up "
            "before the score does.",
        ),
        (
            "Which part of this would break first at a hundred times the questions?",
            "How would you roll back a promoted model, and what would trigger it?",
            "Where would a feature store help here, and where would it not?",
        ),
    ),
    Role(
        "for-data-scientist.html",
        "Data scientist",
        "Pre-registration, intervals, calibration and SQL.",
        "Data scientist postings ask for sound statistics, experiment design and analysis that "
        "ends in a recommendation. This is where the project shows each of those.",
        (
            Row("Experiment design written before the data",
                "The read-out of the live record is pre-registered with fixed windows.",
                "windows", "findings.html", "src/arena/analytics/readout.py"),
            Row("Uncertainty that respects correlation",
                "Day-block bootstrap intervals and paired tests on the same questions.",
                "power", "findings.html", "src/arena/scoring/stats.py"),
            Row("Calibration, not only accuracy",
                "Reliability diagrams and a Murphy decomposition for every forecaster.",
                "scored", "calibration.html", "src/arena/scoring/stats.py"),
            Row("A recommendation in money",
                "What a better price forecast saves when it schedules a home battery, with an "
                "interval.", "euro", "value.html", "src/arena/decision/value.py"),
            Row("SQL on open data",
                "The whole record as Parquet and SQLite, with example queries and dbt models.",
                "sql", "data.html", "src/arena/analytics/sql.py"),
        ),
        ("how-many-days", "ledger"),
        ("Data science",),
        (
            "Register the read-out on day one; it was registered part-way through the first "
            "window, while the running scores were already public.",
            "Report effect sizes in the units a user cares about (euros, hours) next to Brier "
            "scores from the start.",
            "Plan the number of days with the power calculation before choosing the topics.",
        ),
        (
            "Which comparison would you add to the read-out, and what would it cost in power?",
            "How would you explain a Brier difference to someone who decides on budgets?",
            "When is a backtest good evidence, and when is it not?",
        ),
    ),
    Role(
        "for-software-engineer.html",
        "Software engineer",
        "An append-only ledger, restartable jobs, a dependency rule and CI.",
        "Software engineer postings ask for reliable systems, clean structure and tests. This is "
        "where the project shows each of those.",
        (
            Row("Data that cannot be rewritten",
                "An append-only, hash-chained ledger that anyone can verify.", "verify_s",
                "notes/ledger.html", "src/arena/ledger/store.py"),
            Row("Jobs that can run twice",
                "Every job is idempotent and writes through a temporary file and a rename.",
                "ledger_files", "status.html", "src/arena/ops/jobs.py"),
            Row("Structure enforced by a test",
                "Packages sit in layers; a test reads every import and fails on an upward one.",
                "layers", "stack.html", "src/arena/layers.py"),
            Row("An API with a load test",
                "FastAPI with typed responses, measured under load.", "serving_pps", "api.html",
                "src/arena/api/app.py"),
            Row("CI and safe releases",
                "Scheduled jobs run from a branch that moves only after CI is green.",
                "workflows", "status.html", ".github/workflows/promote.yml"),
            Row("Types and tests in numbers",
                "Strict mypy on the core packages, size limits in lint, and the counts measured "
                "from the code.", "quality", "stack.html", "scripts/quality_report.py"),
        ),
        ("ledger", "serving"),
        ("Cloud and platform",),
        (
            "Split the site build into page modules from the start; it grew into one long "
            "function before it was split.",
            "Enforce the dependency rule from the first commit; it was added after some upward "
            "imports had crept in.",
            "Share one setup step across workflows from the start.",
        ),
        (
            "What would you change to run this for a hundred users instead of one?",
            "Where would you use a database instead of files, and what would you lose?",
            "How would you test the scheduled jobs without waiting a day?",
        ),
    ),
)  # fmt: skip


@dataclass(frozen=True)
class Decision:
    """The design decision at the top of a role page."""

    title: str
    approach: str
    limit: str
    demo: str
    action: str
    code: str
    test: str
    metric: str


#: Per role page. The text was in `role.html` until T627.
DECISIONS: dict[str, Decision] = {
    "for-ai-engineer.html": Decision(
        "Catch a regression before deploying an agent",
        "I replayed a fixed set of prompts and measured which answers could be parsed"
        " on the first attempt. The evaluation exposed truncated responses.",
        "Valid JSON can still contain a bad estimate. I would test calibration "
        "separately on held-out topics.",
        "lab.html",
        "Compare fine-tuned models",
        "evals/run.py",
        "test_evals.py",
        "json_change",
    ),
    "for-ml-engineer.html": Decision(
        "Keep future observations out of training",
        "I required forecasts to use only observations available at the cutoff and "
        "evaluated candidate models on later days.",
        "A historical improvement may disappear in a new price regime. I would "
        "compare candidates across seasons before promotion.",
        "value.html",
        "Simulate a dispatch decision",
        "lab/tsfm",
        "test_tsfm_parity.py",
        "backtest_days",
    ),
    "for-data-scientist.html": Decision(
        "Compare forecasts on identical questions",
        "I paired models on the same questions and used day-level resampling to "
        "account for related outcomes.",
        "A small sample can hide a meaningful difference. I would estimate the "
        "observation period needed before adding a new comparison.",
        "data.html#sql-explorer",
        "Query the data",
        "scoring/stats.py",
        "test_scoring.py",
        "scored",
    ),
    "for-software-engineer.html": Decision(
        "Make every published forecast auditable",
        "I chose an append-only record and a verification pass that checks timestamps"
        " and the chain of hashes before publication.",
        "A valid chain alone cannot prove when every record first became public. I "
        "would add an independent timestamp witness.",
        "index.html#spotlight",
        "Inspect a locked forecast",
        "ledger/verify.py",
        "test_ledger_seal_verify.py",
        "late",
    ),
}


@dataclass(frozen=True)
class Try:
    """One thing a visitor can do now: the words and the address."""

    label: str
    href: str


#: "Try it in 90 seconds": the first link shows the project at its best for that role. `threshold`
#: and `mcp` stand for an address that is known only when the site is built.
TRIES: dict[str, tuple[Try, ...]] = {
    "for-ai-engineer.html": (
        Try("Watch an agent work", "llm-engineering.html#l-run"),
        Try("Ask a question", "ask.html#q=How+does+the+AI+agent+work%3F"),
        Try("Connect an AI client", "mcp"),
    ),
    "for-ml-engineer.html": (
        Try("Move the threshold", "threshold"),
        Try("Play today's round", "play.html"),
        Try("Model cards", "backtests.html"),
    ),
    "for-data-scientist.html": (
        Try("Play today's round", "play.html"),
        Try("Calibration", "calibration.html"),
        Try("How long until we know?", "findings.html#pw-title"),
    ),
    "for-software-engineer.html": (
        Try("Try to cheat the record", "guide.html#cheat"),
        Try("What breaks first", "case-study.html#cs-load"),
        Try("System status", "status.html"),
    ),
}


def tries_of(href: str, ready: set[str], special: dict[str, str]) -> list[Try]:
    """The links of one role that exist in this build: `ready` holds pages and `page#section`s."""
    out = []
    for t in TRIES[href]:
        address = special.get(t.href, t.href)
        page, _, part = address.partition("#")
        found = page in ready and (not part or "=" in part or address in ready)
        if found or address == special.get("threshold"):
            label = "Read the data as JSON" if address == "api.html" else t.label
            out.append(Try(label, address))
    return out


def newest_threshold(ctx: SiteContext) -> str | None:
    """The newest question page with the threshold tool."""
    gate = _estimate_gate(REPO_ROOT / "evals" / "results")
    by_q: dict[str, list[Any]] = {}
    for f in ctx.rec.forecasts:
        if f.forecaster_id == "ml":
            by_q.setdefault(f.question_id, []).append(f)
    asked = [ctx.rec.questions[i] for i in by_q if i in ctx.rec.questions]
    for q in sorted(asked, key=lambda q: (q.batch_date, q.question_id), reverse=True):
        tool = threshold_tool(q, by_q[q.question_id], gate)
        if tool and not tool["closed"]:
            return question_href(q.question_id) + "#what-if"
    return None


def _json(name: str) -> dict[str, Any]:
    try:
        data = json.loads((REPO_ROOT / "evals" / "results" / name).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def numbers(ctx: SiteContext) -> dict[str, str]:
    """Every number the role tables use, computed once per build."""
    rec, now = ctx.rec, ctx.clock.now()
    out: dict[str, str] = {}
    change = json_validity_change(eval_runs(ctx.settings.evals_dir))
    if change:
        out["json_change"] = f"first-try valid JSON {change['before']} → {change['after']}"
    tot = totals(usage_rows(load_spans(ctx.ledger)))
    if tot["calls"]:
        per = (tot["input_tokens"] + tot["output_tokens"]) / tot["calls"]
        out["tokens_per_call"] = f"{per:,.0f} tokens per call over {tot['calls']:,} calls"
    fields = Settings.model_fields
    out["request_cap"] = f"{fields['llm_max_requests_per_day'].default:,} requests a day"
    out["tool_calls"] = f"{fields['agent_max_tool_calls'].default} tool calls per question"
    out["versions"] = f"{len(version_changelog(rec))} forecaster versions on record"
    serving = serving_facts(ctx)
    if serving:
        out["serving_p95"] = f"p95 {serving['p95_single']} ms, one client"
        out["serving_pps"] = f"{serving['pps_single']} predictions per second"
    late = sum(
        1
        for f in rec.forecasts
        if f.question_id in rec.questions and f.created_at >= rec.questions[f.question_id].lock_time
    )
    out["late"] = f"{late} of {len(rec.forecasts):,} forecasts after the lock"
    out["weekly_runs"] = f"{len(weekly_summaries(ctx.ledger))} weekly runs on record"
    hero = hero_result(headline_backtest(ctx.settings.models_dir))
    if hero:
        out["backtest_days"] = f"{hero['days']} backtest days"
    out["sources"] = f"{len(source_freshness(rec, now))} data sources checked"
    out["windows"] = f"windows fixed at {WINDOWS['r1']} and {WINDOWS['r2']} official days"
    rows = power_table(rec.scored)
    need: list[int] = [
        int(r["need"][0.02])
        for r in rows
        if isinstance(r["need"], dict) and r["need"].get(0.02) is not None
    ]
    if need:
        out["power"] = f"{min(need)} days to see a 0.02 gap (best pair)"
    out["scored"] = f"{len(ctx.scored_view):,} scored forecasts"
    if ctx.value_page:
        b = ctx.value_page["rows"][1]
        out["euro"] = f"about {b['saving']:.0f} EUR a year, interval {b['ci']}"
    sql = (measured_numbers(ctx.settings.evals_dir) or {}).get("sql")
    if sql:
        out["sql"] = f"{sql['correct']} of {sql['n']} questions answered correctly in SQL"
    timing = _json("ledger-timing-r1.json")
    if timing:
        out["verify_s"] = f"{timing['seconds']['verify_chain']} s to verify the whole chain"
        out["ledger_files"] = f"{timing['ledger']['files']:,} ledger files, none rewritten"
    out["layers"] = f"{len(LAYERS)} layers, checked on every push"
    quality = REPO_ROOT / "docs" / "data" / "quality.json"
    if quality.is_file():
        q = json.loads(quality.read_text(encoding="utf-8"))
        out["quality"] = (
            f"{q['test_functions']:,} test functions; strict types on "
            f"{len(q['mypy_strict_modules'])} core packages"
        )
    wf = REPO_ROOT / ".github" / "workflows"
    if wf.is_dir():
        out["workflows"] = f"{len(list(wf.glob('*.yml')))} workflows"
    return out


def rows_of(role: Role, nums: dict[str, str], built: set[str]) -> list[dict[str, str]]:
    """The rows of a role table whose number, page and code all exist."""
    return [
        {"asks": r.asks, "shown": r.shown, "number": nums[r.number], "page": r.page, "code": r.code}
        for r in role.rows
        if r.number in nums and (r.page.split("#")[0] in built) and (REPO_ROOT / r.code).exists()
    ]


def try_links(ctx: SiteContext, ready: set[str]) -> dict[str, list[Try]]:
    """The links to try, per role page. `ready` holds the pages of this build and the
    `page#section` addresses that exist only in some builds."""
    special = {"mcp": "api.html#mcp" if ctx.settings.hf_namespace else "api.html"}
    if threshold := newest_threshold(ctx):
        special["threshold"] = threshold
    return {href: tries_of(href, ready | {"api.html#mcp"}, special) for href in TRIES}


def pages(ctx: SiteContext, tmp: Path, built: set[str], tries: dict[str, list[Try]]) -> Pages:
    """The four role pages."""
    nums = ctx.memo("role_numbers", lambda: numbers(ctx))
    notes = {n.slug: n for n in NOTES}
    cards = role_cards_all(ctx)
    out: Pages = {}
    for role in ROLES:
        out[role.href] = (
            f"For {role.name} roles",
            {
                "template": "role.html",
                "role": role,
                "decision": DECISIONS[role.href],
                "tries": tries[role.href],
                "numbers": nums,
                "rows": rows_of(role, nums, built),
                # a note is built only when its facts exist (not in the Docker image, which
                # has no docs/): link only notes that were built, like the table rows
                "dives": [
                    notes[s] for s in role.dives if s in notes and f"notes/{s}.html" in built
                ],
                "cards": [c for c in cards if c["role"] in role.cards],
                "facts": ctx.facts,
                "mirror": mirror_rows() if role.href == "for-ml-engineer.html" else [],
            },
        )
    return out


def role_cards_all(ctx: SiteContext) -> list[dict[str, Any]]:
    """The seven role cards (where to look, by area), each with a number and its code."""
    evals_dir, rec = ctx.settings.evals_dir, ctx.rec
    return role_cards(
        ROLE_PATHS,
        hero_result(headline_backtest(ctx.settings.models_dir)),
        json_validity_change(eval_runs(evals_dir)),
        {"questions": len(rec.questions), "forecasts": len(rec.forecasts)},
        engine_sim_numbers(evals_dir),
        measured_numbers(evals_dir),
        frozenset() if ctx.value_page else frozenset({"value.html"}),
    )
