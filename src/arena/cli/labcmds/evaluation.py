"""`arena lab` commands of the area "Evaluation method": result cards, the Pareto chart,
macro and tool evals, claim checks and grounding."""

from __future__ import annotations

import json
from pathlib import Path

import click

from arena.cli import Ctx, lab


@lab.command("card")
@click.argument("result", type=click.Path(exists=True, path_type=Path))
def lab_card_cmd(result: Path) -> None:
    """Write the experiment card (docs/lab/<experiment>.md) from a lab result file."""

    from arena.lab.results import LabResult, card_markdown

    r = LabResult.model_validate(json.loads(result.read_text(encoding="utf-8")))
    out = Path(r.card) if r.card else Path("docs/lab") / f"{r.experiment}.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(card_markdown(r), encoding="utf-8")
    click.echo(f"card -> {out}")


@lab.command("pareto")
@click.option(
    "--results", type=click.Path(exists=True, path_type=Path), default=Path("evals/results")
)
@click.option("--out", type=click.Path(path_type=Path), default=None, help="Result file.")
@click.option("--svg-dir", type=click.Path(path_type=Path), default=None)
@click.pass_obj
def lab_pareto(obj: Ctx, results: Path, out: Path | None, svg_dir: Path | None) -> None:
    """Cost against Brier over the committed evaluation runs, with the Pareto frontier (T499)."""
    import re

    from arena.lab import pareto as pa

    points, skipped = pa.load_points(results)
    result = pa.to_lab_result(points, skipped, obj.clock.now())
    if out is not None:
        out.write_text(result.model_dump_json(indent=1) + "\n", encoding="utf-8")
    if svg_dir is not None:
        svg_dir.mkdir(parents=True, exist_ok=True)
        for g, svg in pa.card_extra(points, pa.frontier(points)).items():
            name = re.sub(r"[^a-z0-9]+", "-", g.lower()).strip("-")
            (svg_dir / f"{name}.svg").write_text(svg + "\n", encoding="utf-8")
    for name, m in result.metrics.items():
        click.echo(
            f"{name}: brier {m['brier']}, US$/1k {m['cost_usd_per_1k_answered']}, "
            f"frontier {m['on_frontier']}"
        )


@lab.command("macro-evals")
@click.option("--forecaster", default="agent", show_default=True)
@click.option(
    "--out", type=click.Path(path_type=Path), default=Path("evals/results/lab-macro-evals-r1.json")
)
@click.pass_obj
def lab_macro_evals(obj: Ctx, forecaster: str, out: Path) -> None:
    """Cluster the agent's stored traces into behaviour patterns (T500, macro-evals-r1)."""
    from arena.lab import macro_evals as me
    from arena.scoring.core import load

    rec = load(obj.ledger)
    units = me.build_units(rec, me.read_traces(obj.ledger, forecaster), forecaster)
    prereg = Path("lab/prereg/macro-evals-r1.md")
    result = me.to_lab_result(
        forecaster,
        units,
        obj.clock.now(),
        prereg.read_text(encoding="utf-8") if prereg.exists() else "",
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(result.model_dump_json(indent=1) + "\n", encoding="utf-8")
    for name, m in result.metrics.items():
        click.echo(f"{name}: {m}")
    for n in result.notes:
        click.echo(n)


@lab.command("tool-evals")
@click.option("--max-calls", type=int, default=4, show_default=True)
@click.option(
    "--out", type=click.Path(path_type=Path), default=Path("evals/results/lab-tool-evals.json")
)
@click.pass_obj
def lab_tool_evals(obj: Ctx, max_calls: int, out: Path) -> None:
    """Audit the stored live traces against the tool rules (T501, layer c)."""

    from arena.lab import tool_evals as te

    traces = [
        json.loads(line)
        for rel in obj.ledger.list_files("agent_traces")
        for line in obj.ledger.read_bytes(rel).decode("utf-8").splitlines()
        if line.strip()
    ]
    traces = [t for t in traces if t.get("tool_calls") is not None]
    result = te.to_lab_result(traces, max_calls, obj.clock.now())
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(result.model_dump_json(indent=1) + "\n", encoding="utf-8")
    for name, m in result.metrics.items():
        click.echo(f"{name}: {m}")
    for n in result.notes:
        click.echo(n)


@lab.command("claims")
@click.option(
    "--out", type=click.Path(path_type=Path), default=Path("evals/results/lab-claims-r1.json")
)
@click.option(
    "--sheet",
    "sheet_out",
    type=click.Path(path_type=Path),
    default=None,
    help="Write the 30-claim label sheet (CSV).",
)
@click.pass_obj
def lab_claims(obj: Ctx, out: Path, sheet_out: Path | None) -> None:
    """Check factual claims in stored electricity rationales (T502, claims-r1)."""
    from arena.lab import claims as cl
    from arena.scoring.core import load

    rec = load(obj.ledger)
    found, bad = cl.collect(obj.ledger, rec)
    prereg = Path("lab/prereg/claims-r1.md")
    result = cl.to_lab_result(
        found,
        bad,
        rec,
        obj.clock.now(),
        prereg.read_text(encoding="utf-8") if prereg.exists() else "",
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(result.model_dump_json(indent=1) + "\n", encoding="utf-8")
    if sheet_out is not None:
        sheet_out.write_text(cl.sheet(found), encoding="utf-8")
    for name, m in result.metrics.items():
        click.echo(f"{name}: {m}")


@lab.command("grounding")
@click.option(
    "--out", type=click.Path(path_type=Path), default=Path("evals/results/lab-grounding.json")
)
@click.pass_obj
def lab_grounding(obj: Ctx, out: Path) -> None:
    """Check every stored live rationale for numbers that are not in its prompt (T252a)."""
    from arena.lab import grounding as gr
    from arena.lab.results import LabResult
    from arena.scoring.core import load

    rec = load(obj.ledger)
    per = gr.rationale_checks(obj.ledger, rec)
    metrics = {fid: gr.summarize(items) for fid, items in sorted(per.items())}
    result = LabResult(
        experiment="grounding",
        title="Numeric grounding of model rationales",
        created_at=obj.clock.now().strftime("%Y-%m-%dT%H:%M:%SZ"),
        why=(
            "Checking generated answers against their source data is the cheapest first line of "
            "LLM evaluation, before any LLM-as-judge (docs/SOURCES.md, lab sources)."
        ),
        metrics=metrics,  # type: ignore[arg-type]  # dict is invariant; pydantic checks the values
        notes=[
            "Every stored live rationale and key factor with a stored morning context "
            f"({sum(m['n'] for m in metrics.values())} rationales; "
            f"{len(rec.forecasts)} forecasts in the ledger).",
            "Trivial numbers (small integers, years, dates) are ignored. A number counts as in "
            "the prompt if it equals one in the question, the rule or the context within its "
            "rounding or 1%.",
        ],
        limits=[
            "Not in the prompt is an upper bound on invented figures: a model can compute "
            "things (a weekly mean of seven values, for example) that are legitimate but not "
            "literally in the prompt.",
            "The agents also read tool results (series, base rates, retrieval) that are not part "
            "of the stored morning context, so their share is overstated here.",
            "It does not judge whether the reasoning is good, only whether the figures it "
            "quotes can be traced.",
            "Small sample: the live record is a few days old; the numbers will move.",
        ],
        card="docs/lab/grounding.md",
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(result.model_dump_json(indent=1) + "\n", encoding="utf-8")
    for fid, m in metrics.items():
        click.echo(f"{fid}: {m}")
