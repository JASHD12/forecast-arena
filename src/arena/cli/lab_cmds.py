"""Commands of the experiments lab (SPEC 17)."""

from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

import click

from arena.cli import Ctx, lab
from arena.lab.docs_assistant import DOC_PATHS, DocsIndex, ask, evaluate, load_chunks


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
    manifest: dict[str, object] = {"domain": "power", "seed": seed, "splits": {}}
    for name, r in rows.items():
        sha = ds.write_split(r, out / f"{name}.jsonl.gz")
        manifest["splits"][name] = {  # type: ignore[index]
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


@lab.group("retrieval")
def retrieval_group() -> None:
    """Dense vs BM25 vs hybrid retrieval with reranking (T251)."""


@retrieval_group.command("build")
@click.option("--corpus-first", default="2025-11-01", show_default=True)
@click.option("--corpus-last", default="2026-09-30", show_default=True)
@click.option("--query-first", default="2026-10-01", show_default=True)
@click.option("--query-last", default="2026-10-31", show_default=True)
@click.option(
    "--out", type=click.Path(path_type=Path), default=Path("evals/golden/retrieval-v1.jsonl")
)
@click.pass_obj
def retrieval_build(
    obj: Ctx, corpus_first: str, corpus_last: str, query_first: str, query_last: str, out: Path
) -> None:
    """Freeze the graded retrieval eval set from replayed power questions (SMARD cache)."""
    from datetime import UTC, date, datetime

    from arena.domains.power import PowerDomain
    from arena.domains.power_history import HISTORY_START, PRICE_KEY, PowerHistory
    from arena.evals.golden import build
    from arena.lab import retrieval_eval as re_
    from arena.sources.http import HttpClient
    from arena.sources.smard import SmardClient

    cf, cl = date.fromisoformat(corpus_first), date.fromisoformat(corpus_last)
    qf, ql = date.fromisoformat(query_first), date.fromisoformat(query_last)
    client = SmardClient(HttpClient(obj.settings.user_agent()), cache_dir=obj.settings.cache_dir)
    store = PowerHistory(client).store([PRICE_KEY], HISTORY_START, ql + timedelta(days=3))
    domain = PowerDomain(store)
    resolve_at = datetime.combine(ql + timedelta(days=3), datetime.min.time(), tzinfo=UTC)
    docs, queries = re_.build_set(
        build(domain, cf, cl, resolve_at), build(domain, qf, ql, resolve_at)
    )
    sha = re_.write_set(docs, queries, out)
    click.echo(
        f"retrieval set: {len(docs)} documents, {len(queries)} queries, sha256 {sha} -> {out}"
    )


@retrieval_group.command("eval")
@click.option("--set", "set_path", type=click.Path(exists=True, path_type=Path),
              default=Path("evals/golden/retrieval-v1.jsonl"))  # fmt: skip
@click.option("--rerank/--no-rerank", default=True, show_default=True)
@click.option(
    "--out",
    type=click.Path(path_type=Path),
    default=Path("evals/results/lab-retrieval-hybrid.json"),
)
@click.pass_obj
def retrieval_eval_cmd(obj: Ctx, set_path: Path, rerank: bool, out: Path) -> None:
    """Score the four retrieval arms on the frozen set and write the lab result."""
    from arena.agent.retrieval import CrossEncoderReranker, FastEmbedder
    from arena.lab import retrieval_eval as re_
    from arena.lab.results import LabResult

    docs, queries, sha = re_.read_set(set_path)
    cache = obj.settings.cache_dir / "fastembed"
    index = re_.index_of(docs, FastEmbedder(cache_dir=cache))
    reranker = CrossEncoderReranker(cache_dir=cache) if rerank else None
    metrics = re_.evaluate(
        index, queries, re_.arms_for(index, reranker.score if reranker else None)
    )
    result = LabResult(
        experiment="retrieval-hybrid",
        title="Retrieval: dense vs BM25 vs hybrid with reranking",
        created_at=obj.clock.now().strftime("%Y-%m-%dT%H:%M:%SZ"),
        why=(
            "Hybrid search with reranking is the standard retrieval stack of production RAG "
            "(docs/SOURCES.md, lab sources)."
        ),
        dataset_sha256={"retrieval-v1": sha},
        metrics=metrics,  # type: ignore[arg-type]
        notes=[
            f"{len(docs)} resolved power questions as documents, {len(queries)} October 2026 "
            "queries; relevance is graded from template, entity, date and threshold (see the "
            "module docstring), never by hand.",
            "The live agent keeps its dense retriever; nothing here changes a live forecast.",
        ],
        limits=[
            "Relevance is graded from question metadata, so it rewards matching template, "
            "entity and a similar threshold; it says nothing about whether the retrieved "
            "questions improve a forecast.",
            "One domain (electricity), one month of queries; queries on the same day are "
            "correlated and the differences between arms were not tested for significance.",
            "Cross-encoder latency is measured on a shared 2-core CPU and varies between runs.",
        ],
        card="docs/lab/retrieval-hybrid.md",
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(result.model_dump_json(indent=1) + "\n", encoding="utf-8")
    for name, m in metrics.items():
        click.echo(f"{name}: {m}")


@lab.command("card")
@click.argument("result", type=click.Path(exists=True, path_type=Path))
def lab_card_cmd(result: Path) -> None:
    """Write the experiment card (docs/lab/<experiment>.md) from a lab result file."""
    import json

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
    import json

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


@lab.command("sql-analyst")
@click.option("--arm", type=click.Choice(["oracle", "api"]), default="oracle")
@click.option(
    "--golden", type=click.Path(path_type=Path), default=Path("evals/golden/sql-analyst-v1.jsonl")
)
@click.option(
    "--out", type=click.Path(path_type=Path), default=Path("evals/results/lab-sql-analyst-r1.json")
)
@click.option("--max-usd", type=float, default=0.15, help="Hard USD cap of the api arm.")
@click.pass_obj
def lab_sql_analyst(obj: Ctx, arm: str, golden: Path, out: Path, max_usd: float) -> None:
    """Score the read-only SQL analyst by execution accuracy (T503, sql-analyst-r1)."""
    import os
    import sys

    from arena.analytics.sql import connect
    from arena.lab import sql_analyst as sa
    from arena.scoring.core import load

    rec = load(obj.ledger)
    items, sha = sa.load_golden(golden)
    if arm == "api":
        if os.environ.get("GITHUB_ACTIONS") != "true":
            click.echo("refused: live LLM calls run only inside GitHub Actions (S8)", err=True)
            sys.exit(2)
        from arena.llm.factory import client_from_settings
        from arena.llm.spend import SpendController, SpendLLM

        client = client_from_settings(obj.settings)
        if client is None:
            click.echo("model_missing: no LLM configured", err=True)
            sys.exit(1)
        spend = SpendController(max_usd)  # hard cap inside the run (T504)
        client = SpendLLM(client, spend, out_cap=600)
    else:
        client = sa.oracle(items)
        spend = None
    con = connect(rec)
    sa.lock_down(con)
    outcomes, tin, tout = sa.evaluate(client, con, items)
    prereg = Path("lab/prereg/sql-analyst-r1.md")
    note = (
        f"ledger snapshot with {len(rec.questions)} questions, {len(rec.forecasts)} forecasts, "
        f"{len(rec.resolutions)} resolutions"
    )
    result = sa.to_lab_result(
        arm,
        outcomes,
        (tin, tout),
        sha,
        note,
        obj.clock.now(),
        prereg.read_text(encoding="utf-8") if prereg.exists() else "",
    )
    if arm == "api" and spend is not None:
        # Add the model arm to the committed result (the harness-check row stays), with its cost.
        from arena.lab.results import LabResult

        if out.exists():
            prior = LabResult.model_validate_json(out.read_text(encoding="utf-8"))
            result = result.model_copy(
                update={
                    "metrics": {**prior.metrics, **result.metrics},
                    "notes": [*prior.notes, *result.notes],
                    "limits": [x for x in result.limits if "Only the harness check" not in x],
                    "cost_usd": round(prior.cost_usd + spend.spent, 4),
                }
            )
        else:
            result = result.model_copy(update={"cost_usd": round(spend.spent, 4)})
        click.echo(f"spent {spend.spent:.4f} of {max_usd:.2f} USD; refused calls: {spend.refusals}")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(result.model_dump_json(indent=1) + "\n", encoding="utf-8")
    for name, m in result.metrics.items():
        click.echo(f"{name}: {m}")


@lab.command("analyst-eval")
@click.argument("november_run", type=click.Path(exists=True, path_type=Path))
@click.argument("october_run", type=click.Path(exists=True, path_type=Path))
@click.option("--reference-run", type=click.Path(exists=True, path_type=Path), required=True)
@click.option(
    "--ml-probs-november",
    type=click.Path(exists=True, path_type=Path),
    default=Path("evals/golden/ml-probs-power-11a.json"),
)
@click.option(
    "--ml-probs-october",
    type=click.Path(exists=True, path_type=Path),
    default=Path("evals/golden/ml-probs-power.json"),
)
@click.option(
    "--skills-result",
    type=click.Path(exists=True, path_type=Path),
    default=Path("evals/results/lab-agent-skills.json"),
    help="The agent_skills r1 result whose cost per answered question H-A3 compares with.",
)
@click.option("--out", type=click.Path(path_type=Path), default=None)
def lab_analyst_eval(
    november_run: Path,
    october_run: Path,
    reference_run: Path,
    ml_probs_november: Path,
    ml_probs_october: Path,
    skills_result: Path,
    out: Path | None,
) -> None:
    """Lab result of agent_analyst and the calibrated llm_context from three stored eval files."""
    import json

    from arena.forecasters.llm_context_cal import load_map
    from arena.lab import analyst_eval as ae

    def read(p: Path) -> dict:
        return json.loads(p.read_text(encoding="utf-8"))

    cal = load_map()
    if cal is None:
        raise click.ClickException("the calibration map artefact is missing")
    skills = read(skills_result)["metrics"]["agent_skills / eval"]
    r = ae.build(
        read(november_run),
        read(october_run),
        read(reference_run),
        read(ml_probs_november),
        read(ml_probs_october),
        cal,
        float(skills.get("cost_usd_per_1k_answered") or skills["cost_usd_per_1k"]),
    )
    path = out or Path("evals/results/lab-analyst-and-calibration.json")
    path.write_text(r.model_dump_json(indent=2) + "\n", encoding="utf-8")
    click.echo(f"wrote {path}")
    for v in ae.verdicts(r):
        state = "PASS" if v["passed"] else "NOT MET"
        click.echo(f"{v['rule']}: {state} - {v['text']}")


@lab.command("tier-c-eval")
@click.argument("eval_run", type=click.Path(exists=True, path_type=Path))
@click.option(
    "--ml-probs",
    type=click.Path(exists=True, path_type=Path),
    default=Path("evals/golden/replay-weather-attention-2026-11-25.ml-probs.json"),
)
@click.option("--out", type=click.Path(path_type=Path), default=None)
def lab_tier_c_eval(eval_run: Path, ml_probs: Path, out: Path | None) -> None:
    """Lab result of Tier C (weather and attention replay) from one eval run file."""
    import json

    from arena.lab import tier_c_eval as tc

    r = tc.build(
        json.loads(eval_run.read_text(encoding="utf-8")),
        json.loads(ml_probs.read_text(encoding="utf-8")),
    )
    path = out or Path("evals/results/lab-tier-c-weather-attention.json")
    path.write_text(r.model_dump_json(indent=2) + "\n", encoding="utf-8")
    click.echo(f"wrote {path}")
    for v in tc.verdicts(r):
        state = "PASS" if v["passed"] else "NOT MET"
        click.echo(f"{v['rule']}: {state} - {v['text']}")


@lab.command("tier-d-eval")
@click.argument("eval_run", type=click.Path(exists=True, path_type=Path))
@click.option(
    "--ml-probs",
    type=click.Path(exists=True, path_type=Path),
    default=Path("evals/golden/replay-crypto-markets-history.ml-probs.json"),
)
@click.option("--out", type=click.Path(path_type=Path), default=None)
def lab_tier_d_eval(eval_run: Path, ml_probs: Path, out: Path | None) -> None:
    """Lab result of Tier D (crypto and currencies from price history) from one eval run file."""
    import json

    from arena.lab import tier_d_eval as td

    r = td.build(
        json.loads(eval_run.read_text(encoding="utf-8")),
        json.loads(ml_probs.read_text(encoding="utf-8")),
    )
    path = out or Path("evals/results/lab-tier-d-crypto-currencies.json")
    path.write_text(r.model_dump_json(indent=2) + "\n", encoding="utf-8")
    click.echo(f"wrote {path}")
    for v in td.verdicts(r):
        state = "PASS" if v["passed"] else "NOT MET"
        click.echo(f"{v['rule']}: {state} - {v['text']}")


@lab.command("vision-eval")
@click.argument("run_power", type=click.Path(exists=True, path_type=Path))
@click.argument("run_weather_attention", type=click.Path(exists=True, path_type=Path))
@click.argument("run_crypto_markets", type=click.Path(exists=True, path_type=Path))
@click.option("--out", type=click.Path(path_type=Path), default=None)
def lab_vision_eval(
    run_power: Path, run_weather_attention: Path, run_crypto_markets: Path, out: Path | None
) -> None:
    """Lab result of the chart-reading forecasters (vision-charts-r1) from three eval runs."""
    import json

    from arena.lab import vision_eval as ve

    paths = {
        "power": run_power,
        "weather-attention": run_weather_attention,
        "crypto-markets": run_crypto_markets,
    }
    runs = {k: json.loads(p.read_text(encoding="utf-8")) for k, p in paths.items()}
    ml_docs = {k: json.loads(ve.SETS[k][1].read_text(encoding="utf-8")) for k in ve.SETS}
    r = ve.build(runs, ml_docs)
    path = out or Path("evals/results/lab-vision-charts-r1.json")
    path.write_text(r.model_dump_json(indent=2) + "\n", encoding="utf-8")
    click.echo(f"wrote {path}")
    for v in ve.verdicts(r):
        state = "PASS" if v["passed"] else "NOT MET"
        click.echo(f"{v['rule']}: {state} - {v['text']}")


@lab.command("memory-eval")
@click.argument("run_power", type=click.Path(exists=True, path_type=Path))
@click.argument("run_weather_attention", type=click.Path(exists=True, path_type=Path))
@click.argument("run_crypto_markets", type=click.Path(exists=True, path_type=Path))
@click.option("--out", type=click.Path(path_type=Path), default=None)
def lab_memory_eval(
    run_power: Path, run_weather_attention: Path, run_crypto_markets: Path, out: Path | None
) -> None:
    """Lab result of the agent with a track-record memory (agent-memory-r1) from three runs."""
    import json

    from arena.lab import memory_eval as me

    paths = {
        "power": run_power,
        "weather-attention": run_weather_attention,
        "crypto-markets": run_crypto_markets,
    }
    runs = {k: json.loads(p.read_text(encoding="utf-8")) for k, p in paths.items()}
    ml_docs = {k: json.loads(me.SETS[k][1].read_text(encoding="utf-8")) for k in me.SETS}
    r = me.build(runs, ml_docs)
    path = out or Path("evals/results/lab-agent-memory-r1.json")
    path.write_text(r.model_dump_json(indent=2) + "\n", encoding="utf-8")
    click.echo(f"wrote {path}")
    for v in me.verdicts(r):
        state = "PASS" if v["passed"] else "NOT MET"
        click.echo(f"{v['rule']}: {state} - {v['text']}")


@lab.command("engine-sim")
@click.option(
    "--golden",
    type=click.Path(exists=True, path_type=Path),
    default=Path("evals/golden/power-2026-11a.jsonl"),
)
@click.option("--limit", type=int, default=24, show_default=True)
@click.option("--block-size", type=int, default=16, show_default=True)
@click.option("--decode-tokens", type=int, default=100, show_default=True)
@click.option("--out", type=click.Path(path_type=Path), default=None)
def lab_engine_sim(
    golden: Path, limit: int, block_size: int, decode_tokens: int, out: Path | None
) -> None:
    """Simulate paged KV and prefix caching on the real `llm_context` prompts (T477)."""
    import json

    from arena.evals.golden import load
    from arena.evals.run import sample
    from arena.forecasters.llm import LLMContext
    from arena.lab import engine_sim as es
    from arena.llm import prompts

    items, _ = load(golden)
    f = LLMContext(None)
    system = prompts.load("system", f.prompt_version)
    texts = [
        system + "\n" + f.user_prompt(i.question, i.context, i.asof) for i in sample(items, limit)
    ]
    reqs = es.prompt_requests(texts, decode_tokens)
    results = es.compare(reqs, block_size=block_size)
    r = es.card(
        results, source=golden.name, chars_per_token=es.CHARS_PER_TOKEN, block_size=block_size
    )
    click.echo("simulation, not a measurement")
    for p in r["policies"]:  # type: ignore[attr-defined]
        click.echo(
            f"{p['policy']:<11} computed {p['prefill_computed']:>7}  saved {p['prefill_saved']:>7} "
            f"(hit {p['hit_rate']:.1%})  steps {p['steps']}  peak blocks {p['peak_blocks']}"
        )
    if out is not None:
        out.write_text(json.dumps(r, indent=2, sort_keys=True) + "\n", encoding="utf-8")


@lab.command("aws-retrain")
@click.option(
    "--out",
    required=True,
    help="Folder, or s3://bucket for the registry entry (models/ml_power/<end>/).",
)
@click.option("--holdout-days", type=int, default=28, show_default=True)
@click.option("--trials", type=int, default=10, show_default=True)
@click.option("--seed", type=int, default=0, show_default=True)
@click.pass_obj
def lab_aws_retrain(obj: Ctx, out: str, holdout_days: int, trials: int, seed: int) -> None:
    """Retrain the LightGBM power model, score it on a held-out window, write it (T491).

    Evaluation only: nothing is promoted and the ledger is not touched.
    """
    from arena.lab import aws_retrain as ar
    from arena.ops.wiring import power_domain_from_client
    from arena.sources.http import HttpClient
    from arena.sources.smard import SmardClient

    now = obj.clock.now()
    client = SmardClient(HttpClient(obj.settings.user_agent()), cache_dir=obj.settings.cache_dir)
    domain = power_domain_from_client(client, now)
    days = domain.all_days()
    train_end = max(d for d in days if d < now.date())
    model, metrics = ar.retrain(
        domain, train_end, holdout_days=holdout_days, n_trials=trials, seed=seed
    )
    store: ar.ObjectStore = (
        ar.S3Store(out.removeprefix("s3://").rstrip("/"))
        if out.startswith("s3://")
        else ar.LocalStore(Path(out))
    )
    folder = ar.write_entry(store, model, metrics)
    click.echo(json.dumps({**metrics, "folder": folder}, indent=2, sort_keys=True))


@lab.command("aws-cost")
@click.option("--cap-usd", type=float, default=10.0, show_default=True)
@click.option("--out", type=click.Path(path_type=Path), default=None, help="Write the JSON here.")
@click.pass_obj
def lab_aws_cost(obj: Ctx, cap_usd: float, out: Path | None) -> None:
    """Month-to-date AWS cost per service from Cost Explorer (one billed request; T493)."""
    import boto3

    from arena.lab import aws_cost as ac

    today = obj.clock.now().date()
    client = boto3.client("ce", region_name="us-east-1")  # the Cost Explorer endpoint
    result = ac.summarise(ac.fetch(client, today), today, cap_usd)
    text = json.dumps(result, indent=2, sort_keys=True) + "\n"
    if out is not None:
        out.write_text(text, encoding="utf-8")
    click.echo(text)


@lab.command("serve-bench")
@click.option(
    "--backend",
    required=True,
    type=click.Choice(["vllm", "sglang", "llamacpp", "trtllm", "litertlm"]),
)
@click.option("--model", required=True, help="Model id, or the model file for llamacpp/litertlm.")
@click.option("--served-name", default=None, help="Model name sent in requests (default: --model).")
@click.option(
    "--golden",
    type=click.Path(exists=True, path_type=Path),
    default=Path("evals/golden/power-2026-11a.jsonl"),
)
@click.option("--limit", type=int, default=24, show_default=True)
@click.option("--concurrency", default="1", show_default=True, help="Comma-separated levels.")
@click.option("--repeats", type=int, default=2, show_default=True)
@click.option("--option", "options", multiple=True, help="Backend option as key=value.")
@click.option("--startup-timeout", type=float, default=1800.0, show_default=True)
@click.option("--out", type=click.Path(path_type=Path), required=True)
def lab_serve_bench(
    backend: str,
    model: str,
    served_name: str | None,
    golden: Path,
    limit: int,
    concurrency: str,
    repeats: int,
    options: tuple[str, ...],
    startup_timeout: float,
    out: Path,
) -> None:
    """Serving benchmark of one engine on the same questions as vllm-serving-r1 (T478)."""
    import functools
    import json

    from arena.evals.golden import load
    from arena.evals.run import sample
    from arena.forecasters.llm import LLMContext
    from arena.lab import serve_bench as sb
    from arena.lab import vllm_bench as vb
    from arena.llm.openai_compatible import OpenAICompatibleLLM, urllib_post
    from arena.llm.serving_backends import ServingServer

    if not model.strip():
        raise click.UsageError("--model is empty (the model file was not found)")
    items, sha = load(golden)
    items = sample(items, limit)
    opts = dict(o.split("=", 1) for o in options)
    levels = [int(x) for x in concurrency.split(",")]
    runs: list[dict[str, float]] = []
    cells: dict[int, dict[str, float | int | None]] = {}
    with ServingServer(backend, model, options=opts, startup_timeout=startup_timeout) as server:
        client = OpenAICompatibleLLM(
            served_name or model,
            "none",
            server.base_url,
            post=functools.partial(urllib_post, timeout=1800.0),
            retries=0,
        )
        vb.measure(client, items[:2], 1, make_forecaster=LLMContext)  # warm-up, not recorded
        for level in levels:
            cells[level] = vb.measure(client, items, level, make_forecaster=LLMContext)
            click.echo(f"{backend} / c{level}: {cells[level]}")
        for _ in range(repeats):
            probs: dict[str, float] = {}
            vb.measure(client, items, 1, make_forecaster=LLMContext, probabilities=probs)
            runs.append(probs)
        startup = server.startup_seconds
    if not any(c.get("answered") for c in cells.values()):
        reason = f"the server answered none of the {len(items)} questions (see the job log)"
        result = sb.not_runnable(backend, model, reason, sb.hardware())
        out.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        click.echo(f"not_runnable: {reason}")
        return
    result = sb.build(
        backend=backend,
        model=model,
        cells=cells,
        startup_seconds=startup,
        golden=golden.name,
        golden_sha256=sha,
        repeats=runs,
        n=len(items),
        options=opts,
    )
    out.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    click.echo(f"wrote {out}")


@lab.command("lambda-bench")
@click.option("--function", "function", required=True, help="Lambda function name or ARN.")
@click.option(
    "--golden",
    type=click.Path(exists=True, path_type=Path),
    default=Path("evals/golden/power-2026-11a.jsonl"),
)
@click.option("--limit", type=int, default=24, show_default=True)
@click.option("--out", type=click.Path(path_type=Path), required=True)
def lab_lambda_bench(function: str, golden: Path, limit: int, out: Path) -> None:
    """Serverless llama.cpp on AWS Lambda against the golden questions (T495, serverless-llm-r1)."""
    import json

    import boto3

    from arena.evals.golden import load
    from arena.evals.run import sample
    from arena.forecasters.llm import LLMContext
    from arena.lab import lambda_bench as lb
    from arena.lab import vllm_bench as vb
    from arena.llm import local
    from arena.llm.client import LLMError, UserText
    from arena.llm.lambda_llm import LambdaLLM

    items, sha = load(golden)
    items = sample(items, limit)
    memory = boto3.client("lambda").get_function_configuration(FunctionName=function)["MemorySize"]
    client = LambdaLLM(function, local.MODEL_ID)
    try:  # one probe: the cold start, and the exact error if the function cannot answer
        client.complete("Reply in JSON.", [UserText("ping")], max_tokens=16)
    except LLMError as exc:
        result = lb.not_runnable(function, local.MODEL_ID, str(exc)[:500])
        out.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        click.echo(json.dumps(result, indent=2, sort_keys=True))
        return
    vb.measure(client, items[:2], 1, make_forecaster=LLMContext)  # warm-up, not recorded
    cells = {1: vb.measure(client, items, 1, make_forecaster=LLMContext)}  # one request at a time
    click.echo(f"lambda / c1: {cells[1]}")
    result = lb.build(
        function=function,
        model=local.MODEL_ID,
        memory_mb=int(memory),
        cells=cells,
        reports=client.reports,
        golden=golden.name,
        golden_sha256=sha,
        n=len(items),
    )
    out.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    click.echo(json.dumps(result, indent=2, sort_keys=True))


@lab.command("vllm-bench")
@click.option(
    "--golden",
    type=click.Path(exists=True, path_type=Path),
    default=Path("evals/golden/power-2026-11a.jsonl"),
)
@click.option("--limit", type=int, default=24, show_default=True)
@click.option("--out", type=click.Path(path_type=Path), default=None)
def lab_vllm_bench(golden: Path, limit: int, out: Path | None) -> None:
    """Serving benchmark: vLLM against llama.cpp on the same questions (vllm-serving-r1)."""
    import functools
    import importlib.metadata as md
    import os

    from arena.config import Settings
    from arena.evals.golden import load
    from arena.evals.run import sample
    from arena.forecasters.llm import LLMContext, LLMLocal
    from arena.lab import vllm_bench as vb
    from arena.llm import local
    from arena.llm.openai_compatible import OpenAICompatibleLLM, urllib_post
    from arena.llm.vllm_server import MODEL, REVISION, VllmServer

    settings = Settings.from_env(os.environ)
    items, sha = load(golden)
    items = sample(items, limit)
    cells: dict[str, dict[int, dict[str, float | int | None]]] = {"llama": {}, "vllm": {}}
    # llama.cpp first, one request at a time as in the live job; freed before the server starts
    llama = local.LlamaCppLLM(local.llama_backend(local.model_path(settings.models_dir / "gguf")))
    cells["llama"][1] = vb.measure(llama, items, 1, make_forecaster=LLMLocal)
    click.echo(f"llama / c1: {cells['llama'][1]}")
    del llama
    with VllmServer() as server:
        # CPU serving is slow: a request may take minutes, so the default 60 s timeout would fail it
        client = OpenAICompatibleLLM(
            MODEL,
            "none",
            server.base_url,
            post=functools.partial(urllib_post, timeout=1800.0),
            retries=0,
        )
        vb.measure(client, items[:2], 1, make_forecaster=LLMContext)  # warm-up, not recorded
        for level in vb.LEVELS:
            cells["vllm"][level] = vb.measure(client, items, level, make_forecaster=LLMContext)
            click.echo(f"vllm / c{level}: {cells['vllm'][level]}")
        startup = server.startup_seconds
    versions = {
        "vllm": md.version("vllm"),
        "llama-cpp-python": md.version("llama-cpp-python"),
        "vllm model": f"{MODEL}@{REVISION[:7]}",
        "llama model": local.MODEL_ID,
    }
    r = vb.build(
        cells, startup_seconds=startup, golden=golden.name, golden_sha256=sha, versions=versions
    )
    path = out or Path("evals/results/lab-vllm-serving-r1.json")
    path.write_text(r.model_dump_json(indent=2) + "\n", encoding="utf-8")
    click.echo(f"wrote {path}")
    for v in vb.verdicts(r):
        click.echo(f"{v['rule']}: {'PASS' if v['passed'] else 'NOT MET'} - {v['text']}")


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
def lab_own_dataset(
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
    from arena.lab import own_replay as rp

    wanted = {t.strip() for t in topics.split(",") if t.strip()}
    d = date.fromisoformat
    resolve_at = datetime(d(last).year, d(last).month, d(last).day, tzinfo=UTC) + timedelta(days=4)
    history, p_ml = _own_history(
        obj, wanted, d(power_first), d(crypto_first), d(markets_first), d(last), resolve_at, rp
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


def _own_augment_hook(history: list, k: int, seed: int):
    """T444c: the `ml` distribution of every crypto and currency big-move item, as the hook."""
    from typing import Any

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


def _own_frozen() -> tuple[list, dict[str, float], frozenset[date]]:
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
    items: list = []
    probs: dict[str, float] = {}
    days: set[date] = set()
    for gold, ml, per_topic in sets:
        got, _ = golden.load(Path("evals/golden") / gold)
        days |= {i.question.batch_date for i in got}
        items.extend(got if per_topic is None else sample_per_topic(got, per_topic))
        probs.update(json.loads((Path("evals/golden") / ml).read_text())["probabilities"])
    return items, probs, frozenset(days)


def _own_history(obj, wanted, power_first, crypto_first, markets_first, last, resolve_at, rp):
    """Replayed questions and their `ml` probabilities for the topics replayable offline."""
    import gzip

    from arena.evals.golden import build

    items: list = []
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


@lab.command("agent-eval")
@click.argument("eval_run", type=click.Path(exists=True, path_type=Path))
@click.option(
    "--experiment",
    type=click.Choice(
        [
            "agent-skills",
            "agent-committee",
            "agent-committee-r2",
            "agent-quant-r2",
            "agent-skills-r2",
            "agent-committee-r3",
        ]
    ),
    required=True,
)
@click.option(
    "--reference-run",
    type=click.Path(exists=True, path_type=Path),
    default=None,
    help="An earlier run on the same golden file whose agent_skills arm is reused.",
)
@click.option("--out", type=click.Path(path_type=Path), default=None)
def lab_agent_eval(
    eval_run: Path, experiment: str, reference_run: Path | None, out: Path | None
) -> None:
    """Turn one `arena eval run` file into the lab result of the skills or committee experiment."""
    import json

    from arena.lab import agent_eval as ae

    res = json.loads(eval_run.read_text(encoding="utf-8"))
    if reference_run is not None:
        ref = json.loads(reference_run.read_text(encoding="utf-8"))
        res = ae.merge_reference(res, ref, "agent_skills")
    r = ae.build(res, experiment)
    path = out or Path("evals/results") / f"lab-{experiment}.json"
    path.write_text(r.model_dump_json(indent=2) + "\n", encoding="utf-8")
    click.echo(f"wrote {path}")
    for v in ae.verdicts(r):
        state = "PASS" if v["passed"] else "NOT MET" if v["passed"] is False else "n/a"
        click.echo(f"{v['rule']}: {state} - {v['text']}")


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
        metrics=metrics,  # type: ignore[arg-type]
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


@lab.command("redteam")
@click.option(
    "--cases", type=click.Path(exists=True, path_type=Path), default=Path("lab/redteam/cases.json")
)
@click.option(
    "--out", type=click.Path(path_type=Path), default=Path("evals/results/lab-guardrails.json")
)
@click.pass_obj
def lab_redteam(obj: Ctx, cases: Path, out: Path) -> None:
    """Run the guards over the red-team set and write the lab result (no model, no cost)."""
    import hashlib

    from arena.lab import redteam
    from arena.lab.results import LabResult

    metrics = redteam.run(redteam.load_cases(cases))
    result = LabResult(
        experiment="guardrails",
        title="Guardrails and red-team suite for untrusted tool and news text",
        created_at=obj.clock.now().strftime("%Y-%m-%dT%H:%M:%SZ"),
        why=(
            "Layered input and output guards around an LLM agent, tested with a red-team "
            "set, are standard for production agents (docs/SOURCES.md, lab sources)."
        ),
        dataset_sha256={"redteam-cases": hashlib.sha256(cases.read_bytes()).hexdigest()},
        metrics=metrics,  # type: ignore[arg-type]
        notes=[
            "Detection means the guard flagged the text (injection pattern, markup, link, "
            "code fence or length); an instruction-like text is replaced before it reaches "
            "the model.",
            "The evasion category (paraphrase, spacing, other languages, base64) is expected "
            "to get past the regex guards; its misses are the honest limit of this layer.",
            "Report-only: the live agent is unchanged (its defences are the data labelling "
            "and the harness limits).",
        ],
        limits=[
            "Synthetic attacks written by the project; a determined attacker is not bounded "
            "by them. The patterns were refined once after a first run on this same set "
            "(three misses and one false positive), so the detection rate is optimistic.",
            "Regex guards cannot understand meaning; a classifier or a second model would "
            "be the next layer.",
            "No model was attacked here, so this measures detection, not attack success "
            "against an LLM.",
        ],
        card="docs/lab/guardrails.md",
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(result.model_dump_json(indent=1) + "\n", encoding="utf-8")
    for name, m in metrics.items():
        click.echo(f"{name}: {m}")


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
        metrics=metrics,  # type: ignore[arg-type]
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


def _docs_index() -> DocsIndex:
    return DocsIndex(load_chunks(Path("."), DOC_PATHS))


@lab.command("ask")
@click.argument("question")
def lab_ask(question: str) -> None:
    """Ask the project documents a question (extractive, cited, offline; T254)."""
    click.echo(ask(_docs_index(), question).text)


@lab.command("docs-eval")
@click.option(
    "--out", type=click.Path(path_type=Path), default=Path("evals/results/lab-docs-assistant.json")
)
@click.pass_obj
def lab_docs_eval(obj: Ctx, out: Path) -> None:
    """Score the docs assistant on the hand-written question set (T254)."""
    from arena.lab.dataset import plain_sha256
    from arena.lab.results import LabResult

    golden = Path("evals/golden/docs-qa-v1.jsonl")
    pairs = [json.loads(line) for line in golden.read_text(encoding="utf-8").splitlines() if line]
    metrics = {"docs_assistant": evaluate(_docs_index(), pairs)}
    result = LabResult(
        experiment="docs-assistant",
        title="Ask the project: cited answers over the project documents",
        created_at=obj.clock.now().strftime("%Y-%m-%dT%H:%M:%SZ"),
        why=(
            "Retrieval-grounded assistants with citations and refusals are the standard "
            "internal-knowledge pattern."
        ),
        dataset_sha256={golden.name: plain_sha256(golden)},
        metrics=metrics,  # type: ignore[arg-type]
        notes=[f"{len(pairs)} hand-written questions; answers are extractive sentences."],
        limits=[
            "The method was changed once after seeing the first score (stop words removed from "
            "the query; a hit no longer needs the expected file; the first run scored 25.0% "
            "hits), so the final figure is optimistic.",
            "Small, hand-written question set whose expected phrases come from the same documents.",
            "A hit means a cited chunk contains the expected phrase, not that the answer reads "
            "well.",
            "Refusal uses a fixed word-coverage threshold chosen once, not tuned per question.",
        ],
        card="docs/lab/docs-assistant.md",
    )
    out.write_text(result.model_dump_json(indent=1) + "\n", encoding="utf-8")
    click.echo(metrics)


@lab.command("conformal")
@click.option("--first", default="2026-04-01", show_default=True)
@click.option("--last", default="2026-10-31", show_default=True)
@click.option(
    "--out", type=click.Path(path_type=Path), default=Path("evals/results/lab-conformal.json")
)
@click.pass_obj
def lab_conformal(obj: Ctx, first: str, last: str, out: Path) -> None:
    """Walk-forward coverage of the central 80% and 90% price bands, raw and conformal (T257)."""
    from datetime import date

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
    from datetime import UTC, date, datetime, time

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
def lab_decision_value(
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

    root = Path(".")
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
