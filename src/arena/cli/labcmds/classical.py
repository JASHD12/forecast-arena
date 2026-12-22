"""`arena lab` commands of the area "Classical ML and statistics": calibration, conformal
bands, feature explanations and the decision value."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

import click

from arena.cli import Ctx, lab


@lab.command("calibration")
@click.option(
    "--run",
    "run_dir",
    type=click.Path(exists=True, file_okay=False, path_type=Path),
    required=True,
    help="A stored power backtest run (backtests/power-...).",
)
@click.option(
    "--out", type=click.Path(path_type=Path), default=Path("evals/results/lab-calibration.json")
)
@click.pass_obj
def lab_calibration(obj: Ctx, run_dir: Path, out: Path) -> None:
    """Compare re-calibration methods on the `ml` probabilities of a stored backtest."""
    from arena.lab import calibration_study as cs
    from arena.lab.results import LabResult

    rows = cs.load_rows(run_dir)
    preds = cs.walk_forward(rows, cs.default_methods())
    metrics, paired = cs.summarize(preds)
    first, last = min(preds["identity"]["day"]), max(preds["identity"]["day"])
    result = LabResult(
        experiment="calibration",
        title="Calibration methods compared: identity, Platt, isotonic, beta",
        created_at=obj.clock.now().strftime("%Y-%m-%dT%H:%M:%SZ"),
        why=(
            "Probabilistic forecasts are only useful if they are calibrated; production teams "
            "monitor and re-calibrate them (docs/SOURCES.md, lab sources)."
        ),
        metrics=metrics,  # type: ignore[arg-type]  # dict is invariant; pydantic checks the values
        paired=paired,
        notes=[
            f"The `ml` backtest probabilities of run {run_dir.name}, re-calibrated day by day on "
            f"earlier days only (batch days {first} to {last}, 120 warm-up days, weekly refit).",
            "Identity is the power champion as it is (it is already Platt-calibrated "
            "inside its own training).",
        ],
        limits=[
            "A backtest, not live: one market, one year, six strongly correlated questions a day.",
            "Re-calibrating already calibrated probabilities can only add noise unless the "
            "model drifted; no live change follows from this study (rule I8).",
        ],
        card="docs/lab/calibration.md",
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(result.model_dump_json(indent=1) + "\n", encoding="utf-8")
    for name, m in metrics.items():
        click.echo(f"{name}: {m}")
    for p in paired:
        click.echo(f"{p['a']} - {p['b']}: {p['diff']:+.4f} [{p['lo']:+.4f}, {p['hi']:+.4f}]")


@lab.command("conformal")
@click.option("--first", default="2026-04-01", show_default=True)
@click.option("--last", default="2026-10-31", show_default=True)
@click.option(
    "--out", type=click.Path(path_type=Path), default=Path("evals/results/lab-conformal.json")
)
@click.pass_obj
def lab_conformal(obj: Ctx, first: str, last: str, out: Path) -> None:
    """Walk-forward coverage of the central 80% and 90% price bands, raw and conformal (T257)."""

    from arena.domains.power import PowerDomain
    from arena.domains.power_history import HISTORY_START, PRICE_KEY, PowerHistory
    from arena.lab import conformal_study as cs
    from arena.lab.results import LabResult
    from arena.sources.http import HttpClient
    from arena.sources.smard import SmardClient

    f, la = date.fromisoformat(first), date.fromisoformat(last)
    client = SmardClient(HttpClient(obj.settings.user_agent()), cache_dir=obj.settings.cache_dir)
    store = PowerHistory(client).store([PRICE_KEY], HISTORY_START, la + timedelta(days=3))
    rows = cs.coverage_rows(PowerDomain(store), cs.month_windows(f, la))
    metrics = cs.summarise(rows)
    result = LabResult(
        experiment="conformal",
        title="Conformal price bands: coverage by month",
        created_at=obj.clock.now().strftime("%Y-%m-%dT%H:%M:%SZ"),
        why="Calibrated uncertainty intervals are what planning teams ask of a forecasting model.",
        metrics=metrics,
        notes=[
            f"{len(rows)} month-statistic rows from {first} to {last}; targets 80% and 90%.",
            "Each month: model trained before a 30-day calibration window, CQR margin fitted on "
            "that window, bands scored on the month.",
        ],
        limits=[
            "Seven months only; coverage in one month moves with the market regime.",
            "Conformal guarantees assume exchangeable days, which price series are not.",
            "Backtest of the production recipe on replayed days; not a live score.",
        ],
        card="docs/lab/conformal.md",
    )
    out.write_text(result.model_dump_json(indent=1) + "\n", encoding="utf-8")
    for stat, m in metrics.items():
        click.echo(f"{stat}: {m}")


@lab.command("explain")
@click.option("--cut", default="2026-11-01", show_default=True, help="Train on days before this.")
@click.option("--day", default="2026-11-10", show_default=True, help="Batch day to explain.")
@click.option("--out", type=click.Path(path_type=Path), default=Path("docs/lab/explanations.md"))
@click.pass_obj
def lab_explain(obj: Ctx, cut: str, day: str, out: Path) -> None:
    """Top-3 feature effects for three replayed questions (backtest; T260)."""
    from datetime import UTC, datetime, time

    from arena.domains.power import PowerDomain
    from arena.domains.power_history import HISTORY_START, PRICE_KEY, PowerHistory
    from arena.forecasters.ml_power import train
    from arena.lab.explanations import example_rows
    from arena.sources.http import HttpClient
    from arena.sources.smard import SmardClient

    c, b = date.fromisoformat(cut), date.fromisoformat(day)
    client = SmardClient(HttpClient(obj.settings.user_agent()), cache_dir=obj.settings.cache_dir)
    store = PowerHistory(client).store([PRICE_KEY], HISTORY_START, b + timedelta(days=3))
    dom = PowerDomain(store)
    model = train(dom, c, folds=2, max_iter=60)  # lighter than live: this is an illustration
    asof = datetime.combine(b, time(5, 30), tzinfo=UTC)
    rows = example_rows(model, dom, b, asof)
    lines = [
        "# Per-forecast explanations (backtest, not the live record)",
        "",
        f"Model `{model.version}` (reduced training settings, for illustration) replayed on "
        f"{day}. For each question the input features are "
        "replaced one group at a time by their typical value (median of the last week of "
        "inputs); the change in the probability, in percentage points, is the effect. The three "
        "largest are shown. This describes what the model reacts to, not why the market moves.",
        "",
    ]
    for r in rows:
        lines.append(f"**{r['question']}**  P(YES) = {100 * r['probability']:.1f}%")
        lines.append("")
        lines += [f"- {t['feature']}: {t['effect_points']:+.1f} points" for t in r["top"]]
        lines.append("")
    out.write_text("\n".join(lines), encoding="utf-8")
    click.echo(f"explanations -> {out}")


@lab.command("decision-value")
@click.option(
    "--cache-dir", type=click.Path(exists=True, path_type=Path), default=Path("data_cache")
)
@click.option("--val-first", default="2025-06-01", show_default=True)
@click.option("--val-last", default="2025-10-31", show_default=True)
@click.option("--test-first", default="2025-11-01", show_default=True)
@click.option("--test-last", default="2026-10-31", show_default=True)
@click.option(
    "--prereg",
    type=click.Path(exists=True, path_type=Path),
    default="lab/prereg/decision-value-r1.md",
)
@click.option(
    "--out",
    type=click.Path(path_type=Path),
    default=Path("evals/results/lab-decision-value-r1.json"),
)
@click.option(
    "--days-out",
    type=click.Path(path_type=Path),
    default=Path("evals/decision/decision-value-r1-days.json"),
    help="Per-day data for the browser demo.",
)
@click.pass_obj
def lab_decision_value(  # noqa: PLR0913
    obj: Ctx,
    cache_dir: Path,
    val_first: str,
    val_last: str,
    test_first: str,
    test_last: str,
    prereg: Path,
    out: Path,
    days_out: Path,
) -> None:
    """Backtest the euro value of an hourly day-ahead price forecast (decision-value-r1).

    Reads the SMARD day-ahead price cache (no network). A backtest: never the live record."""
    import hashlib
    from datetime import date as _date

    from arena.backtest import decision_value as dv
    from arena.backtest.power_profile import load_cached_days

    days, odd = load_cached_days(cache_dir)
    if not days:
        raise click.ClickException(f"no cached SMARD hourly prices under {cache_dir}")
    study = dv.run(
        days,
        val=(_date.fromisoformat(val_first), _date.fromisoformat(val_last)),
        test=(_date.fromisoformat(test_first), _date.fromisoformat(test_last)),
    )
    result = dv.to_lab_result(
        study,
        created_at=obj.clock.now().date().isoformat(),
        prereg_sha256=hashlib.sha256(prereg.read_bytes()).hexdigest(),
        data_sha256=dv.days_sha256(days),
        days_left_out=odd,
        first_day=min(days),
        last_day=max(days),
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(result.model_dump_json(indent=1) + "\n", encoding="utf-8")
    days_out.parent.mkdir(parents=True, exist_ok=True)
    payload = dv.demo_payload(days, study["test_preds"], study["kappas"])
    days_out.write_text(dv.dump(payload) + "\n", encoding="utf-8")
    for name, m in result.metrics.items():
        click.echo(f"{name}: {m}")
