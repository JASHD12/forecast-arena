"""`arena vision`: draw and re-check the charts a vision forecaster sees (T411)."""

from __future__ import annotations

import gzip
import json
from datetime import date
from pathlib import Path
from typing import Any

import click

from arena.cli import Ctx, main
from arena.ledger import layout
from arena.models import Question


@main.group()
def vision() -> None:
    """Chart images drawn from the as-of context (no network)."""


def _snapshot(obj: Ctx, domain: str, day: date) -> dict[str, Any]:
    rel = f"{layout.snapshot_dir(domain, day)}/morning_context.json.gz"
    if not obj.ledger.exists(rel):
        return {}
    data: dict[str, Any] = json.loads(gzip.decompress(obj.ledger.read_bytes(rel)))
    return data


@vision.command("render")
@click.argument("question_id")
@click.option("--out", type=click.Path(path_type=Path), default=Path("vision-out"))
@click.pass_obj
def vision_render(obj: Ctx, question_id: str, out: Path) -> None:
    """Draw the chart of one question from its morning snapshot into --out (for looking at)."""
    from arena.vision.render import render_charts

    q = next(
        (
            x
            for _, x in obj.ledger.iter_family("questions")
            if isinstance(x, Question) and x.question_id == question_id
        ),
        None,
    )
    if q is None:
        raise click.ClickException(f"unknown question {question_id}")
    ctx = _snapshot(obj, q.domain, q.batch_date).get(question_id)
    if not isinstance(ctx, dict):
        raise click.ClickException("no morning snapshot for this question")
    charts = render_charts(q, ctx)
    out.mkdir(parents=True, exist_ok=True)
    for i, c in enumerate(charts):
        path = out / f"{question_id}-{i}.png"
        path.write_bytes(c.block.data)
        click.echo(f"{path} sha256={c.block.sha256} {c.block.width}x{c.block.height}")
    if not charts:
        click.echo("no chart: the context has no plottable series")


@vision.command("rebuild")
@click.pass_obj
def vision_rebuild(obj: Ctx) -> None:
    """Redraw every vision forecast's images of --date and compare them with the recorded hashes."""
    from arena.models import Forecast
    from arena.vision.render import render_charts, renderer_version

    questions = {
        x.question_id: x
        for _, x in obj.ledger.iter_family("questions")
        if isinstance(x, Question) and x.batch_date == obj.day
    }
    snaps: dict[str, dict[str, Any]] = {}
    checked = bad = 0
    for _, f in obj.ledger.iter_family("forecasts"):
        if not isinstance(f, Forecast) or f.question_id not in questions:
            continue
        recorded = (f.meta or {}).get("images")
        if not recorded:
            continue
        q = questions[f.question_id]
        snaps.setdefault(q.domain, _snapshot(obj, q.domain, obj.day))
        ctx = snaps[q.domain].get(q.question_id) or {}
        now = [c.block.sha256 for c in render_charts(q, ctx)]
        checked += 1
        if now != [r["sha256"] for r in recorded]:
            bad += 1
            click.echo(
                f"MISMATCH {f.forecaster_id} {q.question_id} (renderer now {renderer_version()})"
            )
    click.echo(f"{checked} forecasts with images checked, {bad} mismatches")
    if bad:
        raise SystemExit(1)
