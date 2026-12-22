"""`arena lab` commands of the area "Serving and products": the SQL analyst, the serving and
Lambda benchmarks, the vLLM and engine studies, AWS retraining and cost, and the docs assistant."""

from __future__ import annotations

import json
from pathlib import Path

import click

from arena.cli import Ctx, lab
from arena.lab.docs_assistant import DOC_PATHS, DocsIndex, ask, evaluate, load_chunks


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
    for p in r["policies"]:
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
    from arena.cloud.store import ObjectStore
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
    store: ObjectStore = (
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
def lab_serve_bench(  # noqa: PLR0913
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


def _docs_index() -> DocsIndex:
    return DocsIndex(load_chunks(Path(), DOC_PATHS))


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
        metrics=metrics,  # type: ignore[arg-type]  # dict is invariant; pydantic checks the values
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
