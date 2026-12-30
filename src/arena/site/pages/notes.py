"""Six engineering notes (T578): Markdown in `arena/site/notes/`, facts filled in by code.

A note's text holds no data number of its own: every number comes from a `{placeholder}` that
`facts` computes from the ledger or a committed result file (I5), and
`tests/unit/test_notes.py` fails on a number typed into a note.
"""

from __future__ import annotations

import html
import json
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from markupsafe import Markup

from arena.analytics.readout import WINDOWS
from arena.config import Settings
from arena.llm.budget import CHARS_PER_TOKEN
from arena.naming import forecaster_name
from arena.scoring.findings import power_table
from arena.site.markdown import body_html
from arena.site.pages.context import REPO_ROOT, Pages, SiteContext
from arena.site.shaping import eval_runs, json_validity_change

NOTES_DIR = Path(__file__).resolve().parents[1] / "notes"


@dataclass(frozen=True)
class Note:
    """One note: its file, title, one-line summary and the steps of its diagram."""

    slug: str
    title: str
    summary: str
    steps: tuple[str, ...]


NOTES: tuple[Note, ...] = (
    Note(
        "ledger",
        "The ledger: forecast before truth",
        "Append-only files, a lock before the answer, and a hash chain anyone can verify.",
        ("Forecast written", "Validated, renamed", "Day sealed (hash)", "Chain to yesterday"),
    ),
    Note(
        "no-look-ahead",
        "No look-ahead: the as-of gateway",
        "One gateway decides what a forecaster may see, and tests where leakage hides.",
        ("Source value", "Availability time", "As-of gateway", "Every forecaster"),
    ),
    Note(
        "the-eval-that-caught-a-bug",
        "The evaluation that caught a silent bug",
        "A frozen golden set, a boring metric, and the output cap that cut answers in half.",
        ("Frozen golden set", "Same forecaster code", "Every metric recorded", "New version"),
    ),
    Note(
        "how-many-days",
        "How many days until we know",
        "Days, not questions, are the unit of evidence; the read-out is fixed in advance.",
        ("Daily differences", "Day-block bootstrap", "Holm correction", "Fixed read-out"),
    ),
    Note(
        "serving",
        "Serving in milliseconds, and the batching hypothesis that failed",
        "A load test with hypotheses written first; one Python process is the ceiling.",
        ("Client threads", "One uvicorn worker", "ONNX Runtime", "Latency per cell"),
    ),
    Note(
        "agent-budget",
        "Keeping an agent inside a budget",
        "Hard daily caps checked before each call, and a skip instead of a guess.",
        ("Today's usage", "Check before call", "Call or skip", "Usage on the ledger"),
    ),
)


def flow_svg(steps: tuple[str, ...], label: str, css: str = "note-flow") -> Markup:
    """A vertical flow of boxes joined by arrows, readable at phone width."""
    box_h, gap, width = 40, 22, 300
    height = len(steps) * box_h + (len(steps) - 1) * gap + 4
    parts = [
        f'<svg class="{css}" viewBox="0 0 {width} {height}" role="img" '
        f'aria-label="{html.escape(label)}: {html.escape(", then ".join(steps))}">'
    ]
    for i, step in enumerate(steps):
        y = 2 + i * (box_h + gap)
        parts.append(
            f'<rect x="10" y="{y}" width="280" height="{box_h}" rx="8" class="flow-box"/>'
            f'<text x="150" y="{y + 25}" text-anchor="middle" class="flow-text">'
            f"{html.escape(step)}</text>"
        )
        if i + 1 < len(steps):
            ay = y + box_h
            parts.append(
                f'<path d="M150 {ay + 2} V{ay + gap - 4} M144 {ay + gap - 10} L150 {ay + gap - 3} '
                f'L156 {ay + gap - 10}" class="flow-arrow"/>'
            )
    parts.append("</svg>")
    return Markup("".join(parts))  # noqa: S704


def _json(name: str) -> dict[str, Any]:
    path = REPO_ROOT / "evals" / "results" / name
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _late(ctx: SiteContext) -> int:
    rec = ctx.rec
    return sum(
        1
        for f in rec.forecasts
        if f.question_id in rec.questions and f.created_at >= rec.questions[f.question_id].lock_time
    )


def _record(ctx: SiteContext) -> dict[str, str]:
    rec = ctx.rec
    return {
        "questions": f"{len(rec.questions):,}",
        "forecasts": f"{len(rec.forecasts):,}",
        "skips": f"{len(rec.skips):,}",
        "days": str(len(ctx.batches)),
        "late": str(_late(ctx)),
        "verify": ctx.rep.summary(),
    }


def _eval(ctx: SiteContext) -> dict[str, str]:
    runs = eval_runs(ctx.settings.evals_dir)
    change = json_validity_change(runs) or {"before": "not measured", "after": "not measured"}
    oldest = min(runs, key=lambda r: str(r.get("created_at")), default={})
    cut = sum(
        int(m.get("stop_reasons", {}).get("max_tokens", 0))
        for m in oldest.get("metrics", {}).values()
    )
    return {
        **change,
        "runs": str(len(runs)),
        "golden": str(oldest.get("golden", "the golden set")),
        "max_tokens": str(cut),
    }


def _days(ctx: SiteContext) -> dict[str, str]:
    rows = power_table(ctx.rec.scored)
    if rows:
        lines = []
        for r in rows:
            need = r["need"]
            assert isinstance(need, dict)  # noqa: S101
            gaps = ", ".join(f"{v} days for {k}" for k, v in need.items() if v is not None)
            lines.append(
                f"{forecaster_name(str(r['a']))} against {forecaster_name(str(r['b']))}: "
                f"{gaps or 'not estimable yet'} (from {r['days']} days)"
            )
        power = "; ".join(lines) + "."
    else:
        power = "too few days to estimate yet."
    return {
        "power": power,
        "r1": str(WINDOWS["r1"]),
        "r2": str(WINDOWS["r2"]),
        "official_days": str(ctx.off_days),
    }


def serving_facts(ctx: SiteContext) -> dict[str, str]:
    """The load-test numbers of `serve-load-r1.json`, as text (empty when the file is missing)."""
    d = _json("serve-load-r1.json")
    if not d:
        return {}
    cell = {(c["mode"], c["clients"]): c for c in d["cells"]}
    return {
        "cores": str(d["hardware"]["cores"]),
        "measure_s": f"{d['measure_s']:g}",
        "batch": str(d["batch_size"]),
        "p95_single": f"{cell['single', 1]['p95_ms']:g}",
        "pps_single": str(cell["single", 1]["predictions_per_s"]),
        "model_ms": f"{d['model_ms_per_prediction']['single_ms']:g}",
        "pps_single4": str(cell["single", 4]["predictions_per_s"]),
        "pps_batch1": str(cell["batch", 1]["predictions_per_s"]),
        "pps_batch4": str(cell["batch", 4]["predictions_per_s"]),
        "p95_batch4": f"{cell['batch', 4]['p95_ms']:g}",
        "factor": f"{d['hypotheses']['H-S2']['value']:g}",
        "cold": f"{d['cold_start_s']:g}",
        "rule_s1": d["hypotheses"]["H-S1"]["rule"],
        "rule_s2": d["hypotheses"]["H-S2"]["rule"],
        "rule_s3": d["hypotheses"]["H-S3"]["rule"],
    }


def _budget(ctx: SiteContext) -> dict[str, str]:
    f = Settings.model_fields
    budget = sum(1 for s in ctx.rec.skips if s.reason_code == "budget_exhausted")
    return {
        "requests": f"{f['llm_max_requests_per_day'].default:,}",
        "tokens": f"{f['llm_max_tokens_per_day'].default:,}",
        "output": f"{f['llm_max_output_tokens'].default:,}",
        "tool_calls": str(f["agent_max_tool_calls"].default),
        "chars": str(CHARS_PER_TOKEN),
        "budget_skips": f"{budget:,}",
        "skips": f"{len(ctx.rec.skips):,}",
    }


FACTS: dict[str, Callable[[SiteContext], dict[str, str]]] = {
    "ledger": _record,
    "no-look-ahead": _record,
    "the-eval-that-caught-a-bug": _eval,
    "how-many-days": _days,
    "serving": serving_facts,
    "agent-budget": _budget,
}


def source(slug: str) -> str:
    """The Markdown of a note, with its placeholders."""
    return (NOTES_DIR / f"{slug}.md").read_text(encoding="utf-8")


def filled(ctx: SiteContext, note: Note) -> str | None:
    """The note's Markdown with every placeholder filled, or None when a fact is missing."""
    try:
        return source(note.slug).format_map(FACTS[note.slug](ctx))
    except KeyError:
        return None  # a result file is missing: the note is left out, never half-filled


def pages(ctx: SiteContext, tmp: Path) -> Pages:
    """`notes/index.html` and one page per note whose facts are available."""
    (tmp / "notes").mkdir(exist_ok=True)
    out: Pages = {}
    shown = []
    for note in NOTES:
        text = filled(ctx, note)
        if text is None:
            continue
        shown.append(note)
        out[f"notes/{note.slug}.html"] = (
            note.title,
            {
                "template": "note.html",
                "note": note,
                "body": Markup(body_html(text)),  # noqa: S704
                "diagram": flow_svg(note.steps, note.title),
                "words": len(text.split()),
            },
        )
    links = [None, *((f"{n.slug}.html", n.title) for n in shown), None]
    for i, note in enumerate(shown):
        title, values = out[f"notes/{note.slug}.html"]
        out[f"notes/{note.slug}.html"] = (title, {**values, "prev": links[i], "next": links[i + 2]})
    out["notes/index.html"] = ("Engineering notes", {"notes": shown})
    return out
