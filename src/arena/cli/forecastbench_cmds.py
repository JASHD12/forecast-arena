"""Commands of the ForecastBench entry (T661, lab/prereg/forecastbench-r1.md).

Evaluation only: nothing here reads or writes the ledger (I4). `run --mode real` calls the
Claude API and is refused outside GitHub Actions (S8).
"""

from __future__ import annotations

import json
import os
import sys
from datetime import date, datetime
from pathlib import Path

import click

from arena.cli import Ctx, main

TABLE = Path("lab/data/forecastbench/classical-r1.json")
DAY = click.DateTime(["%Y-%m-%d"])
FILE = click.Path(exists=True, dir_okay=False, path_type=Path)


@main.group()
def forecastbench() -> None:
    """An entry to the public benchmark ForecastBench (evaluation only)."""


@forecastbench.command("fetch")
@click.option("--due", type=DAY, required=True, help="Forecast due date of the round.")
@click.option("--out", type=click.Path(path_type=Path), required=True)
@click.pass_obj
def fetch_cmd(obj: Ctx, due: datetime, out: Path) -> None:
    """Download the question file of a round (exit status 3 while it is not published)."""
    from arena.external.forecastbench.questions import NotPublished, fetch, parse
    from arena.sources.http import HttpClient

    try:
        data = fetch(HttpClient(obj.settings.user_agent()), due.date())
    except NotPublished as exc:
        click.echo(str(exc), err=True)
        sys.exit(3)
    qs = parse(data)
    if qs.due != due.date():
        raise click.ClickException(f"the file is for {qs.due}, not {due.date()}")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(data)
    n = {k: len(qs.of_kind(k)) for k in ("market", "dataset")}
    click.echo(f"{qs.name}: {len(qs.questions)} questions {n}, sha256 {qs.sha256} -> {out}")


@forecastbench.command("table")
@click.option(
    "--datasets",
    type=click.Path(exists=True, file_okay=False, path_type=Path),
    required=True,
    help="The `datasets` folder of a checkout of forecastbench-datasets.",
)
@click.option("--asof", type=DAY, required=True, help="Only answers dated before this day.")
@click.option("--out", type=click.Path(path_type=Path), default=TABLE)
def table_cmd(datasets: Path, asof: datetime, out: Path) -> None:
    """Freeze the base rates of the classical set."""
    from arena.external.forecastbench import classical

    table = classical.build_table(classical.load_outcomes(datasets), asof.date())
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(table, indent=1) + "\n", encoding="utf-8")
    click.echo(f"{len(table['rates'])} rates from {table['answers_used']} answers -> {out}")


@forecastbench.command("backtest")
@click.option(
    "--datasets", type=click.Path(exists=True, file_okay=False, path_type=Path), required=True
)
@click.option("--first", type=DAY, required=True)
@click.option("--last", type=DAY, required=True)
def backtest_cmd(datasets: Path, first: datetime, last: datetime) -> None:
    """Backtest of the classical set on past rounds, each forecast from earlier answers only."""
    from arena.external.forecastbench import classical

    rows = classical.backtest(classical.load_outcomes(datasets), first.date(), last.date())
    for name, r in rows.items():
        click.echo(
            f"backtest {name:14} answers {r['answers']:6} "
            f"Brier {r['brier']:.4f}  always 0.5 {r['always_half']:.4f}"
        )


@forecastbench.command("run")
@click.option("--questions", type=FILE, required=True)
@click.option("--answers", type=click.Path(dir_okay=False, path_type=Path), required=True)
@click.option(
    "--mode",
    type=click.Choice(["dry", "real"]),
    default="dry",
    help="dry: canned answers, no network. real: the Claude API, only inside GitHub Actions.",
)
@click.option("--max-usd", type=click.FloatRange(0, 50), default=5.0, help="Hard cap of this run.")
@click.option("--limit", type=click.IntRange(1), default=None, help="Pilot: this many questions.")
@click.option("--searches", type=click.IntRange(1, 2), default=2, help="Per market question.")
@click.option(
    "--market-model",
    type=click.Choice(["claude-opus-5-6", "claude-sonnet-5-6"]),
    default="claude-sonnet-5-6",
    help="Who answers the market questions. The pre-registered cost rule decides.",
)
@click.option("--workers", type=click.IntRange(1, 16), default=8)
def run_cmd(
    questions: Path,
    answers: Path,
    mode: str,
    max_usd: float,
    limit: int | None,
    searches: int,
    market_model: str,
    workers: int,
) -> None:
    """Ask Claude every question without a stored answer, and print what it cost."""
    from dataclasses import replace

    from arena.external.forecastbench import llm
    from arena.external.forecastbench.questions import parse
    from arena.llm.spend import SpendController

    if mode == "real":
        if os.environ.get("GITHUB_ACTIONS") != "true":
            raise click.ClickException("refused: real calls run only in GitHub Actions (S8)")
        key = os.environ.get("ARENA_LLM_API_KEY", "")
        if not key:
            raise click.ClickException("ARENA_LLM_API_KEY is not set")
        caller: llm.Caller = llm.ClaudeCaller(key)
    else:
        caller = llm.canned()
    qs = parse(questions.read_bytes())
    market = replace(llm.ARMS["market"], model=market_model, searches=searches)
    arms = {**llm.ARMS, "market": market}
    before = set(llm.load_answers(answers))
    spend = SpendController(max_usd)
    chosen = llm.sample(qs.questions, limit)
    done = llm.run(chosen, qs.due, caller, spend, answers, arms=arms, workers=workers)
    click.echo(f"ForecastBench {qs.due} ({mode}): {len(chosen)} questions, {len(before)} stored")
    whole = 0.0
    for kind in ("market", "dataset"):
        rows = [done[q.key] for q in chosen if q.kind == kind]
        good = [a for a in rows if not a.skip]
        cost = sum(a.cost_usd for a in rows)
        every = len(qs.of_kind(kind))
        full = cost / len(rows) * every if rows else 0.0
        whole += full
        click.echo(
            f"{kind} ({arms[kind].model}, {arms[kind].searches} searches): "
            f"{len(good)} of {len(rows)} answered, US${cost:.4f}, "
            f"{sum(a.searches for a in rows)} searches, "
            f"{sum(a.input_tokens for a in rows)} tokens in, "
            f"{sum(a.output_tokens for a in rows)} out; "
            f"all {every} would cost about US${full:.2f}"
        )
        for a in [a for a in rows if a.skip][:5]:
            click.echo(f"  no answer: {a.source} {a.id[:24]}: {a.skip[:160]}")
    click.echo(f"projected for the whole round: US${whole:.2f}")
    click.echo(f"spent in this run: US${spend.spent:.4f} of US${max_usd:.2f}")


@forecastbench.command("build")
@click.option("--questions", type=FILE, required=True)
@click.option("--answers", type=FILE, required=True)
@click.option("--table", type=FILE, default=TABLE)
@click.option("--organization", required=True, help="The registered name.")
@click.option("--anonymous", required=True, help="The anonymous name from the registration.")
@click.option("--out", type=click.Path(file_okay=False, path_type=Path), required=True)
def build_cmd(
    questions: Path, answers: Path, table: Path, organization: str, anonymous: str, out: Path
) -> None:
    """Write and check the files to upload."""
    from arena.external.forecastbench import llm, submission
    from arena.external.forecastbench.questions import parse

    qs = parse(questions.read_bytes())
    rates = json.loads(table.read_text(encoding="utf-8"))
    if date.fromisoformat(rates["asof"]) > qs.due:
        click.echo(f"note: the base rates are newer ({rates['asof']}) than this round: test only")
    built = submission.build(qs, rates, llm.load_answers(answers))
    click.echo(f"questions Claude did not answer: {built.missing} {built.reasons}")
    paths = submission.write(qs, built, organization, anonymous, out)
    for name, path in paths.items():
        click.echo(f"ready to upload ({name}): {path}")
    if "llm" not in paths:
        click.echo("only the classical file was written: Claude answered under 95% of a kind")


@forecastbench.command("check")
@click.argument("files", nargs=-1, required=True, type=FILE)
@click.option("--questions", type=FILE, required=True)
def check_cmd(files: tuple[Path, ...], questions: Path) -> None:
    """Check finished files against the question file."""
    from arena.external.forecastbench.questions import parse
    from arena.external.forecastbench.submission import check

    qs = parse(questions.read_bytes())
    bad = 0
    for path in files:
        problems = check(json.loads(path.read_text(encoding="utf-8")), qs)
        bad += bool(problems)
        click.echo(f"{path.name}: {'ok' if not problems else '; '.join(problems[:10])}")
    if bad:
        sys.exit(1)
