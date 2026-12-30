"""What the evidence pages show first (T654): findings, evaluation runs, weekly retraining and
backtests, each as names, one sentence and few rows. Every number is copied, none is judged anew.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Any

from arena.naming import DOMAIN_NAMES
from arena.scoring.boards import MIN_DAYS
from arena.scoring.findings import CONTRADICTED, Comparison, Finding
from arena.site.cards_page import headline_backtest
from arena.site.diffchart import diff_svg, reading, signed
from arena.site.plain import arm_name

#: Comparisons a chart of the findings page shows; the table in the fold has all of them.
CHART_ROWS = 5
#: Backtest cards with a comparison of the model, the base rate and "same as last time".
BACKTEST_STEMS = ("power", "attention", "markets")


def _row(c: Comparison) -> dict[str, Any]:
    iv = c.interval
    a, b = arm_name(c.a), arm_name(c.b)
    return {
        "label": f"{a} against {b}", "a": a, "other": c.a if c.b == "base_rate" else c.b,
        "diff": iv.estimate, "lo": iv.low, "hi": iv.high, "n": c.n,
        "kind": reading(iv.low, iv.high), "by": signed(iv.estimate),
        "span": f"{signed(iv.low)} to {signed(iv.high)}", "few": c.n < MIN_DAYS,
    }  # fmt: skip


def _sentence(key: str, rows: Sequence[dict[str, Any]], few: int) -> str:
    """How the comparisons that can be read came out, counted from the side all of them share."""
    if not rows:
        return "No comparison has enough questions to read yet."
    better, open_ = (sum(r["kind"] == k for r in rows) for k in ("better", "none"))
    if key == "H3":
        text = f"{better} of {len(rows)} forecasters scored better than the base rate."
    else:
        plural = "" if len(rows) == 1 else "s"
        text = f"{rows[0]['a']} scored better in {better} of {len(rows)} comparison{plural}."
    if open_:
        text += f" {open_} show{'s' if open_ == 1 else ''} no clear difference."
    if few:
        text += f" Not counted: {few} with fewer than {MIN_DAYS} questions."
    return text


def finding_views(findings: Sequence[Finding], headline: Sequence[str]) -> list[dict[str, Any]]:
    """Each hypothesis with its status as computed, a sentence and a chart of the comparisons that
    can be read, and whether the status rests only on comparisons with very few questions."""
    out = []
    for f in findings:
        rows = [_row(c) for c in f.comparisons]
        enough = [r for r in rows if not r["few"]]
        # H3 falls when a forecaster beats the base rate, the others when the first one loses
        against = "better" if f.key == "H3" else "worse"
        decisive = [r for r in rows if r["kind"] == against]
        # what speaks against the hypothesis first, then the headline forecasters
        shown = sorted(enough, key=lambda r: (r["kind"] != against, r["other"] not in headline))
        shown = shown[:CHART_ROWS]
        out.append(
            {
                "key": f.key, "text": f.text, "status": f.status, "note": f.note, "rows": rows,
                "sentence": _sentence(f.key, enough, len(rows) - len(enough)) if rows else "",
                "svg": diff_svg(shown, f"find-{f.key}", "better for the first name"),
                "shown": len(shown), "enough": len(enough),
                "thin": f.status == CONTRADICTED and all(r["few"] for r in decisive),
                "thin_n": max((r["n"] for r in decisive), default=0),
            }
        )  # fmt: skip
    return out


def run_rows(runs: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    """The evaluation runs with a title a reader understands and their lowest Brier score."""
    out = []
    for r in runs:
        words = r["golden"].replace(".jsonl", "").split("-")
        topics = [DOMAIN_NAMES[w] for w in words if w in DOMAIN_NAMES]
        scored = {k: m for k, m in r["metrics"].items() if m.get("brier") is not None}
        best = min(scored, key=lambda k: scored[k]["brier"], default=None)
        out.append(
            {
                **r,
                "topic": " and ".join(topics) or r["golden"],
                "best": arm_name(best) if best else None,
                "best_m": scored[best] if best else None,
            }
        )
    return out


def retrain_grid(timeline: Sequence[dict[str, Any]]) -> dict[str, Any]:
    """One row per topic and one column per week, oldest first: promoted or kept."""
    weeks = sorted({t["day"] for t in timeline})
    at = {(t["domain"], t["day"]): t for t in timeline}
    topics = sorted({t["domain"] for t in timeline})
    return {
        "weeks": weeks,
        "rows": [{"domain": d, "cells": [at.get((d, w)) for w in weeks]} for d in topics],
        "promoted": sum(bool(t["promoted"]) for t in timeline),
        "decisions": len(timeline),
    }


def backtest_boards(models_dir: Path | None) -> list[dict[str, Any]]:
    """The first table of each main model card, for the charts at the top of Backtests."""
    found = ((stem, headline_backtest(models_dir, stem)) for stem in BACKTEST_STEMS)
    return [{"domain": stem, **bt} for stem, bt in found if bt]
