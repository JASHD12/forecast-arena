"""`arena lab` commands of the area "LLM agents": retrieval, the agent and analyst
evaluations, the tier C and D studies, vision, memory and the red-team guards."""

from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import click

from arena.cli import Ctx, lab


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
    from datetime import UTC, datetime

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
        metrics=metrics,  # type: ignore[arg-type]  # dict is invariant; pydantic checks the values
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

    from arena.forecasters.llm_context_cal import load_map
    from arena.lab import analyst_eval as ae

    def read(p: Path) -> dict[str, Any]:
        data: dict[str, Any] = json.loads(p.read_text(encoding="utf-8"))
        return data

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


@lab.command("model-tier")
@click.argument("runs", nargs=-1, required=True, type=click.Path(exists=True, path_type=Path))
@click.option("--out", type=click.Path(path_type=Path), default=None)
def lab_model_tier(runs: tuple[Path, ...], out: Path | None) -> None:
    """Lab result of the model comparison (model-tier-r1), from one eval run per model."""

    from arena.lab import model_tier as mt

    docs = [json.loads(p.read_text(encoding="utf-8")) for p in runs]
    r = mt.build(docs, json.loads(mt.ML_PROBS.read_text(encoding="utf-8")))
    path = out or mt.OUT
    path.write_text(r.model_dump_json(indent=2) + "\n", encoding="utf-8")
    click.echo(f"wrote {path}")
    for p in r.paired:
        click.echo(
            f"{p['a']} minus {p['b']}: {p['diff']:+.4f} [{p['lo']:+.4f}, {p['hi']:+.4f}] "
            f"n={p['n']}, {p['label']}"
        )


@lab.command("memory-eval")
@click.argument("run_power", type=click.Path(exists=True, path_type=Path))
@click.argument("run_weather_attention", type=click.Path(exists=True, path_type=Path))
@click.argument("run_crypto_markets", type=click.Path(exists=True, path_type=Path))
@click.option("--out", type=click.Path(path_type=Path), default=None)
def lab_memory_eval(
    run_power: Path, run_weather_attention: Path, run_crypto_markets: Path, out: Path | None
) -> None:
    """Lab result of the agent with a track-record memory (agent-memory-r1) from three runs."""

    from arena.lab import memory_eval as me
    from arena.lab.vision_eval import SETS

    paths = {
        "power": run_power,
        "weather-attention": run_weather_attention,
        "crypto-markets": run_crypto_markets,
    }
    runs = {k: json.loads(p.read_text(encoding="utf-8")) for k, p in paths.items()}
    ml_docs = {k: json.loads(SETS[k][1].read_text(encoding="utf-8")) for k in SETS}
    r = me.build(runs, ml_docs)
    path = out or Path("evals/results/lab-agent-memory-r1.json")
    path.write_text(r.model_dump_json(indent=2) + "\n", encoding="utf-8")
    click.echo(f"wrote {path}")
    for v in me.verdicts(r):
        state = "PASS" if v["passed"] else "NOT MET"
        click.echo(f"{v['rule']}: {state} - {v['text']}")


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
        metrics=metrics,  # type: ignore[arg-type]  # dict is invariant; pydantic checks the values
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
