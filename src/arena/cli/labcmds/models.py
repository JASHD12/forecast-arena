"""`arena lab` commands of the area "Fine-tuning and models built here": the SFT dataset,
the own model, the time-series foundation model, and the models trained from scratch."""

from __future__ import annotations

import json
from collections.abc import Callable, Sequence
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Any

import click

from arena.cli import Ctx, lab

if TYPE_CHECKING:
    from arena.evals.golden import GoldenItem
    from arena.lab.own_augment import Augmented


@lab.group("dataset")
def dataset_group() -> None:
    """Leak-free supervised datasets for the fine-tuning experiments."""


@dataset_group.command("build")
@click.option("--out", type=click.Path(path_type=Path), default=Path("lab/data/forecast-sft"))
@click.option("--max-train-rows", type=int, default=6000, show_default=True)
@click.option("--seed", type=int, default=0, show_default=True)
@click.option(
    "--card", type=click.Path(path_type=Path), default=None, help="Write the data card here."
)
@click.pass_obj
def dataset_build(obj: Ctx, out: Path, max_train_rows: int, seed: int, card: Path | None) -> None:
    """Build the power splits from the SMARD cache (ARENA_CACHE_DIR) and write hashes."""
    from arena.domains.power import PowerDomain
    from arena.domains.power_history import HISTORY_START, PRICE_KEY, PowerHistory
    from arena.lab import dataset as ds
    from arena.sources.http import HttpClient
    from arena.sources.smard import SmardClient

    ds.check_windows()
    last = max(w[1] for w in ds.SPLITS.values())
    client = SmardClient(HttpClient(obj.settings.user_agent()), cache_dir=obj.settings.cache_dir)
    store = PowerHistory(client).store([PRICE_KEY], HISTORY_START, last + timedelta(days=3))
    domain = PowerDomain(store)
    rows = {name: ds.build_split(domain, name) for name in ds.SPLITS}
    rows["train"] = ds.subsample(rows["train"], max_train_rows, seed)
    ds.assert_no_overlap(rows)
    manifest: dict[str, Any] = {"domain": "power", "seed": seed, "splits": {}}
    for name, r in rows.items():
        sha = ds.write_split(r, out / f"{name}.jsonl.gz")
        manifest["splits"][name] = {
            "sha256": sha,
            "window": [d.isoformat() for d in ds.SPLITS[name]],
            **ds.summary(r),
        }
        click.echo(f"{name}: {len(r)} rows, sha256 {sha}")
    (out / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True), encoding="utf-8"
    )
    if card is not None:
        card.parent.mkdir(parents=True, exist_ok=True)
        card.write_text(ds.data_card(manifest), encoding="utf-8")
        click.echo(f"data card -> {card}")


@lab.command("own-dataset")
@click.option(
    "--out", type=click.Path(path_type=Path), default=Path("lab/data/own"), show_default=True
)
@click.option("--power-first", default="2019-03-01", show_default=True)
@click.option("--crypto-first", default="2026-01-15", show_default=True)
@click.option("--markets-first", default="2019-07-01", show_default=True)
@click.option("--last", default="2026-11-10", show_default=True, help="Last replayed batch day.")
@click.option("--val-start", default="2026-07-01", show_default=True)
@click.option("--test-start", default="2026-10-01", show_default=True)
@click.option("--topics", default="power,crypto,markets", show_default=True)
@click.option(
    "--augment-k",
    type=int,
    default=0,
    show_default=True,
    help="T444c: extra thresholds per crypto/currency big-move question (0 = off).",
)
@click.option("--augment-seed", type=int, default=0, show_default=True)
@click.pass_obj
def lab_own_dataset(  # noqa: PLR0913
    obj: Ctx,
    out: Path,
    power_first: str,
    crypto_first: str,
    markets_first: str,
    last: str,
    val_start: str,
    test_start: str,
    topics: str,
    augment_k: int,
    augment_seed: int,
) -> None:
    """Build the `llm_own` training files (corpus, sft, val, rl, test); no model call."""
    from datetime import UTC, datetime

    from arena.lab import own_export as ex

    wanted = {t.strip() for t in topics.split(",") if t.strip()}
    d = date.fromisoformat
    resolve_at = datetime(d(last).year, d(last).month, d(last).day, tzinfo=UTC) + timedelta(days=4)
    history, p_ml = _own_history(
        obj, wanted, d(power_first), d(crypto_first), d(markets_first), d(last), resolve_at
    )
    frozen, frozen_p, frozen_days = _own_frozen()
    p_ml.update(frozen_p)
    hook = _own_augment_hook(history, augment_k, augment_seed) if augment_k > 0 else None
    exp = ex.build_export(
        history,
        frozen,
        p_ml,
        val_start=d(val_start),
        test_start=d(test_start),
        docs=[Path("docs/SPEC.md"), Path("docs/EU_AI_ACT.md")],
        excluded_days=frozen_days,
        augment=hook,
    )
    manifest = ex.write_all(exp, out)
    click.echo(json.dumps(manifest, indent=1, sort_keys=True))


def _own_augment_hook(
    history: list[GoldenItem], k: int, seed: int
) -> Callable[[Sequence[GoldenItem]], Augmented]:
    """T444c: the `ml` distribution of every crypto and currency big-move item, as the hook."""
    from arena.forecasters.ml_crypto import CryptoModel
    from arena.forecasters.ml_markets import MarketsModel
    from arena.lab import own_augment as aug

    models: dict[str, Any] = {"crypto": CryptoModel(), "markets": MarketsModel()}
    dists = {}
    for it in history:
        q = it.question
        if q.domain in models and aug.TEMPLATES.get(q.domain) == q.template:
            dist = models[q.domain].dist(q, it.context)
            if dist is not None:
                dists[q.question_id] = dist
    return aug.make_hook(dists, seed=seed, k=k)


def _own_frozen() -> tuple[list[GoldenItem], dict[str, float], frozenset[date]]:
    """The comparison sets of all agents (the subsets the evaluations used), their replayed `ml`
    probabilities, and the batch days of every question in those files."""
    from arena.evals import golden
    from arena.evals.run import sample_per_topic

    sets = (
        ("power-2026-11a.jsonl", "ml-probs-power-11a.json", None),
        (
            "replay-weather-attention-2026-11-25.jsonl",
            "replay-weather-attention-2026-11-25.ml-probs.json",
            60,
        ),
        ("replay-crypto-markets-history.jsonl", "replay-crypto-markets-history.ml-probs.json", 60),
    )
    items: list[GoldenItem] = []
    probs: dict[str, float] = {}
    days: set[date] = set()
    for gold, ml, per_topic in sets:
        got, _ = golden.load(Path("evals/golden") / gold)
        days |= {i.question.batch_date for i in got}
        items.extend(got if per_topic is None else sample_per_topic(got, per_topic))
        probs.update(json.loads((Path("evals/golden") / ml).read_text())["probabilities"])
    return items, probs, frozenset(days)


def _own_history(
    obj: Ctx, wanted: set[str], power_first: date, crypto_first: date, markets_first: date,
    last: date, resolve_at: datetime,
) -> tuple[list[GoldenItem], dict[str, float]]:  # fmt: skip
    """Replayed questions and their `ml` probabilities for the topics replayable offline."""
    import gzip

    from arena.evals.golden import build
    from arena.lab import own_replay as rp

    items: list[GoldenItem] = []
    p_ml: dict[str, float] = {}
    if "power" in wanted:
        from arena.domains.power import PowerDomain
        from arena.domains.power_history import HISTORY_START, PRICE_KEY, PowerHistory
        from arena.forecasters.ml_power import train
        from arena.sources.http import HttpClient
        from arena.sources.smard import SmardClient

        client = SmardClient(
            HttpClient(obj.settings.user_agent()), cache_dir=obj.settings.cache_dir
        )
        store = PowerHistory(client).store([PRICE_KEY], HISTORY_START, last + timedelta(days=3))
        dom = PowerDomain(store)
        got = build(dom, power_first, last, resolve_at)
        items += got
        p_ml.update(rp.walk_forward(got, lambda end: train(dom, end, folds=2, max_iter=100)))
    root = Path("tests/fixtures")
    if "crypto" in wanted:
        from arena.domains.crypto import COINS, crypto_domain_from_prices
        from arena.forecasters.ml_crypto import CryptoModel
        from arena.sources.coingecko import parse_daily

        prices = {
            c: parse_daily(
                json.loads(gzip.decompress((root / "coingecko" / f"{c}_365d.json.gz").read_bytes()))
            )
            for c in COINS
        }
        cdom = crypto_domain_from_prices(prices, {c: (f"fixture://{c}", "c" * 64) for c in COINS})
        got = build(cdom, crypto_first, last, resolve_at)
        items += got
        p_ml.update(rp.stateless({"crypto": CryptoModel()}, got))
    if "markets" in wanted:
        from arena.domains.markets import markets_domain_from_rates
        from arena.forecasters.ml_markets import MarketsModel
        from arena.sources.ecb import parse_csv

        text = gzip.decompress(
            (root / "ecb" / "exr_usd_jpy_2019-01-01.csv.gz").read_bytes()
        ).decode()
        mdom = markets_domain_from_rates(parse_csv(text), "fixture://ecb", "e" * 64)
        got = build(mdom, markets_first, last, resolve_at)
        items += got
        p_ml.update(rp.stateless({"markets": MarketsModel()}, got))
    return items, p_ml


@lab.command("own-update")
@click.option("--apply", "apply_", is_flag=True, help="Not wired yet; the default is a dry run.")
@click.option("--candidate-brier", type=float, default=None, help="Window Brier of the candidate.")
@click.pass_obj
def lab_own_update(obj: Ctx, apply_: bool, candidate_brier: float | None) -> None:
    """Daily `llm_own` step: rolling scores, promote-or-keep, drift alarm (ledger read only)."""
    import json

    from arena.lab import own_update as ou
    from arena.scoring.core import load as load_record

    r = ou.report(load_record(obj.ledger), obj.day, candidate_brier)
    click.echo(json.dumps(ou.as_dict(r), indent=1, default=str))
    if apply_:
        click.echo("apply is not wired yet: the candidate adapter comes from training", err=True)


@lab.group("tsfm")
def lab_tsfm() -> None:
    """Our own small time-series transformer (tsfm-own-r1): train, evaluate."""


@lab_tsfm.command("run")
@click.option(
    "--cache-dir", type=click.Path(exists=True, path_type=Path), default=Path("data_cache")
)
@click.option("--seeds", default="0,1,2", show_default=True, help="Headline is the first.")
@click.option("--depth", default=2, show_default=True)
@click.option(
    "--prereg", type=click.Path(exists=True, path_type=Path), default="lab/prereg/tsfm-own-r1.md"
)
@click.option(
    "--out",
    type=click.Path(path_type=Path),
    default=Path("evals/results/lab-tsfm-own-r1.json"),
)
@click.option(
    "--weights-out", type=click.Path(path_type=Path), default=Path("evals/tsfm/tsfm-own-r1.pt")
)
@click.pass_obj
def lab_tsfm_run(
    obj: Ctx,
    cache_dir: Path,
    seeds: str,
    depth: int,
    prereg: Path,
    out: Path,
    weights_out: Path,
) -> None:
    """Pretrain, mid-train and post-train the transformer, then compare it with LightGBM on the
    test year (an evaluation, never the live record). Reads only the SMARD cache."""
    import hashlib
    from datetime import date as _date

    from arena.backtest import decision_value as dv
    from arena.backtest.power_profile import load_cached_days
    from arena.lab.tsfm import report as rp

    days, odd = load_cached_days(cache_dir)
    if not days:
        raise click.ClickException(f"no cached SMARD hourly prices under {cache_dir}")
    study = rp.study(
        days,
        seeds=[int(s) for s in seeds.split(",")],
        depth=depth,
        weights_out=weights_out,
        val=(_date(2025, 6, 1), _date(2025, 10, 31)),
        test=(_date(2025, 11, 1), _date(2026, 10, 31)),
    )
    result = rp.to_lab_result(
        study,
        created_at=obj.clock.now().date().isoformat(),
        prereg_sha256=hashlib.sha256(prereg.read_bytes()).hexdigest(),
        data_sha256=dv.days_sha256(days),
        days_left_out=odd,
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(result.model_dump_json(indent=1) + "\n", encoding="utf-8")
    for name, m in result.metrics.items():
        click.echo(f"{name}: {m}")


@lab.command("residual-tx")
@click.option(
    "--cache-dir", type=click.Path(exists=True, path_type=Path), default=Path("data_cache")
)
@click.option(
    "--prereg", type=click.Path(exists=True, path_type=Path), default="lab/prereg/residual-tx-r1.md"
)
@click.option(
    "--out",
    type=click.Path(path_type=Path),
    default=Path("evals/results/lab-residual-tx-r1.json"),
)
@click.pass_obj
def lab_residual_tx(obj: Ctx, cache_dir: Path, prereg: Path, out: Path) -> None:
    """A residual transformer over LightGBM, scored once on the test year (evaluation)."""
    import hashlib
    from datetime import date as _date

    from arena.backtest import decision_value as dv
    from arena.backtest.power_profile import load_cached_days
    from arena.lab import residual_tx as rx

    days, _odd = load_cached_days(cache_dir)
    if not days:
        raise click.ClickException(f"no cached SMARD hourly prices under {cache_dir}")
    val, test = (_date(2025, 6, 1), _date(2025, 10, 31)), (_date(2025, 11, 1), _date(2026, 10, 31))
    lg_val = dv.predict_period(days, *val, retrain_days=91)
    lg_test = dv.predict_period(days, *test, retrain_days=91)
    study = rx.study(days, lg_val, lg_test)
    result = rx.to_result(
        study,
        created_at=obj.clock.now().date().isoformat(),
        prereg_sha256=hashlib.sha256(prereg.read_bytes()).hexdigest(),
        data_sha256=dv.days_sha256(days),
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(result.model_dump_json(indent=1) + "\n", encoding="utf-8")
    for name, m in result.metrics.items():
        click.echo(f"{name}: {m}")


@lab.command("nanoforecaster")
@click.option("--depth", default=2, show_default=True)
@click.option("--pre-steps", default=300, show_default=True)
@click.option("--epochs", default=4, show_default=True)
@click.option("--limit", type=int, default=None, help="Rows per split (smoke runs only).")
@click.option(
    "--prereg",
    type=click.Path(exists=True, path_type=Path),
    default="lab/prereg/nanoforecaster-r1.md",
)
@click.option(
    "--out",
    type=click.Path(path_type=Path),
    default=Path("evals/results/lab-nanoforecaster-r1.json"),
)
@click.pass_obj
def lab_nanoforecaster(
    obj: Ctx, depth: int, pre_steps: int, epochs: int, limit: int | None, prereg: Path, out: Path
) -> None:
    """Train the tiny byte-level GPT on the SFT split and score the test sets once (K5)."""
    import hashlib

    from arena.lab.nanoforecaster import run as nf

    root = Path()
    res = nf.run(root, depth=depth, pre_steps=pre_steps, epochs=epochs, limit=limit)
    data = (root / "lab" / "data" / "forecast-sft" / "manifest.json").read_bytes()
    result = nf.to_result(
        res,
        root=root,
        created_at=obj.clock.now().date().isoformat(),
        prereg_sha256=hashlib.sha256(prereg.read_bytes()).hexdigest(),
        data_sha256=hashlib.sha256(data).hexdigest(),
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(result.model_dump_json(indent=1) + "\n", encoding="utf-8")
    for name, m in result.metrics.items():
        click.echo(f"{name}: {m}")


@lab.command("autoresearch")
@click.option(
    "--cache-dir", type=click.Path(exists=True, path_type=Path), default=Path("data_cache")
)
@click.option("--max-trials", default=30, show_default=True, help="Fixed in the prereg.")
@click.option("--seed", default=0, show_default=True)
@click.option(
    "--prereg",
    type=click.Path(exists=True, path_type=Path),
    default="lab/prereg/autoresearch-r1.md",
)
@click.option(
    "--out",
    type=click.Path(path_type=Path),
    default=Path("evals/results/lab-autoresearch-r1.json"),
)
@click.option("--log-dir", type=click.Path(path_type=Path), default=Path("evals/autoresearch"))
@click.pass_obj
def lab_autoresearch(
    obj: Ctx, cache_dir: Path, max_trials: int, seed: int, prereg: Path, out: Path, log_dir: Path
) -> None:
    """Capped, logged search over the transformer's configuration (autoresearch-r1).

    Trials are scored on validation days only; the best one is scored once on the test year.
    A seeded search, not an agent; nothing is committed or reset."""
    import hashlib
    from datetime import date as _date

    from arena.backtest import decision_value as dv
    from arena.backtest.power_profile import load_cached_days
    from arena.lab import autoresearch as ar
    from arena.lab.tsfm import report as rp
    from arena.lab.tsfm import search as sr

    days, odd = load_cached_days(cache_dir)
    if not days:
        raise click.ClickException(f"no cached SMARD hourly prices under {cache_dir}")
    val = (_date(2025, 6, 1), _date(2025, 10, 31))
    test = (_date(2025, 11, 1), _date(2026, 10, 31))
    trials = ar.run_search(
        sr.SPACE, sr.DEFAULT, sr.make_evaluate(days, val), seed=seed, max_trials=max_trials
    )
    log_dir.mkdir(parents=True, exist_ok=True)
    (log_dir / "results.tsv").write_text(ar.results_tsv(trials), encoding="utf-8")
    (log_dir / "progress.svg").write_text(ar.progress_svg(trials), encoding="utf-8")
    best = ar.best_trial(trials)
    lg_test = dv.predict_period(days, *test, retrain_days=91)
    final = sr.final_scores(
        days,
        best.config,
        sr.DEFAULT,
        val=val,
        test=test,
        lightgbm_test=lg_test,
        once=ar.Once(),
    )
    result = rp.autoresearch_result(
        trials,
        best,
        final,
        created_at=obj.clock.now().date().isoformat(),
        prereg_sha256=hashlib.sha256(prereg.read_bytes()).hexdigest(),
        data_sha256=dv.days_sha256(days),
        days_left_out=odd,
        space_size=ar.grid_size(sr.SPACE),
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(result.model_dump_json(indent=1) + "\n", encoding="utf-8")
    for name, m in result.metrics.items():
        click.echo(f"{name}: {m}")


@lab.command("tokenizer-study")
@click.option("--tokenizer", type=click.Path(exists=True, path_type=Path), required=True)
@click.option("--revision", required=True, help="Hugging Face revision of the tokenizer file.")
@click.option(
    "--corpus",
    type=click.Path(exists=True, path_type=Path),
    default=Path("lab/data/forecast-sft/train.jsonl.gz"),
)
@click.option(
    "--out",
    type=click.Path(path_type=Path),
    default=Path("evals/results/lab-tokenizer-study-r1.json"),
)
@click.pass_obj
def lab_tokenizer_study(obj: Ctx, tokenizer: Path, revision: str, corpus: Path, out: Path) -> None:
    """Measure how the pinned model's tokenizer reads control strings and numbers in our prompts."""
    import hashlib

    from tokenizers import Tokenizer

    from arena.lab import tokenizer_study as ts

    tok = Tokenizer.from_file(str(tokenizer))
    rows = ts.study(tok, ts.load_users(corpus))
    result = ts.to_result(
        rows,
        created_at=obj.clock.now().date().isoformat(),
        tokenizer_sha256=hashlib.sha256(tokenizer.read_bytes()).hexdigest(),
        corpus_sha256=hashlib.sha256(corpus.read_bytes()).hexdigest(),
        revision=revision,
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(result.model_dump_json(indent=1) + "\n", encoding="utf-8")
    for name, m in rows.items():
        click.echo(f"{name}: {m}")


@lab_tsfm.command("export")
@click.option(
    "--cache-dir", type=click.Path(exists=True, path_type=Path), default=Path("data_cache")
)
@click.option(
    "--weights",
    type=click.Path(exists=True, path_type=Path),
    default=Path("evals/tsfm/tsfm-own-r1.pt"),
)
@click.option("--out-dir", type=click.Path(path_type=Path), default=Path("evals/tsfm"))
def lab_tsfm_export(cache_dir: Path, weights: Path, out_dir: Path) -> None:
    """Write the weights as float32 files and the price history the browser demo reads."""
    import json
    from datetime import date as _date

    from arena.backtest.power_profile import load_cached_days
    from arena.lab.tsfm import export as ex

    days, _ = load_cached_days(cache_dir)
    man = ex.export(ex.load_model(weights), out_dir)
    hist = ex.history_payload(days, _date(2025, 11, 1), _date(2026, 10, 31))
    (out_dir / "tsfm-history.json").write_text(
        json.dumps(hist, sort_keys=True, separators=(",", ":")) + "\n", encoding="utf-8"
    )
    click.echo(f"weights {man['bytes']} bytes, history {len(hist['days'])} days")
