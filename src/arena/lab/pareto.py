# ruff: noqa: E501
"""Cost-quality Pareto frontier over the committed evaluation runs (T499).

Every point is one variant of one `evals/results/eval-*.json` run: its Brier and its US$ per
1,000 answered questions. Points are only compared when they were measured on the same frozen
question set (same golden sha256 and same number of items), so a cheap arm tested on easy
questions never "dominates" an expensive arm tested on hard ones (I4). A point is on the
frontier when no other point of its group is at least as cheap and at least as good, and
strictly better in one of the two. Nothing is typed by hand (I5): every figure is copied
from a result file.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from arena.lab.results import LabResult

EXPERIMENT = "pareto"


@dataclass(frozen=True)
class Point:
    """One variant of one run on one question set."""

    group: str  # "<golden file>, n=<items>"
    golden_sha256: str
    variant: str
    model: str | None
    n: int
    answered: int
    brier: float
    cost_per_1k: float
    source: str  # result file name
    created_at: str


def load_points(results_dir: Path) -> tuple[list[Point], list[str]]:
    """Points from `eval-*.json` (newest run per group, variant and model) and a list of the
    variants left out because the run recorded no cost or no answered question."""
    best: dict[tuple[str, str, str | None], Point] = {}
    skipped: list[str] = []
    for path in sorted(results_dir.glob("eval-*.json")):
        doc = json.loads(path.read_text(encoding="utf-8"))
        sha = str(doc.get("golden_sha256", ""))
        n_items = int(doc.get("n_items", 0))
        group = f"{doc.get('golden', '?')}, n={n_items}"
        for variant, m in doc.get("metrics", {}).items():
            answered = int(m.get("answered") or 0)
            cost = m.get("cost_usd")
            if m.get("brier") is None or not answered or cost is None:
                skipped.append(f"{path.name}:{variant}")
                continue
            p = Point(
                group, sha, variant, m.get("model"), int(m.get("n") or 0), answered,
                float(m["brier"]), float(cost) / answered * 1000, path.name,
                str(doc.get("created_at", "")),
            )  # fmt: skip
            key = (f"{sha}|{n_items}", variant, p.model)
            if key not in best or p.created_at >= best[key].created_at:
                best[key] = p
    return sorted(
        best.values(), key=lambda p: (p.group, p.cost_per_1k, p.brier, p.variant)
    ), skipped


def frontier(points: list[Point]) -> set[Point]:
    """The Pareto-efficient points, computed within each group (lower is better on both axes)."""
    out: set[Point] = set()
    for g in {p.group + p.golden_sha256 for p in points}:
        pts = [p for p in points if p.group + p.golden_sha256 == g]
        for p in pts:
            dominated = any(
                q is not p
                and q.cost_per_1k <= p.cost_per_1k
                and q.brier <= p.brier
                and (q.cost_per_1k < p.cost_per_1k or q.brier < p.brier)
                for q in pts
            )
            if not dominated:
                out.add(p)
    return out


def scatter_svg(points: list[Point], on: set[Point], width: int = 640, height: int = 360) -> str:
    """A small scatter plot of one group's points (cost on x, Brier on y); frontier points filled."""
    if not points:
        return ""
    xs = [p.cost_per_1k for p in points]
    ys = [p.brier for p in points]
    x0, x1 = min(xs), max(xs) or 1.0
    y0, y1 = min(ys), max(ys)
    pad = 48

    def sx(v: float) -> float:
        return pad + (v - x0) / ((x1 - x0) or 1.0) * (width - 2 * pad)

    def sy(v: float) -> float:
        return height - pad - (v - y0) / ((y1 - y0) or 1.0) * (height - 2 * pad)

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" role="img" '
        'aria-label="Cost against Brier score, one point per variant">',
        f'<line x1="{pad}" y1="{height - pad}" x2="{width - pad}" y2="{height - pad}" stroke="currentColor"/>',
        f'<line x1="{pad}" y1="{pad}" x2="{pad}" y2="{height - pad}" stroke="currentColor"/>',
        f'<text x="{width / 2}" y="{height - 10}" text-anchor="middle" font-size="12" fill="currentColor">US$ per 1,000 answered (lower is cheaper)</text>',
        f'<text x="14" y="{height / 2}" font-size="12" fill="currentColor" transform="rotate(-90 14 {height / 2})" text-anchor="middle">Brier (lower is better)</text>',
    ]
    for p in points:
        cx, cy = sx(p.cost_per_1k), sy(p.brier)
        fill = "currentColor" if p in on else "none"
        parts.append(
            f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="5" fill="{fill}" stroke="currentColor"/>'
        )
        # A label that would leave the picture on the right is put left of its point (T556).
        right = cx + 8 + 6.6 * len(p.variant) > width
        lx, anchor = (cx - 8, "end") if right else (cx + 8, "start")
        parts.append(
            f'<text x="{lx:.1f}" y="{cy + 4:.1f}" font-size="11" fill="currentColor" '
            f'text-anchor="{anchor}">{p.variant}</text>'
        )
    parts.append("</svg>")
    return "\n".join(parts)


def to_lab_result(points: list[Point], skipped: list[str], created_at: datetime) -> LabResult:
    """The stored result: one row per point, a frontier flag, the groups named in the notes."""
    on = frontier(points)
    metrics: dict[str, dict[str, float | int | str | None]] = {}
    for p in points:
        metrics[f"{p.group} / {p.variant}"] = {
            "n": p.answered,
            "brier": round(p.brier, 6),
            "cost_usd_per_1k_answered": round(p.cost_per_1k, 4),
            "on_frontier": "yes" if p in on else "no",
        }
    groups = sorted({p.group for p in points})
    return LabResult(
        experiment=EXPERIMENT,
        title="Cost against quality: which arms are not beaten on both",
        created_at=created_at.isoformat(),
        why="Teams tune agents for cost and quality together and keep the Pareto-efficient "
        "configurations. (openai-cookbook-cost-quality)",
        dataset_sha256={p.group: p.golden_sha256 for p in points},
        card="docs/lab/pareto.md",
        metrics=metrics,
        notes=[
            f"{len(on)} of {len(points)} points are on a frontier; points are compared only within "
            f"the same question set ({len(groups)} sets).",
            "Cost is the run's cost divided by answered questions, from the run's own token counts and "
            "the price table at the time. Points left out for lack of a cost or answers: "
            f"{len(skipped)}.",
        ],
        limits=[
            "Brier on a few dozen to a few hundred questions has wide intervals; a point on the "
            "frontier is not shown to be better than its neighbours.",
            "Evaluation runs, not the live record (I4). Prices of other days may differ.",
        ],
    )


def card_extra(points: list[Point], on: set[Point]) -> dict[str, Any]:
    """Points per group, for the SVG files (one chart per group)."""
    out: dict[str, Any] = {}
    for g in sorted({p.group for p in points}):
        pts = [p for p in points if p.group == g]
        out[g] = scatter_svg(pts, {p for p in pts if p in on})
    return out
