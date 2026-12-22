"""Prompt-optimisation commands of the lab (SPEC 17)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import click

from arena.cli import Ctx, lab
from arena.lab.dataset import Row


def _po_data() -> tuple[list[Row], list[Row], list[Row]]:
    """(train rows, validation rows, test rows sorted by id) of the frozen splits."""
    from arena.lab import dataset as ds

    base = Path("lab/data/forecast-sft")
    train = ds.read_split(base / "train.jsonl.gz")
    val = ds.read_split(base / "val.jsonl.gz")
    test = sorted(
        [r for n in ("test_oct", "test_nov") for r in ds.read_split(base / f"{n}.jsonl.gz")],
        key=lambda r: r.id,
    )
    return list(train), list(val), list(test)


@lab.command("prompt-score")
@click.option("--phase", type=click.Choice(["search", "final"]), required=True)
@click.option("--shard", "index", type=int, required=True)
@click.option("--of", "count", type=int, required=True)
@click.option("--winner", default=None, help="Candidate id, final phase only.")
@click.option("--cache", type=click.Path(path_type=Path), default=Path("models_cache/po"))
@click.pass_obj
def lab_prompt_score(
    obj: Ctx, phase: str, index: int, count: int, winner: str | None, cache: Path
) -> None:
    """Score one shard of the prompt-optimisation work list with the free local GGUF (T297)."""
    import time

    from arena.forecasters.own.artefacts import load_artefact
    from arena.forecasters.own.ft_runtime import LlamaScorer
    from arena.lab import ft_gguf as fg
    from arena.lab import prompt_opt as po
    from arena.llm.local import model_path

    art = load_artefact()
    if art is None:
        raise click.ClickException("lab/artefacts/llm_local_ft.json is missing (token ids)")
    train, val, test = _po_data()
    by_id = {c.id: c for c in po.candidates()}
    if phase == "search":
        rows = po.search_rows(val)
        cands = list(by_id.values())
    else:
        if winner not in by_id:
            raise click.ClickException("--winner must be a candidate id such as i2s4")
        rows = test
        cands = [po.BASELINE] + ([by_id[winner]] if winner != po.BASELINE.id else [])
    items = [(c, i) for c in cands for i in range(len(rows))]
    mine = fg.shard(items, index, count)
    scorer = LlamaScorer(
        model_path(cache),
        model="qwen2.5-1.5b-instruct-q4_k_m",
        yes_id=art.yes_id,
        no_id=art.no_id,
        run_budget=5.5 * 3600.0,
    )
    shots = {c.id: po.pick_shots(train, c.shots) for c in cands}
    margins: dict[str, float] = {}
    start = time.monotonic()
    for n, (c, i) in enumerate(mine, 1):
        margins[f"{c.id}:{i}"] = round(scorer.margin(*po.render(rows[i], c, shots[c.id])), 2)
        if n % 10 == 0 or n == len(mine):
            click.echo(
                f"{phase} shard {index}: {n}/{len(mine)} items, {time.monotonic() - start:.0f}s"
            )
    click.echo(f"PO_{phase.upper()}_SHARD_{index}=" + json.dumps(margins, sort_keys=True))


@lab.command("prompt-search")
@click.argument("parts", nargs=-1, required=True, type=click.Path(exists=True, path_type=Path))
def lab_prompt_search(parts: tuple[Path, ...]) -> None:
    """Merge search shards, cross-fitted Brier per candidate, print the winner (T297)."""
    from arena.lab import ft_gguf as fg
    from arena.lab import prompt_opt as po

    _, val, _ = _po_data()
    rows = po.search_rows(val)
    y = [int(r.outcome) for r in rows]
    margins = fg.merge([json.loads(p.read_text(encoding="utf-8")) for p in parts])
    scores: dict[str, float] = {}
    for c in po.candidates():
        ms = [margins[f"{c.id}:{i}"] for i in range(len(rows))]
        scores[c.id] = round(po.cross_fitted_brier(ms, y), 4)
    best = po.choose(scores)
    click.echo("PO_SEARCH_JSON=" + json.dumps({"scores": scores, "winner": best}))


@lab.command("prompt-final")
@click.argument("parts", nargs=-1, required=True, type=click.Path(exists=True, path_type=Path))
@click.option(
    "--search",
    "search_parts",
    multiple=True,
    required=True,
    type=click.Path(exists=True, path_type=Path),
)
@click.option("--winner", required=True)
@click.option("--ml-run", "ml_runs", multiple=True, type=click.Path(exists=True, path_type=Path))
@click.option(
    "--out", type=click.Path(path_type=Path), default=Path("evals/results/lab-prompt-opt.json")
)
@click.pass_obj
def lab_prompt_final(
    obj: Ctx,
    parts: tuple[Path, ...],
    search_parts: tuple[Path, ...],
    winner: str,
    ml_runs: tuple[Path, ...],
    out: Path,
) -> None:
    """Evaluate the baseline and the winning prompt on the frozen test sets (T297)."""
    import hashlib

    from arena.lab import ft_eval as fe
    from arena.lab import ft_gguf as fg
    from arena.lab import prompt_opt as po
    from arena.lab.results import LabResult

    _, val, test = _po_data()
    vrows = po.search_rows(val)
    vy = [int(r.outcome) for r in vrows]
    smargins = fg.merge([json.loads(p.read_text(encoding="utf-8")) for p in search_parts])
    fmargins = fg.merge([json.loads(p.read_text(encoding="utf-8")) for p in parts])
    arms = {"baseline": po.BASELINE.id, "winner": winner}
    scores: dict[str, dict[str, dict[str, object]]] = {}
    platts: dict[str, tuple[float, float]] = {}
    for arm, cid in arms.items():
        platts[arm] = po.fit_platt([smargins[f"{cid}:{i}"] for i in range(len(vrows))], vy)
        scores[arm] = {
            r.id: {"p": po.apply_platt(fmargins[f"{cid}:{i}"], platts[arm])}
            for i, r in enumerate(test)
        }
    rows = {
        r.id: {
            "split": r.split,
            "batch_date": r.batch_date,
            "base_rate": r.base_rate,
            "outcome": r.outcome,
        }
        for r in test
    }
    ml: dict[str, float] = {}
    for run in ml_runs:
        ml.update(fe.read_backtest(run))
    pairs = [("winner", "baseline"), ("winner", "base_rate")] + ([("winner", "ml")] if ml else [])
    metrics, paired = fe.evaluate(scores, rows, ml, pairs)
    log = {
        c.id: round(
            po.cross_fitted_brier([smargins[f"{c.id}:{i}"] for i in range(len(vrows))], vy), 4
        )
        for c in po.candidates()
    }
    notes = [
        f"Winner of the search: {winner} (baseline {po.BASELINE.id}). Search log, cross-fitted "
        "Brier on the 48 validation questions per candidate (i = instruction variant, s = "
        "solved examples): " + ", ".join(f"{k} {v}" for k, v in log.items()) + ".",
        "Platt maps are fitted on the 48 validation margins of each prompt; the test sets are "
        "scored once.",
    ]
    result = LabResult(
        experiment="prompt-opt",
        title="Offline prompt optimisation for the free local model",
        created_at=obj.clock.now().strftime("%Y-%m-%dT%H:%M:%SZ"),
        why=(
            "Prompt engineering evaluated against a baseline on a time-split set is the standard "
            "way to improve an LLM feature without training."
        ),
        prereg_sha256=hashlib.sha256(Path("lab/prereg/prompt-opt.md").read_bytes()).hexdigest(),
        metrics=metrics,  # type: ignore[arg-type]  # dict is invariant; pydantic checks the values
        paired=paired,
        notes=notes,
        limits=[
            "Electricity only; 276 test questions from 46 days; intervals are wide.",
            "Eight candidates only, searched on 48 validation questions: a small search.",
            "One model (Qwen2.5-1.5B-Instruct Q4_K_M); the result does not transfer to Claude.",
        ],
        card="docs/lab/prompt-opt.md",
    )
    out.write_text(result.model_dump_json(indent=1) + "\n", encoding="utf-8")
    for k, m in metrics.items():
        click.echo(f"{k}: {m}")
    for p in paired:
        click.echo(p)


@lab.command("improve-loop")
@click.option("--round", "round_id", default="r1", show_default=True)
@click.option("--train", type=click.Path(exists=True, path_type=Path), required=True)
@click.option("--validation", type=click.Path(exists=True, path_type=Path), required=True)
@click.option("--test", type=click.Path(exists=True, path_type=Path), required=True)
@click.option("--train-limit", type=int, default=90, show_default=True)
@click.option("--test-per-topic", type=int, default=60, show_default=True)
@click.option(
    "--test-after",
    default="2026-11-15",
    show_default=True,
    help="Test items need a later batch day.",
)
@click.option("--max-iter", type=int, default=3, show_default=True)
@click.option("--max-usd", type=float, default=0.95, show_default=True)
@click.option("--out", type=click.Path(path_type=Path), required=True, help="Output folder.")
@click.option("--dry-run", is_flag=True, help="FakeLLM only: no network, nothing kept.")
@click.pass_obj
def lab_improve_loop(  # noqa: PLR0913
    obj: Ctx,
    round_id: str,
    train: Path,
    validation: Path,
    test: Path,
    train_limit: int,
    test_per_topic: int,
    test_after: str,
    max_iter: int,
    max_usd: float,
    out: Path,
    dry_run: bool,
) -> None:
    """Gated improvement loop for the agent system prompt (T497, agent-improve-r1)."""
    import os
    import sys
    from datetime import date

    from arena.evals.golden import load
    from arena.evals.run import sample, sample_per_topic
    from arena.lab import improve_loop as il
    from arena.llm import prompts
    from arena.llm.client import FakeLLM

    if not dry_run and os.environ.get("GITHUB_ACTIONS") != "true":
        click.echo(
            "refused: live LLM calls run only inside GitHub Actions (AGENTS.md S8)", err=True
        )
        sys.exit(2)
    t_items, t_sha = load(train)
    v_items, v_sha = load(validation)
    e_items, e_sha = load(test)
    cutoff = date.fromisoformat(test_after)
    t_items = sample(t_items, train_limit)
    e_items = sample_per_topic(
        [i for i in e_items if i.question.batch_date > cutoff], test_per_topic
    )
    last_train = max(i.question.batch_date for i in t_items)
    first_val = min(i.question.batch_date for i in v_items)
    last_val = max(i.question.batch_date for i in v_items)
    first_test = min(i.question.batch_date for i in e_items)
    if not (last_train < first_val and last_val < first_test):
        click.echo(
            "refused: the splits are not disjoint by batch day (train < validation < test)",
            err=True,
        )
        sys.exit(2)
    prompt_dir = Path(str(prompts.__path__[0]))
    answer = json.dumps({"probability": 0.5, "rationale": "fake", "key_factors": []})
    current = prompts.load("agent_system", prompts.PROMPT_VERSION).replace(
        "{max_calls}", "{max_calls}"
    )
    spend = None
    if dry_run:
        agent_client: Any = FakeLLM(lambda s, t, tools: answer)
        edited = current.replace("Be calibrated", "Be calibrated and check the stored data", 1)
        reviewer_client: Any = FakeLLM(
            lambda s, t, tools: json.dumps(
                {
                    "diagnosis": ["dry run"],
                    "edit": {"file": "agent_system", "new_text": edited},
                    "expected_effect": "none",
                }
            )
        )
    else:
        from arena.llm.factory import client_from_settings
        from arena.llm.spend import SpendController, SpendLLM

        agent_client = reviewer_client = client_from_settings(obj.settings)
        if agent_client is None:
            click.echo("model_missing: no LLM configured", err=True)
            sys.exit(1)
        spend = SpendController(max_usd)  # hard cap inside every run, shared by agent and reviewer
        reviewer_client = SpendLLM(agent_client, spend, out_cap=3000)
    evaluate = il.make_evaluator(
        agent_client,
        obj.clock,
        {
            "train": (train.name, t_sha),
            "validation": (validation.name, v_sha),
            "test": (test.name, e_sha),
        },
        max_output_tokens=obj.settings.llm_max_output_tokens,
        spend=spend,
    )
    reviewer_system = prompts.load("agent_reviewer", "v1")
    res = il.run_round(
        evaluate=evaluate,
        review=il.llm_reviewer(reviewer_client),
        train=t_items,
        validation=v_items,
        test=e_items,
        current_prompt=current,
        reviewer_system=reviewer_system,
        prompt_dir=prompt_dir,
        max_iter=max_iter,
        max_usd=max_usd,
        keep_accepted=not dry_run,
    )
    out.mkdir(parents=True, exist_ok=True)
    (out / "traces.jsonl").write_text(
        "".join(
            json.dumps(r, sort_keys=True) + "\n"
            for r in il.export_traces(res.train.rows, res.train.traces)
        ),
        encoding="utf-8",
    )
    (out / "handoff.md").write_text(il.handoff(res, round_id=round_id), encoding="utf-8")
    prereg_text = (
        Path(il.PREREG).read_text(encoding="utf-8") if Path(il.PREREG).exists() else il.PREREG
    )
    result = il.to_lab_result(
        res,
        created_at=obj.clock.now(),
        prereg_text=prereg_text,
        datasets={train.name: t_sha, validation.name: v_sha, test.name: e_sha},
        versions={
            "current": res.train.version,
            **({"candidate": res.accepted_version} if res.accepted_version else {}),
        },
    )
    name = (
        f"{'dry-' if dry_run else ''}lab-agent-improve-{round_id}.json"
        if not dry_run
        else f"dry-agent-improve-{round_id}.json"
    )
    (out / name).write_text(result.model_dump_json(indent=1) + "\n", encoding="utf-8")
    click.echo(il.verdict(res))
    click.echo(f"spent {res.spent_usd:.4f} USD; written to {out / name}")
