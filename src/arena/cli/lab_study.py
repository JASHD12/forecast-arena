"""Offline studies of the lab (SPEC 17): bandit, anomaly, regimes, vector database, stacking."""

from __future__ import annotations

import json
from datetime import timedelta
from pathlib import Path

import click

from arena.cli import Ctx, lab


@lab.command("bandit")
@click.option(
    "--out", type=click.Path(path_type=Path), default=Path("evals/results/lab-bandit.json")
)
@click.pass_obj
def lab_bandit(obj: Ctx, out: Path) -> None:
    """Replay the Hedge forecaster on the live record (walk-forward, no leakage; T293)."""
    from arena.forecasters.bandit import EXPERTS
    from arena.lab import bandit_study as bs
    from arena.lab.results import LabResult
    from arena.scoring.core import load

    rec = load(obj.ledger)
    rep = bs.replay(rec.scored)
    if not rep["y"]:
        raise click.ClickException("no questions answered by two experts in the ledger")
    metrics, paired = bs.summarise(rep)
    result = LabResult(
        experiment="bandit",
        title="Online learning of which forecaster to trust (Hedge and Thompson sampling)",
        created_at=obj.clock.now().strftime("%Y-%m-%dT%H:%M:%SZ"),
        why=(
            "Expert-advice and bandit methods are the production form of reinforcement learning "
            "for choosing between models from delayed feedback."
        ),
        metrics=metrics,  # type: ignore[arg-type]  # dict is invariant; pydantic checks the values
        paired=paired,
        notes=[
            f"{len(rep['y'])} live questions answered by at least two experts over "
            f"{len(set(rep['days']))} batch days (the live rehearsal record, replayed "
            "walk-forward with a two-day outcome lag).",
            "The best expert in hindsight is "
            + min((e for e in metrics if e in EXPERTS), key=lambda e: metrics[e]["brier"])
            + ".",
        ],
        limits=[
            "The live record is only a few days long: the weights barely move and every "
            "interval is wide. This is a mechanism check, not evidence that the blend helps.",
            "The best expert in hindsight is a reference, not something that could be played.",
        ],
        card="docs/lab/bandit.md",
    )
    out.write_text(result.model_dump_json(indent=1) + "\n", encoding="utf-8")
    for k, m in metrics.items():
        click.echo(f"{k}: {m}")
    for p in paired:
        click.echo(p)


@lab.command("anomaly")
@click.option(
    "--out", type=click.Path(path_type=Path), default=Path("evals/results/lab-anomaly.json")
)
@click.pass_obj
def lab_anomaly(obj: Ctx, out: Path) -> None:
    """Isolation Forest against a robust z-score on injected faults in real price windows."""
    from datetime import date

    from arena.domains.power import PowerDomain
    from arena.domains.power_history import HISTORY_START, PRICE_KEY, PowerHistory
    from arena.lab import anomaly_study as st
    from arena.lab.results import LabResult
    from arena.sources.http import HttpClient
    from arena.sources.smard import SmardClient

    train, test = (date(2019, 1, 1), date(2024, 12, 31)), (date(2025, 11, 1), date(2026, 10, 31))
    client = SmardClient(HttpClient(obj.settings.user_agent()), cache_dir=obj.settings.cache_dir)
    store = PowerHistory(client).store([PRICE_KEY], HISTORY_START, test[1] + timedelta(days=3))
    res = st.run(PowerDomain(store).all_days(), train, test)
    result = LabResult(
        experiment="anomaly",
        title="Unsupervised data-anomaly detection on price windows (Isolation Forest)",
        created_at=obj.clock.now().strftime("%Y-%m-%dT%H:%M:%SZ"),
        why=(
            "Label-free anomaly detection on incoming data is how production ML teams catch broken "
            "feeds before a model silently uses them."
        ),
        metrics=res["metrics"],
        notes=[
            f"{res['n_windows']} real 28-day windows from {test[0]} to {test[1]} (every third "
            f"day); thresholds from clean windows of {train[0]} to {train[1]} for about 5% false "
            f"alarms: {{k: round(v, 3) for k, v in res['threshold'].items()}}.".replace(
                "{{k: round(v, 3) for k, v in res['threshold'].items()}}",
                str({k: round(v, 3) for k, v in res["threshold"].items()}),
            ),
            "Faults are injected into the latest day only: a spike (one hour times 8), a unit "
            "error (prices divided by 1000), a flat feed and a repeated day.",
        ],
        limits=[
            "Injected faults are synthetic; real feed failures can look different.",
            "A window of 28 days is short; a repeated day is hard for any detector that only "
            "looks at daily statistics.",
        ],
        card="docs/lab/anomaly.md",
    )
    out.write_text(result.model_dump_json(indent=1) + "\n", encoding="utf-8")
    click.echo(json.dumps(res, indent=1))


@lab.command("regimes")
@click.option(
    "--out", type=click.Path(path_type=Path), default=Path("evals/results/lab-regimes.json")
)
@click.pass_obj
def lab_regimes(obj: Ctx, out: Path) -> None:
    """Cluster daily price shapes (k-means) and test the regime as a feature (T294)."""
    from datetime import date

    from arena.domains.power import PowerDomain
    from arena.domains.power_history import HISTORY_START, PRICE_KEY, PowerHistory
    from arena.lab import regimes as rg
    from arena.lab.results import LabResult
    from arena.sources.http import HttpClient
    from arena.sources.smard import SmardClient

    train, test = (date(2019, 1, 1), date(2025, 10, 31)), (date(2025, 11, 1), date(2026, 10, 31))
    client = SmardClient(HttpClient(obj.settings.user_agent()), cache_dir=obj.settings.cache_dir)
    store = PowerHistory(client).store([PRICE_KEY], HISTORY_START, test[1] + timedelta(days=3))
    res = rg.run(PowerDomain(store).all_days(), train, test)
    p = res["paired"]
    result = LabResult(
        experiment="regimes",
        title="Price-regime clustering (k-means) as a feature for the next day's mean price",
        created_at=obj.clock.now().strftime("%Y-%m-%dT%H:%M:%SZ"),
        why=(
            "Unsupervised structure (clusters of daily shapes) is a standard source of features "
            "and of operational monitoring in energy forecasting."
        ),
        metrics=res["metrics"],
        paired=[{"a": "with_regime", "b": "without_regime", "split": "test", **p}],
        notes=[
            f"k = {res['info']['k']} chosen by silhouette on {train[0]} to {train[1]} "
            f"(silhouette by k: {res['info']['silhouette_by_k']}); share of training days per "
            f"regime in percent: {res['regime_share_pct']}.",
            "Pinball loss averaged over the 10%, 50% and 90% quantiles of the next day's mean "
            f"price, test year {test[0]} to {test[1]}; the regime is that of the last known day.",
        ],
        limits=[
            "One market, one year of test days; the interval is a day-block bootstrap.",
            "Backtest-only: nothing changes in the live `ml` forecaster.",
        ],
        card="docs/lab/regimes.md",
    )
    out.write_text(result.model_dump_json(indent=1) + "\n", encoding="utf-8")
    click.echo(json.dumps(res, indent=1))


@lab.command("vectordb")
@click.option("--set", "set_path", type=click.Path(exists=True, path_type=Path),
              default=Path("evals/golden/retrieval-v1.jsonl"))  # fmt: skip
@click.option("--location", default=":memory:", show_default=True, help="Qdrant location or URL.")
@click.option(
    "--out", type=click.Path(path_type=Path), default=Path("evals/results/lab-vectordb.json")
)
@click.pass_obj
def lab_vectordb(obj: Ctx, set_path: Path, location: str, out: Path) -> None:
    """Qdrant against brute-force dense search on the frozen retrieval set (T291)."""
    from datetime import datetime

    from arena.agent.retrieval import FastEmbedder
    from arena.agent.vectorstore import QdrantIndex
    from arena.lab import retrieval_eval as re_
    from arena.lab.results import LabResult

    docs, queries, sha = re_.read_set(set_path)
    emb = FastEmbedder(cache_dir=obj.settings.cache_dir / "fastembed")
    index = re_.index_of(docs, emb)
    qd = QdrantIndex(index.items, emb, location)

    def brute(text: str, asof: datetime, qid: str) -> list[str]:
        return [p.question_id for p, _ in index.search(text, asof, k=10, exclude=qid)]

    def qdrant(text: str, asof: datetime, qid: str) -> list[str]:
        return [p.question_id for p, _ in qd.search(text, asof, k=10, exclude=qid)]

    metrics = re_.evaluate(index, queries, {"dense_numpy": brute, "dense_qdrant": qdrant})
    usable = [q for q in queries if any(g == 2 for g in q["grades"].values())]
    same = [
        set(brute(q["text"], datetime.fromisoformat(q["asof"]), q["id"])[:5])
        == set(qdrant(q["text"], datetime.fromisoformat(q["asof"]), q["id"])[:5])
        for q in usable
    ]
    metrics["dense_qdrant"]["top5_same_set_pct"] = round(100 * sum(same) / len(same), 1)
    result = LabResult(
        experiment="vectordb",
        title="Vector database: Qdrant against brute-force dense search",
        created_at=obj.clock.now().strftime("%Y-%m-%dT%H:%M:%SZ"),
        why="A vector database is the standard retrieval store of production RAG systems.",
        dataset_sha256={"retrieval-v1": sha},
        metrics=metrics,  # type: ignore[arg-type]  # dict is invariant; pydantic checks the values
        notes=[
            f"{len(docs)} documents and {len(usable)} queries of the frozen retrieval set, the "
            f"same embedder for both arms; Qdrant location `{location}` (local mode, no server).",
            "The forecast-time rule (a document must have resolved before the query's as-of "
            "time) is a payload filter inside Qdrant and is covered by unit tests.",
        ],
        limits=[
            "Local mode scans vectors like brute force, so its latency says nothing about a "
            "server with an HNSW index; the CI job `vectordb` runs the same tests against a Qdrant "
            "server container.",
            "Two thousand documents are far below the size where an approximate index matters.",
        ],
        card="docs/lab/vectordb.md",
    )
    out.write_text(result.model_dump_json(indent=1) + "\n", encoding="utf-8")
    for k, m in metrics.items():
        click.echo(f"{k}: {m}")


@lab.command("stacking")
@click.option(
    "--out", type=click.Path(path_type=Path), default=Path("evals/results/lab-stacking.json")
)
@click.pass_obj
def lab_stacking(obj: Ctx, out: Path) -> None:
    """Replay a pandas + scikit-learn Pipeline stacker on the live record (T301)."""
    from arena.lab import stacking_study as st
    from arena.lab.results import LabResult
    from arena.scoring import stats
    from arena.scoring.core import load

    rep = st.replay(load(obj.ledger).scored)
    n_days = len(set(rep["days"]))
    if n_days < 5:
        raise click.ClickException(
            f"only {len(rep['y'])} stacked questions over {n_days} test day(s); need 5 days"
        )
    y = rep["y"]
    metrics = {
        k: {"n": len(v), "brier": round(float(sum(stats.brier_terms(v, y)) / len(v)), 4)}
        for k, v in rep["arms"].items()
    }
    paired = []
    for a, b in (("stacking", "equal_mean"), ("stacking", "ml")):
        iv = stats.paired_brier_difference(rep["days"], rep["arms"][a], rep["arms"][b], y)
        paired.append(
            {
                "a": a,
                "b": b,
                "diff": iv.estimate,
                "lo": iv.low,
                "hi": iv.high,
                "n": iv.n,
                "days": iv.days,
            }
        )
    result = LabResult(
        experiment="stacking",
        title="Stacking with a scikit-learn Pipeline on pandas DataFrames",
        created_at=obj.clock.now().strftime("%Y-%m-%dT%H:%M:%SZ"),
        why=(
            "pandas DataFrames feeding scikit-learn Pipelines and ColumnTransformers are the "
            "everyday modelling stack of most data science teams."
        ),
        metrics=metrics,  # type: ignore[arg-type]  # dict is invariant; pydantic checks the values
        paired=paired,
        notes=[
            f"{len(y)} live questions answered by every peer ({', '.join(st.PEERS)}), replayed "
            "walk-forward with a two-day outcome lag; refitted each batch day."
        ],
        limits=[
            "Only a few live days: the stacker has little to learn from; intervals are wide.",
            "A mechanism check of the DataFrame stack, not a proposal for a new forecaster.",
        ],
        card="docs/lab/stacking.md",
    )
    out.write_text(result.model_dump_json(indent=1) + "\n", encoding="utf-8")
    for k, m in metrics.items():
        click.echo(f"{k}: {m}")
    for p in paired:
        click.echo(p)


@lab.command("selector")
@click.option(
    "--out", type=click.Path(path_type=Path), default=Path("evals/results/lab-selector-r1.json")
)
@click.pass_obj
def lab_selector(obj: Ctx, out: Path) -> None:
    """Walk-forward evaluation of the forecaster selector on the live record (T430)."""
    import hashlib
    from datetime import date as _date

    from arena.lab import selector_study as ss
    from arena.lab.results import LabResult
    from arena.ledger.meta import official_start
    from arena.scoring.core import load

    rec = load(obj.ledger)
    start_s = official_start(obj.ledger)
    start = _date.fromisoformat(start_s) if start_s else None
    res = ss.evaluate(rec, obj.ledger, start)
    metrics: dict[str, dict[str, float | int | str | None]] = {}
    for key, arms in res["tables"].items():
        for arm, m in arms.items():
            metrics[f"{key}/{arm}"] = dict(m)
    verdict_notes = []
    for hid, v in res["verdicts"].items():
        word = "not enough data" if v["met"] is None else ("met" if v["met"] else "not met")
        verdict_notes.append(f"{hid}: {word}.")
    v = res["verdicts"]
    rule = (
        "Decision rule applied: locked questions lead with "
        + ("the selector" if v["H-SEL1"]["met"] and v["H-SEL4"]["met"] else "ml")
        + "; threshold estimates use "
        + ("the P2 selector" if v["H-SEL3"]["met"] else "ml")
        + "."
    )
    paired = [
        {**p, "a": f"{p['a']} [{p['pool']} {p['scope']}]", "b": p["b"]} for p in res["paired"]
    ]
    result = LabResult(
        experiment="selector-r1",
        title="Trained forecaster selector for Ask any question",
        created_at=obj.clock.now().strftime("%Y-%m-%dT%H:%M:%SZ"),
        why=(
            "Choosing the model by its measured record per kind of question is the core of "
            "model routing in production systems."
        ),
        prereg_sha256=hashlib.sha256(Path("lab/prereg/selector-r1.md").read_bytes()).hexdigest(),
        metrics=metrics,
        paired=paired,
        notes=[
            " ".join(verdict_notes),
            rule,
            f"Walk-forward replay on the live record; {res['n_questions']['p1']} questions in P1 "
            f"and {res['n_questions']['p2']} in P2; official start {start_s or 'not set'}. "
            "Rules and hypotheses: lab/prereg/selector-r1.md.",
        ],
        limits=[
            "Few days per cell: the selector may fall back to ml almost everywhere.",
            "Only forecasters that answered a question can be selected for it.",
            "P2 has a reference model for the power topic only.",
        ],
        card="docs/lab/selector-r1.md",
    )
    out.write_text(result.model_dump_json(indent=1) + "\n", encoding="utf-8")
    for hid, v in res["verdicts"].items():
        click.echo(f"{hid}: {v}")
    for k, arms in res["tables"].items():
        click.echo(f"{k}: {arms}")


@lab.command("estimates")
@click.option(
    "--out", type=click.Path(path_type=Path), default=Path("evals/results/lab-estimates-r1.json")
)
@click.pass_obj
def lab_estimates(obj: Ctx, out: Path) -> None:
    """Calibration replay of the on-demand estimates on the live record (T433)."""
    import hashlib

    from arena.lab import estimates_eval as ee
    from arena.lab.results import LabResult
    from arena.scoring.core import load

    rows = ee.cases(load(obj.ledger), obj.ledger)
    summary = ee.summarise(rows)
    if not summary:
        raise click.ClickException("no resolved question has a model distribution yet")
    metrics: dict[str, dict[str, float | int | str | None]] = {
        dom: {"n": s["n"], "brier": s["brier"], "ece": s["ece"], "h_est1": s["h_est1"]}
        for dom, s in summary.items()
    }
    notes = [
        f"{dom}: H-EST1 {s['h_est1']} (ECE {s['ece']}, {s['n']} cases)."
        for dom, s in summary.items()
    ]
    offered = sorted(d for d, s in summary.items() if s["h_est1"] != "not met")
    notes.append(
        "Decision rule applied (prereg): estimates are offered only where H-EST1 is met or not "
        "yet measurable; topics with a measured estimate: "
        + (", ".join(offered) if offered else "none")
        + ". Topics without a record here (power until its forecasts carry meta['dist']) stay "
        "'not yet measured'."
    )
    notes.append(
        "Five thresholds per question at the model's own quantiles 0.1, 0.3, 0.5, 0.7, 0.9; the "
        "distribution is the published meta['dist'] or, for crypto, currencies and weather, "
        "recomputed from the stored morning context. Power is measured once its forecasts carry "
        "meta['dist'] (from 2026-12-04)."
    )
    for dom, s in summary.items():
        notes.append(
            f"Reliability {dom}: "
            + "; ".join(
                f"{b['low']}-{b['high']}: {b['forecast']} vs {b['observed']} (n={b['n']})"
                for b in s["reliability"]
            )
        )
    result = LabResult(
        experiment="estimates-r1",
        title="Calibration of on-demand estimates (any threshold)",
        created_at=obj.clock.now().strftime("%Y-%m-%dT%H:%M:%SZ"),
        why="Checking that a probability computed from a distribution is calibrated is the "
        "standard test of any probabilistic forecast.",
        prereg_sha256=hashlib.sha256(Path("lab/prereg/selector-r1.md").read_bytes()).hexdigest(),
        metrics=metrics,
        notes=notes,
        limits=[
            "Thresholds are drawn at the model's own quantiles: this measures calibration of the "
            "distribution, not skill beyond the model.",
            "Crypto and currencies are centred at zero drift; weather uses fixed error sds.",
            "Attention has no distribution and is not estimated.",
        ],
        card="docs/lab/estimates-r1.md",
    )
    out.write_text(result.model_dump_json(indent=1) + "\n", encoding="utf-8")
    for dom, s in summary.items():
        click.echo(f"{dom}: n={s['n']} brier={s['brier']} ece={s['ece']} H-EST1={s['h_est1']}")


@lab.command("horizon")
@click.option(
    "--out", type=click.Path(path_type=Path), default=Path("evals/results/lab-horizon-r1.json")
)
@click.option("--card", type=click.Path(path_type=Path), default=Path("docs/lab/horizon-r1.md"))
@click.pass_obj
def lab_horizon(obj: Ctx, out: Path, card: Path) -> None:
    """Backtest of estimates two to seven steps ahead for crypto and currencies (T435)."""
    import gzip
    import hashlib
    import json

    from arena.domains.crypto import COINS
    from arena.lab import horizon as hz
    from arena.lab.results import LabResult, card_markdown
    from arena.sources.coingecko import parse_daily
    from arena.sources.ecb import parse_csv

    root = Path("tests/fixtures")
    files = {f"coingecko/{c}_365d.json.gz": root / "coingecko" / f"{c}_365d.json.gz" for c in COINS}
    ecb = root / "ecb" / "exr_usd_jpy_2019-01-01.csv.gz"
    prices = {
        c: parse_daily(
            json.loads(gzip.decompress((root / "coingecko" / f"{c}_365d.json.gz").read_bytes()))
        )
        for c in COINS
    }
    rates = parse_csv(gzip.decompress(ecb.read_bytes()).decode())
    summary = hz.summarise(hz.crypto_cases(prices) + hz.markets_cases(rates))
    metrics: dict[str, dict[str, float | int | str | None]] = {}
    notes = []
    for topic, leads in summary.items():
        for lead, v in leads.items():
            metrics[f"{topic} lead {lead}"] = {
                "n": v["n"], "origins": v["origins"], "brier": v["brier"],
                "brier_half": v["brier_half"], "ece": v["ece"], "h_hor1": v["h_hor1"],
            }  # fmt: skip
            notes.append(
                f"{topic}, lead {lead}: H-HOR1 {v['h_hor1']} (ECE {v['ece']}, {v['n']} cases)."
            )
    met = [f"{t} {k}" for t, m in hz.gate(summary).items() for k, x in m.items() if x == "met"]
    notes.append(
        "BACKTEST on pinned price histories, never the live record (I4). Decision rule "
        "(prereg): the site answers a lead only where H-HOR1 is met here and the topic's "
        "next-day estimate check (H-EST1, live record) is not 'not met'. Met here: "
        + (", ".join(met) or "none")
        + "."
    )
    hashes = {name: hashlib.sha256(path.read_bytes()).hexdigest() for name, path in files.items()}
    hashes["ecb/exr_usd_jpy_2019-01-01.csv.gz"] = hashlib.sha256(ecb.read_bytes()).hexdigest()
    result = LabResult(
        experiment="horizon-r1",
        title="Estimates two to seven steps ahead (crypto and currencies, backtest)",
        created_at=obj.clock.now().strftime("%Y-%m-%dT%H:%M:%SZ"),
        why="Scaling a one-step volatility forecast to longer horizons is the standard way to turn "
        "a risk model into multi-day probabilities; checking its calibration is the standard test.",
        prereg_sha256=hashlib.sha256(Path("lab/prereg/horizon-r1.md").read_bytes()).hexdigest(),
        dataset_sha256=hashes,
        metrics=metrics,
        notes=notes,
        limits=[
            "A backtest of one year of crypto prices and the ECB USD and JPY fixings since 2019.",
            "Returns at long leads overlap, so cases are correlated (hence the origin-day rule).",
            "Weather and power are not measured: no multi-day forecast archive, no lead-two model.",
            "A Student-t with fixed degrees of freedom and zero drift is a simplification.",
        ],
        card="docs/lab/horizon-r1.md",
    )
    out.write_text(result.model_dump_json(indent=1) + "\n", encoding="utf-8")
    card.write_text(card_markdown(result), encoding="utf-8")
    for note in notes:
        click.echo(note)


@lab.command("router")
@click.option(
    "--out", type=click.Path(path_type=Path), default=Path("evals/results/lab-router-r1.json")
)
@click.option(
    "--model-out", type=click.Path(path_type=Path), default=Path("lab/artefacts/ask-router-r1.json")
)
def lab_router(out: Path, model_out: Path) -> None:
    """Fit the intent classifier on the training families, score the test split once (T456)."""
    import hashlib
    import json
    import statistics
    import subprocess
    import sys
    import tempfile
    from datetime import UTC, datetime

    from arena.lab import router as rt
    from arena.lab.results import LabResult

    root = Path.cwd()
    golden_path = root / "evals/golden/ask-router-v1.jsonl"
    golden = rt.load_golden(golden_path)
    with tempfile.TemporaryDirectory() as tmp:
        site = Path(tmp) / "site"
        subprocess.run(  # noqa: S603
            [sys.executable, str(root / "scripts/build_e2e_site.py"), str(site)],
            check=True,
            capture_output=True,
        )
        pack_path = site / "chat" / "pack.json"
        pack = json.loads(pack_path.read_text(encoding="utf-8"))
        extra = rt.chat_v1_rows(root / "evals/golden/chat-v1.jsonl") + rt.lookup_rows(
            [q["title"] for q in pack["questions"]]
        )
        train = [(r["q"], r["intent"]) for r in golden if r["split"] == "train"] + extra
        val = [(r["q"], r["intent"]) for r in golden if r["split"] == "validation"]
        best_c, best_acc = rt.C_GRID[0], -1.0
        for c in rt.C_GRID:
            vec, clf = rt.fit([t for t, _ in train], [y for _, y in train], c)
            acc = rt.classify_metrics(
                [y for _, y in val], rt.predict(vec, clf, [t for t, _ in val])
            )["accuracy"]
            if acc > best_acc:
                best_c, best_acc = c, acc
        vec, clf = rt.fit([t for t, _ in train], [y for _, y in train], best_c)
        model = rt.export(vec, clf, best_c)
        model_out.parent.mkdir(parents=True, exist_ok=True)
        model_out.write_text(json.dumps(model, sort_keys=True, separators=(",", ":")) + "\n")
        size_kb = len(model_out.read_bytes()) / 1024
        pack["router"] = {"model": model, "use": "classifier", "verdicts": {}}
        pack_path.write_text(json.dumps(pack, ensure_ascii=False), encoding="utf-8")
        run = subprocess.run(  # noqa: S603
            [  # noqa: S607
                "node", str(root / "tools/chat-eval/router.js"),
                str(root / "src/arena/site/static/chat.js"), str(pack_path),
                str(golden_path), "test",
            ],
            check=True,
            capture_output=True,
            text=True,
        )  # fmt: skip
    rows = json.loads(run.stdout)
    truth = [r["truth"] for r in rows]
    arms = {"rules": "rules", "rules+classifier": "hybrid", "classifier alone": "classifier"}
    metrics: dict[str, dict[str, float | int | str | None]] = {}
    for label, key in arms.items():
        metrics[label] = dict(rt.classify_metrics(truth, [r[key] for r in rows]))
    fams = [r["family"] for r in rows]
    pa = rt.paired_accuracy(fams, truth, [r["rules"] for r in rows], [r["hybrid"] for r in rows])
    ms = statistics.median(r["ms"] for r in rows)
    h1 = pa["diff"] >= 0.03 and pa["lo"] > 0
    h2 = all(m["missed_refusals"] == 0 for m in metrics.values())
    h3 = size_kb <= 150 and ms < 20
    sel = json.loads(Path("evals/results/lab-selector-r1.json").read_text(encoding="utf-8"))
    h4 = "H-SEL3: met" in " ".join(sel.get("notes", []))
    use = "classifier" if (h1 and h2 and h3) else "rules"
    metrics["decision"] = {"use": use}
    notes = [
        "Intent accuracy, macro-F1, missed refusals, wrong-estimate rate on the test split: "
        + "; ".join(
            f"{k}: {m['accuracy']}, {m['macro_f1']}, {m['missed_refusals']}, "
            f"{m['wrong_estimate_rate']}"
            for k, m in metrics.items()
            if "accuracy" in m
        )
        + ".",
        f"H-RT1 {'met' if h1 else 'not met'} (accuracy difference {pa['diff']:+.4f}, 95% interval "
        f"[{pa['lo']:+.4f}, {pa['hi']:+.4f}]). H-RT2 {'met' if h2 else 'not met'}. "
        f"H-RT3 {'met' if h3 else 'not met'} (model {size_kb:.0f} KB, median {ms:.2f} ms). "
        f"H-RT4 {'met' if h4 else 'not met'} (same data as H-SEL3).",
        f"Decision rule applied: the page routes with {use}.",
        f"Classifier fitted on {len(train)} training texts, C={best_c} chosen on {len(val)} "
        f"validation questions; test split of {len(rows)} questions scored once on the offline "
        "fixture pack.",
    ]
    result = LabResult(
        experiment="router-r1",
        title="Router for Ask any question: rules against a trained intent classifier",
        created_at=datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        why=(
            "Routing each request to the right path or model, with a hard guard in front, is the "
            "common pattern of production LLM applications."
        ),
        prereg_sha256=hashlib.sha256(Path("lab/prereg/router-r1.md").read_bytes()).hexdigest(),
        dataset_sha256={"ask-router-v1": hashlib.sha256(golden_path.read_bytes()).hexdigest()},
        metrics=metrics,
        notes=notes,
        limits=[
            "Synthetic template questions: real visitors may phrase things differently.",
            "Scored on the offline fixture pack (one topic), not the live pack.",
            "Measures the intent, not the quality of the final answer.",
        ],
        card="docs/lab/router-r1.md",
    )
    out.write_text(result.model_dump_json(indent=1) + "\n", encoding="utf-8")
    for k, v in metrics.items():
        click.echo(f"{k}: {v}")
    for n in notes:
        click.echo(n)


@lab.command("ope")
@click.option(
    "--out", type=click.Path(path_type=Path), default=Path("evals/results/lab-ope-r1.json")
)
@click.option(
    "--prereg", type=click.Path(exists=True, path_type=Path), default="lab/prereg/ope-r1.md"
)
@click.pass_obj
def lab_ope(obj: Ctx, out: Path, prereg: Path) -> None:
    """Off-policy estimators checked against full information, and LinUCB walk-forward (ope-r1)."""
    import hashlib

    from arena.lab import ope
    from arena.scoring.core import load

    log = ope.build_log(load(obj.ledger).scored)
    if len(log.ids) < 50:
        raise click.ClickException("too few questions answered by every arm in the ledger")
    result = ope.to_result(
        ope.summarise(log),
        created_at=obj.clock.now().strftime("%Y-%m-%dT%H:%M:%SZ"),
        prereg_sha256=hashlib.sha256(prereg.read_bytes()).hexdigest(),
        ledger_hash=hashlib.sha256("\n".join(log.ids).encode()).hexdigest(),
    )
    out.write_text(result.model_dump_json(indent=1) + "\n", encoding="utf-8")
    for k, m in result.metrics.items():
        click.echo(f"{k}: {m}")
