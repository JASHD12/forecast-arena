"""The 'For recruiters' page (T140): what a working-student posting asks for, mapped to
the page that shows it and the code that does it.

Every entry names files that exist in the repository and that CI runs (a test checks
both), so nothing is listed that the project does not really use (integrity rule I5).
Numbers are not typed here: the page shows live counts from the ledger and links to the
generated backtest and evaluation pages.
"""

from __future__ import annotations

import json
import re
from collections.abc import Sequence
from pathlib import Path
from typing import Any

#: (skill, what it does in this project, site page or "", repository paths)
PROOFS: tuple[tuple[str, str, str, tuple[str, ...]], ...] = (
    (
        "Python, typing, testing",
        "Typed package, mypy, hundreds of unit tests, property-based tests, offline end-to-end "
        "run on every push",
        "status.html",
        ("src/arena", "tests", "Makefile"),
    ),
    (
        "SQL, DuckDB, Parquet, Polars",
        "Open data as Parquet; analytics SQL with DuckDB, shown with its queries; the "
        "analysis notebook cross-checks DuckDB against Polars on the same files",
        "data.html",
        ("src/arena/analytics/sql.py", "notebooks/explore.ipynb"),
    ),
    (
        "dbt",
        "Staging and mart models with tests (unique, not null, accepted values, foreign "
        "keys), built in CI",
        "data.html",
        ("analytics/dbt",),
    ),
    (
        "scikit-learn, calibration",
        "Gradient-boosted quantile regression turned into calibrated probabilities",
        "backtests.html",
        ("src/arena/forecasters/ml_power.py",),
    ),
    (
        "LightGBM, Optuna, SHAP",
        "Challenger tuned with time-ordered cross-validation; SHAP explanations",
        "experiments.html",
        ("src/arena/forecasters/ml_power_lgbm.py", "src/arena/ops/explain.py"),
    ),
    (
        "PyTorch",
        "Quantile neural network trained with pinball loss; measured against the champion",
        "backtests.html",
        ("src/arena/forecasters/ml_power_torch.py",),
    ),
    (
        "Time-series models",
        "ETS, SARIMAX (statsmodels) and a pretrained Chronos-Bolt model as benchmarks",
        "backtests.html",
        ("src/arena/forecasters/ts_bench.py",),
    ),
    (
        "MLOps: MLflow, Evidently, champion/challenger",
        "Weekly retraining with a written promotion rule, run tracking and drift reports",
        "experiments.html",
        ("src/arena/ops/weekly.py", "src/arena/ops/drift.py"),
    ),
    (
        "Statistics",
        "Proper scoring rules, day-block bootstrap, Diebold-Mariano test, power analysis, "
        "conformal prediction",
        "findings.html",
        ("src/arena/scoring", "src/arena/ops/explain.py"),
    ),
    (
        "LLM APIs, prompts, structured output",
        "Versioned prompts, strict JSON answers with one repair, hard daily cost caps",
        "llm.html",
        ("src/arena/forecasters/llm.py", "src/arena/llm"),
    ),
    (
        "Agents and tool use",
        "Tool-calling agent with call and time limits and prompt-injection-safe tool output",
        "questions/index.html",
        ("src/arena/agent/forecaster.py", "src/arena/agent/tools.py"),
    ),
    (
        "RAG, embeddings",
        "Local ONNX embeddings, similarity search over past questions with a no-leakage rule",
        "",
        ("src/arena/agent/retrieval.py",),
    ),
    (
        "LangGraph",
        "The agent as a LangGraph state machine (plan, retrieve, research with tools, critique, "
        "answer) on the project's own client, so the same budget caps and the fake LLM apply; "
        "compared with the hand-written loop on the same model and tools",
        "",
        ("src/arena/agent/graph.py",),
    ),
    (
        "Open-weight models (llama.cpp)",
        "A 1.5B model on the CI runner's CPU, same contract as the API model, no API cost",
        "",
        ("src/arena/llm/local.py",),
    ),
    (
        "LLM fine-tuning (QLoRA, PEFT, GGUF)",
        "QLoRA fine-tune of a 1.5B model on replayed questions with a leak-free time split, "
        "pre-registered hypotheses and a published negative result; merged and quantised for "
        "CPU serving",
        "lab.html",
        (
            "src/arena/lab/finetune/train.py",
            "src/arena/lab/ft_eval.py",
            "src/arena/forecasters/own/ft_runtime.py",
        ),
    ),
    (
        "Hybrid retrieval and guardrails",
        "BM25 + dense search fused with RRF and a cross-encoder rerank, a prompt-injection guard "
        "with a red-team suite, numeric grounding checks of model rationales",
        "lab.html",
        ("src/arena/agent/retrieval.py", "src/arena/llm/guards.py", "src/arena/lab/grounding.py"),
    ),
    (
        "ONNX export and serving",
        "LightGBM quantile models exported to ONNX, parity-tested, served with ONNX Runtime "
        "behind a REST endpoint in the container",
        "",
        ("src/arena/forecasters/onnx_power.py", "src/arena/api/app.py"),
    ),
    (
        "Vector database (Qdrant)",
        "Past-question search on Qdrant with the forecast-time rule as a filter inside the store, "
        "checked against brute force; tested against a real server in CI",
        "lab.html",
        ("src/arena/agent/vectorstore.py", "tests/unit/test_vectorstore.py"),
    ),
    (
        "Cloud as code (Terraform, AWS, S3)",
        "Keyless GitHub OIDC to three scoped AWS roles and a US$10 budget action that denies spend "
        "(bootstrap applied in Stockholm); Terraform for an S3 + CloudFront mirror, an opt-in "
        "serverless Ask API on an EU-only Bedrock profile with consent, Amazon Ergo as a "
        "pre-registered lab arm, and public-data-only parts: a monthly retrain on Fargate Spot, "
        "our own model served from Lambda, a Parquet data lake on Athena, a Step Functions "
        "state machine and a cost report; planned on every pull request; main stack applied "
        "(S3 bucket, CloudFront, ECR) on 2026-12-04",
        "",
        ("infra/aws/main.tf", "infra/aws/bootstrap/main.tf", ".github/workflows/aws-plan.yml"),
    ),
    (
        "LLM inference engineering (vLLM, KV cache, batching)",
        "A labelled simulator of paged KV memory, chunked prefill and prefix caching, one serving "
        "harness over five engines, and a pre-registered engine comparison; the llama.cpp and "
        "Lambda arms have run",
        "stack.html#inference",
        ("src/arena/lab/engine_sim.py", "src/arena/llm/serving_backends.py"),
    ),
    (
        "Observability (Prometheus, Jaeger, OpenTelemetry)",
        "/metrics with bounded-cardinality labels scraped by Prometheus, OTLP traces stored in "
        "Jaeger, both real servers in a CI job",
        "",
        ("src/arena/api/metrics.py", "scripts/smoke_observability.sh"),
    ),
    (
        "TypeScript",
        "The site's scripts are strict TypeScript compiled to single files, including the "
        "orchestrator of the Ask the Arena chat; CI fails if the committed output is stale",
        "ask.html",
        ("site_ts/app.ts", "site_ts/chat.ts", "tools/site-ts/tsconfig.json"),
    ),
    (
        "Retrieval-grounded chat with refusals",
        "A free in-browser chat over the published record: guard, exact lookup, BM25 document "
        "search with citations, decline with the nearest question; evaluated offline for "
        "refusals and invented numbers",
        "ask.html",
        ("src/arena/site/chatpack.py", "site_ts/chat.ts", "tests/unit/test_chat_orchestrator.py"),
    ),
    (
        "Decision analysis and an open-source tool",
        "forecast-audit: an offline, standard-library-only tool that checks whether alerts from "
        "a model's probabilities beat a baseline, with a reproducible German electricity case",
        "",
        ("examples/forecast-audit/forecast_audit.py", "examples/forecast-audit/SCHEMA.md"),
    ),
    (
        "Online learning and unsupervised learning",
        "Hedge expert advice and Thompson sampling to learn which forecaster to trust; "
        "Isolation Forest and k-means on price data with their negative results published",
        "lab.html",
        ("src/arena/forecasters/bandit.py", "src/arena/ops/anomaly.py", "src/arena/lab/regimes.py"),
    ),
    (
        "pandas and scikit-learn Pipelines",
        "DataFrame views proved equal to the leaderboard, a ColumnTransformer + LogisticRegression "
        "stacking pipeline replayed walk-forward",
        "",
        ("src/arena/analytics/frames.py", "src/arena/lab/stacking_study.py"),
    ),
    (
        "LLM evals, tracing, OpenTelemetry",
        "Frozen golden set, prompt A/B, JSON validity and cost; one span per model call, "
        "exported as OTLP/JSON with the OpenTelemetry GenAI attribute names, and an opt-in, "
        "metadata-only export to LangSmith (EU region) that is off until the owner enables it",
        "llm.html",
        (
            "src/arena/evals",
            "src/arena/llm/tracing.py",
            "src/arena/llm/otlp.py",
            "src/arena/llm/langsmith_export.py",
        ),
    ),
    (
        "MCP",
        "Read-only MCP server so AI assistants can query the benchmark",
        "",
        ("src/arena/mcp_server.py",),
    ),
    (
        "Multi-agent systems, A2A",
        "A committee of specialist agents that talk over the A2A protocol (official SDK, "
        "in-process transport) and a read-only A2A agent for the benchmark itself, kept "
        "separate from MCP (agent-to-tool); experimental, live outside the headline board: its "
        "pre-registered evaluation found no benefit",
        "",
        ("src/arena/a2a", "src/arena/agent/committee.py", "tests/unit/test_agent_committee.py"),
    ),
    (
        "REST and JSON APIs",
        "FastAPI service and a static JSON API with schemas generated from pydantic models",
        "api.html",
        ("src/arena/api/app.py", "src/arena/site/api.py"),
    ),
    (
        "Hugging Face Hub: dataset, models, MCP Space",
        "The public record published as a dataset rebuilt from the ledger, models with every file "
        "pinned by SHA-256, and a Gradio Space serving read-only SQL and MCP tools; publishing "
        "signs in through GitHub OIDC with no stored key",
        "stack.html#hugging-face",
        ("src/arena/hub", "apps/hf_space", ".github/workflows/hf-publish.yml"),
    ),
    (
        "Docker, Kubernetes, Airflow",
        "Image built and API smoke-tested in CI; manifests applied to a kind cluster; DAGs "
        "parsed by Airflow (validated in CI, not hosted)",
        "",
        ("Dockerfile", "deploy/k8s", "orchestration/airflow"),
    ),
    (
        "CI/CD on GitHub Actions",
        "Scheduled jobs, promotion to a stable branch after green CI, incident issues",
        "status.html",
        (".github/workflows",),
    ),
    (
        "Data integrity",
        "Append-only ledger with a daily hash chain; anyone can verify it",
        "guide.html#verify",
        ("src/arena/ledger",),
    ),
    (
        "Dashboards and frontend",
        "Streamlit dashboard; static site with an accessible game, checked in Chromium",
        "play.html",
        ("apps/dashboard", "src/arena/site", "tools/a11y"),
    ),
)


#: Reading paths for the role families (P2). Each entry: (role, why, links) with
#: links as (label, site page or repository path, is_repo_path). A test checks every one
#: resolves; a repository path must exist and be run by CI.
ROLE_PATHS: tuple[tuple[str, str, tuple[tuple[str, str, bool], ...]], ...] = (
    (
        "AI engineering",
        "LLM and agent forecasters with budgets, tracing and an eval that caught a real bug.",
        (
            ("The eval that caught a bug", "evals.html", False),
            ("How the LLM calls are traced", "llm.html", False),
            ("The agent loop (code)", "src/arena/agent/forecaster.py", True),
            ("Experiments lab: fine-tuning, retrieval, guardrails", "lab.html", False),
            (
                "Ask the project: cited docs assistant (code)",
                "src/arena/lab/docs_assistant.py",
                True,
            ),
            ("Qdrant vector store (code)", "src/arena/agent/vectorstore.py", True),
        ),
    ),
    (
        "ML and MLOps",
        "Weekly retraining, promotion by rule, hashed model artifacts, CI-gated releases.",
        (
            ("Champion and challenger timeline", "experiments.html", False),
            ("Model registry (code)", "src/arena/forecasters/registry.py", True),
            ("Pipeline status", "status.html", False),
            ("Calibration study (code)", "src/arena/lab/calibration_study.py", True),
            ("ONNX export and serving (code)", "src/arena/forecasters/onnx_power.py", True),
            ("Prometheus metrics and Jaeger traces (code)", "src/arena/api/metrics.py", True),
            ("AWS as code (Terraform)", "infra/aws/main.tf", True),
        ),
    ),
    (
        "Data science",
        "Proper scores, day-block intervals and honest comparison against a base rate.",
        (
            ("A year of backtests", "backtests.html", False),
            ("Live leaderboard", "leaderboard.html", False),
            ("The SQL behind the numbers", "data.html", False),
            ("Retrieval and grounding experiments", "lab.html", False),
            ("Conformal coverage study (code)", "src/arena/lab/conformal_study.py", True),
        ),
    ),
    (
        "Cloud and platform",
        "AWS as code with no stored keys, a hard spending cap, our own models trained and served "
        "on AWS, a data lake and a state machine, and gates that fail loudly.",
        (
            (
                "AWS bootstrap: OIDC roles and budget action (code)",
                "infra/aws/bootstrap/main.tf",
                True,
            ),
            ("AWS main stack (code)", "infra/aws/main.tf", True),
            ("Monthly retrain on Fargate Spot (code)", "src/arena/lab/aws_retrain.py", True),
            ("Serverless llama.cpp on Lambda (code)", "src/arena/llm/lambda_llm.py", True),
            ("Shadow day state machine (definition)", "infra/aws/state_machine.asl.json", True),
            ("Plan on every pull request (workflow)", ".github/workflows/aws-plan.yml", True),
            ("Install-free schedule gate (code)", "scripts/gate_due.py", True),
            ("Pipeline status", "status.html", False),
            ("The tech stack", "stack.html", False),
        ),
    ),
    (
        "LLM inference",
        "How an engine spends tokens: a labelled simulator and a pre-registered serving harness.",
        (
            ("Inference engines compared", "stack.html#inference", False),
            ("Engine simulator (code)", "src/arena/lab/engine_sim.py", True),
            ("Serving backends (code)", "src/arena/llm/serving_backends.py", True),
            ("Serving benchmark harness (code)", "src/arena/lab/serve_bench.py", True),
            ("Experiments lab", "lab.html", False),
        ),
    ),
    (
        "Models from scratch",
        "A transformer written and trained from scratch, tuned by a capped search, plus off-policy "
        "evaluation of forecaster-selection policies.",
        (
            ("Day-patch transformer (code)", "src/arena/lab/tsfm/model.py", True),
            ("Capped autoresearch-style search (code)", "src/arena/lab/autoresearch.py", True),
            ("Muon optimiser (code)", "src/arena/lab/tsfm/muon.py", True),
            ("Off-policy evaluation and bandit (code)", "src/arena/lab/ope.py", True),
            ("Run it in your browser", "value.html", False),
            ("Experiments lab", "lab.html", False),
        ),
    ),
    (
        "Evaluation engineering",
        "Pre-registered evaluations of an LLM agent: a gated improvement loop, a cost-quality "
        "frontier, failure clusters, tool audits, claim checks, a guarded SQL analyst and a USD "
        "spend cap.",
        (
            ("Gated agent improvement loop (code)", "src/arena/lab/improve_loop.py", True),
            ("Cost-quality Pareto frontier (code)", "src/arena/lab/pareto.py", True),
            ("Failure clusters of agent traces (code)", "src/arena/lab/macro_evals.py", True),
            ("Claim-level evidence check (code)", "src/arena/lab/claims.py", True),
            ("Read-only SQL analyst and its guard (code)", "src/arena/lab/sql_analyst.py", True),
            ("USD spending controller (code)", "src/arena/llm/spend.py", True),
            ("Experiments lab", "lab.html", False),
        ),
    ),
)

FACT_KEYS = (
    "city",
    "availability",
    "languages",
    "linkedin",
    "cv_url",
    "email",
    # T543: what an experienced-hire screen asks first; shown only when the owner fills them
    "target_role",
    "notice_period",
    "locations",
    "work_authorisation",
)
#: The role the default recruiter page is written for (owner answer 2026-12-15: ML / AI engineer,
#: full time, India and Germany). `target_role` in recruiter_facts.json overrides it.
DEFAULT_ROLE = "ML / AI engineer"
_DRAFT = "[FILL IN"


def load_facts(content_dir: Path | None) -> dict[str, str]:
    """The owner's optional facts from `recruiter_facts.json` (owner item H16).

    Missing file, missing keys, empty values, draft markers and unsafe link schemes are
    all dropped, so nothing unconfirmed is ever shown (I5). Links must be https, mailto
    for `email`."""
    if content_dir is None:
        return {}
    path = content_dir / "recruiter_facts.json"
    if not path.is_file():
        return {}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    out: dict[str, str] = {}
    for key in FACT_KEYS:
        val = raw.get(key) if isinstance(raw, dict) else None
        if not isinstance(val, str) or not val.strip() or _DRAFT in val:
            continue
        val = val.strip()
        if key in ("linkedin", "cv_url") and not val.startswith("https://"):
            continue
        if key == "email" and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", val):
            continue
        out[key] = val
    return out


def load_experience(content_dir: Path | None) -> dict[str, Any] | None:
    """The owner's summary and work experience, read from `profile_cv.md` (T543).

    Text is copied as the owner wrote it (the same file the profile README uses); entries are
    `**Title, Company** · place · dates` lines followed by `- ` bullets. Returns None when the file
    or the section is missing, so the page shows nothing rather than a guess (I5)."""
    if content_dir is None:
        return None
    path = content_dir / "profile_cv.md"
    if not path.is_file():
        return None
    text = path.read_text(encoding="utf-8")
    if _DRAFT in text:
        return None
    lead = text.split("\n## ", 1)[0].strip().splitlines()
    m = re.search(r"^## Work experience\s*$(.*?)(?=^## |\Z)", text, re.M | re.S)
    if m is None:
        return None
    jobs: list[dict[str, Any]] = []
    for line in m.group(1).splitlines():
        line = line.strip()
        head = re.match(r"^\*\*(.+?)\*\*\s*(.*)$", line)
        if head:
            jobs.append({"title": head.group(1), "meta": head.group(2).strip(" ·"), "bullets": []})
        elif line.startswith("- ") and jobs:
            jobs[-1]["bullets"].append(line[2:].strip())
    if not jobs:
        return None
    return {"summary": lead[0] if lead else "", "jobs": jobs}


def hero_result(backtest: dict[str, Any] | None) -> dict[str, str] | None:
    """The one result line of the first screen, copied from the backtest card (I5).

    Needs `ml` and `persistence` rows; returns None otherwise so the page shows no number
    rather than a guessed one."""
    if not backtest:
        return None
    vals = {fid: v for fid, v, _ in backtest["rows"]}
    vp = backtest.get("vs_persistence")
    if "ml" not in vals or "persistence" not in vals or not vp:
        return None
    return {
        "ml": vals["ml"],
        "persistence": vals["persistence"],
        "days": str(backtest["days"]),
        "diff": vp["diff"],
        "interval": vp["interval"],
        "supported": "yes" if vp["supported"] else "no",
    }


#: The one code link each role card leads with (T391); the other links go under "More".
ROLE_CODE = {
    "AI engineering": ("The agent loop", "src/arena/agent/forecaster.py"),
    "ML and MLOps": ("The model registry", "src/arena/forecasters/registry.py"),
    "Data science": ("Proper scores and day-block intervals", "src/arena/scoring/stats.py"),
    "Cloud and platform": ("Keyless AWS bootstrap in Terraform", "infra/aws/bootstrap/main.tf"),
    "LLM inference": ("The engine simulator", "src/arena/lab/engine_sim.py"),
    "Evaluation engineering": ("The gated improvement loop", "src/arena/lab/improve_loop.py"),
    "Models from scratch": ("The transformer, about 150 lines", "src/arena/lab/tsfm/model.py"),
}


def engine_sim_numbers(evals_dir: Path | None) -> dict[str, Any] | None:
    """Prompt tokens saved by prefix caching in the committed simulation, or None (I5)."""
    path = (evals_dir or Path()) / "engine-sim-r1.json"
    if evals_dir is None or not path.is_file():
        return None
    pol = {p["policy"]: p for p in json.loads(path.read_text(encoding="utf-8"))["policies"]}
    base = pol["none"]["prompt_tokens"]
    return {
        "requests": pol["none"]["requests"],
        "hash_pct": f"{100 * pol['hash_chain']['prefill_saved'] / base:.1f}%",
        "radix_pct": f"{100 * pol['radix']['prefill_saved'] / base:.1f}%",
    }


def measured_numbers(evals_dir: Path | None) -> dict[str, Any] | None:
    """Numbers of the committed serving, Lambda and SQL-analyst results, or None (I5)."""
    if evals_dir is None:
        return None
    out: dict[str, Any] = {}
    try:
        serve = json.loads((evals_dir / "serving-r2-llamacpp.json").read_text(encoding="utf-8"))
        lam = json.loads((evals_dir / "aws-lambda-bench-r1.json").read_text(encoding="utf-8"))
        cell = serve["cells"]["4"]
        out["serving"] = {
            "p50": round(cell["p50_s"]),
            "tps": round(cell["out_tokens_per_s"]),
            "n": serve["n"],
        }
        out["lambda"] = {
            "p50": round(next(iter(lam["cells"].values()))["p50_s"]),
            "usd": f"{lam['cost']['usd_per_1000_answers']:.2f}",
            "memory": lam["memory_mb"],
        }
    except (OSError, KeyError, ValueError):
        pass
    try:
        ts = json.loads((evals_dir / "lab-tsfm-own-r1.json").read_text(encoding="utf-8"))["metrics"]
        ar = json.loads((evals_dir / "lab-autoresearch-r1.json").read_text(encoding="utf-8"))
        op = json.loads((evals_dir / "lab-ope-r1.json").read_text(encoding="utf-8"))["metrics"]
        out["scratch"] = {
            "params": ts["tsfm_own / size"]["params"],
            "pin": ts["profile / tsfm_own"]["profile_pinball"],
            "pin_lgbm": ts["profile / lightgbm"]["profile_pinball"],
            "trials": ar["metrics"]["search / trials"]["trials"],
            "gain": ar["metrics"]["gain on test (default minus best)"]["test_pinball"],
            "rmse_ips": op["estimator / ips"]["rmse"],
            "rmse_dr": op["estimator / dr"]["rmse"],
        }
    except (OSError, KeyError, ValueError):
        pass
    try:
        sql = json.loads((evals_dir / "lab-sql-analyst-r1.json").read_text(encoding="utf-8"))
        api = sql["metrics"]["api"]
        out["sql"] = {"correct": api["correct"], "n": api["n"]}
    except (OSError, KeyError, ValueError):
        pass
    return out or None


def _inference_number(sim: dict[str, Any] | None, measured: dict[str, Any] | None) -> str | None:
    """Measured serving numbers first; the simulator figure is labelled as a simulation."""
    parts = []
    if measured and "serving" in measured and "lambda" in measured:
        s, lam = measured["serving"], measured["lambda"]
        parts.append(
            f"Measured on {s['n']} golden questions: a 1.5B model answers in a median "
            f"{s['p50']} s with llama.cpp on a CI runner ({s['tps']} tokens/s, 4 parallel) and in "
            f"{lam['p50']} s in a {lam['memory']} MB arm64 Lambda at an upper-bound "
            f"US${lam['usd']} per 1,000 answers."
        )
    if sim:
        parts.append(
            f"In a simulation (not a measurement) prefix caching saves {sim['hash_pct']} "
            f"(vLLM-style) to {sim['radix_pct']} (SGLang-style) of the prompt tokens."
        )
    return " ".join(parts) or None


def _evaluation_number(measured: dict[str, Any] | None) -> str | None:
    if not measured or "sql" not in measured:
        return None
    q = measured["sql"]
    return (
        f"A read-only SQL analyst answered {q['correct']} of {q['n']} questions correctly "
        "(execution accuracy against reference SQL); the first paid prompt-improvement round "
        "found no prompt that passed the gate, and that result is published."
    )


def _scratch_number(measured: dict[str, Any] | None) -> str | None:
    if not measured or "scratch" not in measured:
        return None
    q = measured["scratch"]
    tried = q["trials"].split(";")[0].replace(" of ", " of the ")
    return (
        f"A {q['params']:,}-parameter transformer trained on a CPU scores pinball {q['pin']} "
        f"against {q['pin_lgbm']} for LightGBM on the test year; a search over {tried} "
        f"configurations did not beat the default on the test year (gain {q['gain']}), and "
        f"doubly robust off-policy estimates have RMSE {q['rmse_dr']} against "
        f"{q['rmse_ips']} for plain weighting."
    )


def role_cards(
    roles: Sequence[tuple[str, str, Sequence[tuple[str, str, bool]]]],
    hero: dict[str, str] | None,
    json_change: dict[str, str] | None,
    kpis: dict[str, Any],
    sim: dict[str, Any] | None = None,
    measured: dict[str, Any] | None = None,
    absent: frozenset[str] = frozenset(),
) -> list[dict[str, Any]]:
    """Short cards, one per role: what, one number and one code link (T391).

    Every number is copied from the backtest card, the eval results or the ledger counts; with
    no data the card shows no number rather than a guessed one (I5)."""
    numbers = {
        "AI engineering": (
            f"First-try valid JSON went from {json_change['before']} to {json_change['after']} "
            "after a frozen golden-set eval caught a silent output cap."
            if json_change
            else None
        ),
        "ML and MLOps": (
            f'Brier {hero["ml"]} against {hero["persistence"]} for "same as last time" over '
            f"{hero['days']} backtest days ({hero['diff']} {hero['interval']})."
            if hero
            else None
        ),
        "Data science": (
            f"{kpis['questions']} questions and {kpis['forecasts']} forecasts, each locked before "
            "its answer, scored with day-block bootstrap intervals."
            if kpis
            else None
        ),
        "LLM inference": _inference_number(sim, measured),
        "Evaluation engineering": _evaluation_number(measured),
        "Models from scratch": _scratch_number(measured),
    }
    cards = []
    for role, what, links in roles:
        label, target = ROLE_CODE[role]
        cards.append(
            {
                "role": role,
                "what": what,
                "number": numbers.get(role),
                "values": {"json": json_change, "hero": hero, "kpis": kpis, "sim": sim}.get(
                    {
                        "AI engineering": "json",
                        "ML and MLOps": "hero",
                        "Data science": "kpis",
                        "LLM inference": "sim",
                    }.get(role, "")
                ),
                "code": (label, target),
                "more": [x for x in links if x[1] != target and x[1] not in absent],
            }
        )
    return cards


def case_results(lab_results: Sequence[Any]) -> dict[str, dict[str, Any] | None]:
    """The measured results of the case study, copied from committed lab results (I5)."""
    by = {r.experiment: r for r in lab_results}
    out: dict[str, dict[str, Any] | None] = {
        "committee": None,
        "sentiment": None,
        "analyst": None,
        "memory": None,
    }
    a = by.get("analyst-and-calibration")
    if a is not None:
        p = next((x for x in a.paired if (x["a"], x["b"]) == ("agent_analyst", "ml")), None)
        if p is not None:
            out["analyst"] = {k: p[k] for k in ("diff", "lo", "hi", "n")}
    c = by.get("agent-committee-r2")
    if c is not None and c.paired:
        p = c.paired[0]
        m = c.metrics
        cost = (
            m["agent_committee / eval"]["cost_usd_per_1k"]
            / m["agent_skills / eval"]["cost_usd_per_1k"]
        )
        out["committee"] = {**{k: p[k] for k in ("diff", "lo", "hi", "n")}, "cost_ratio": cost}
    m = by.get("agent-memory-r1")
    if m is not None:
        p = next(
            (
                x
                for x in m.paired
                if (x["a"], x["b"]) == ("agent_memory (all)", "agent_skills (all)")
            ),
            None,
        )
        recall = m.metrics.get("agent_memory / recall")
        if p is not None and recall is not None:
            out["memory"] = {
                **{k: p[k] for k in ("diff", "lo", "hi", "n")},
                "recall_pct": round(100 * float(recall["share_recalled"] or 0), 1),
            }
    s = by.get("sentiment")
    if s is not None:
        p = next((x for x in s.paired if x["split"] == "bigmove" and x["b"] == "ml"), None)
        if p is not None:
            out["sentiment"] = {k: p[k] for k in ("diff", "lo", "hi", "n")}
    return out
