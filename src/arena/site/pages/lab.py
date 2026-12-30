"""The experiments lab, the LLM evals and the LLM engineering page (T576)."""

from __future__ import annotations

from collections import Counter
from pathlib import Path
from typing import Any

from arena.lab.results import (
    BUDGET_LIMIT_USD,
    PLANNED,
    LabResult,
    budget_spent,
    grouped,
    lab_cards,
    load_lab_results,
    total_cost,
)
from arena.naming import FORECASTER_NAMES
from arena.site.agent_run import timeline
from arena.site.evidence_view import run_rows
from arena.site.featured import featured_five
from arena.site.lab_view import experiment_view
from arena.site.llm_obs import runs_with_tools, traces_by_question
from arena.site.pages.context import REPO_ROOT, Pages, SiteContext
from arena.site.plain import plain_note
from arena.site.shaping import agent_trace_of_day, eval_runs, experimental_live

#: Evaluation runs shown open on `evals.html`; older ones fold (T582).
OPEN_RUNS = 4
HEADLINE_AGENT = "agent"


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


def first_comparison(paired: list[dict[str, Any]]) -> tuple[str, str] | None:
    """The index line and verdict of an experiment: its first paired comparison with an
    interval, in words (T581). Lower Brier is better; `None` when it has no such row."""
    for p in paired:
        if "lo" not in p or "diff" not in p:
            continue
        if p["hi"] < 0:
            verdict = "better"
        elif p["lo"] > 0:
            verdict = "worse"
        else:
            verdict = "no clear difference"
        a, b = p.get("a", "candidate"), p.get("b", "current")
        line = (
            f"{a} against {b}: Brier difference {p['diff']:+.3f}, 95% interval "
            f"{p['lo']:+.3f} to {p['hi']:+.3f} over {p['n']} questions."
        )
        return line, verdict
    return None


def areas(lab_all: list[LabResult]) -> list[tuple[str, list[LabResult]]]:
    """The results by area, plus an "Other" area for any not named in `LAB_GROUPS`, so that
    every result file is on the site."""
    out = grouped(lab_all)
    seen = {r.experiment for _, rows in out for r in rows}
    rest = [r for r in lab_all if r.experiment not in seen]
    return [*out, ("Other", rest)] if rest else out


def verdict_counts(groups: list[tuple[str, list[dict[str, Any]]]]) -> list[tuple[str, int]]:
    """How many experiments of the index have each verdict, clear results first."""
    counts = Counter(row["verdict"] for _, rows in groups for row in rows)
    order = ("better", "worse", "no clear difference", "descriptive")
    return [(name, counts[name]) for name in order if counts[name]]


def index_rows(lab_all: list[LabResult]) -> list[tuple[str, list[dict[str, Any]]]]:
    """The lab index by area: name, verdict and first difference of every experiment."""
    out = []
    for area, rows in areas(lab_all):
        items = []
        for r in rows:
            found = first_comparison(r.paired)
            items.append(
                {
                    "experiment": r.experiment,
                    "title": r.title,
                    "diff": next((f"{p['diff']:+.3f}" for p in r.paired if "lo" in p), None)
                    if found
                    else None,
                    "verdict": found[1] if found else "descriptive",
                }
            )
        out.append((area, items))
    return out


def experiment_pages(
    cards: list[dict[str, Any]], lab_all: list[LabResult], decisions: dict[str, str]
) -> Pages:
    """One page per experiment, `lab/<id>.html`, with its full card (T581)."""
    by = {c["experiment"]: c for c in cards}
    out: Pages = {}
    for area, rows in areas(lab_all):
        near = [None, *((f"{r.experiment}.html", plain_note(r.title)) for r in rows), None]
        for i, (exp, title) in enumerate((r.experiment, r.title) for r in rows):
            out[f"lab/{exp}.html"] = (
                title,
                {
                    "template": "lab_experiment.html",
                    "r": by[exp],
                    "area": area,
                    "prev": near[i],
                    "next": near[i + 2],
                    "view": experiment_view(by[exp], decisions),
                    "description": by[exp]["why"],
                },
            )
    return out


def featured_run(ctx: SiteContext) -> dict[str, Any] | None:
    """The run shown on the LLM engineering page, and how usual its use of tools is (T625)."""
    traces = traces_by_question(ctx.ledger)
    run = agent_trace_of_day(traces, ctx.rec, ctx.answered_b)
    if run is None:
        return None
    day = run["question"].batch_date
    of_day = [t for q in ctx.by_batch[day] for t in traces.get(q.question_id, [])]
    every = [t for ts in traces.values() for t in ts]
    return {
        **run,
        "timeline": timeline(run["trace"]),
        "used_day": runs_with_tools(of_day, HEADLINE_AGENT),
        "used_all": runs_with_tools(every, HEADLINE_AGENT),
    }


def pages(ctx: SiteContext, tmp: Path) -> Pages:
    """`lab.html` (an index), `lab/<id>.html` per experiment, `evals.html` and, when its
    results exist, `llm-engineering.html`."""
    lab_all = load_lab_results(ctx.settings.evals_dir)
    cards = lab_svgs(lab_cards(lab_all), REPO_ROOT / "docs" / "lab")
    metrics = next((r.metrics for r in lab_all if r.experiment == "qlora-r1"), {})
    variants = {"base": "base_1_5b", "tuned": "qlora_1_5b", "ml": "ml", "rate": "base_rate"}
    replay = {k: metrics.get(f"{v} / test_all") for k, v in variants.items()}
    rows = ctx.llm_page["rows"] if ctx.llm_page else []
    out: Pages = {
        "evals.html": (
            "LLM evals",
            {"runs": run_rows(eval_runs(ctx.settings.evals_dir)), "open_runs": OPEN_RUNS},
        ),
        "lab.html": (
            "Experiments lab",
            {
                "count": len(lab_all),
                "replay": replay if all(replay.values()) else None,
                "featured": featured_five(lab_all),
                "groups": (groups := index_rows(lab_all)),
                "verdicts": verdict_counts(groups),
                "planned": PLANNED,
                "limit": BUDGET_LIMIT_USD,
                "spent": budget_spent(REPO_ROOT / "docs" / "project" / "LAB_BUDGET.md")
                or total_cost(lab_all),
                "live": experimental_live(ctx.rec, FORECASTER_NAMES),
            },
        ),
        **experiment_pages(cards, lab_all, {r["key"]: r["decision"] for r in rows}),
    }
    if ctx.llm_page is not None:
        values = {"llm": ctx.llm_page, "run": featured_run(ctx)}
        out["llm-engineering.html"] = ("LLM engineering", values)
    return out
