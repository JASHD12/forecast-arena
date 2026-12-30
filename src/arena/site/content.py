"""Static site content: navigation, attributions, library list, information sets (T187).

Split out of `site/build.py`; nothing here reads the ledger.
"""

from __future__ import annotations

from arena.agent.tools import GDELT_ATTRIBUTION
from arena.forecasters.catalog import (  # noqa: F401 (re-exported)
    AI_FORECASTERS,
    EXPERIMENTAL_FORECASTERS,
    INFORMATION_SETS,
    RETIRED_FORECASTERS,
)
from arena.llm.failures import Cause, failure_cause
from arena.sources.brightsky import ATTRIBUTION as WX_ATTRIBUTION
from arena.sources.brightsky import LICENCE as WX_LICENCE
from arena.sources.ecb import ATTRIBUTION as ECB_ATTRIBUTION
from arena.sources.smard import ATTRIBUTION as SMARD_ATTRIBUTION
from arena.sources.smard import LICENCE as SMARD_LICENCE
from arena.sources.wikimedia import ATTRIBUTION as WIKI_ATTRIBUTION

#: T577: five menu items; every other page sits in one of their groups (see `SITE_PAGES`).
NAV: tuple[tuple[str, str], ...] = (
    ("index.html", "Today"),
    ("leaderboard.html", "Results"),
    ("guide.html", "How it works"),
    ("play.html", "Try it"),
    ("recruiters.html", "About me"),
)

#: Every top-level page: (href, menu item it belongs to, name, one-sentence description).
#: The description is the page's meta description and share text, and the line on "All pages".
SITE_PAGES: tuple[tuple[str, str, str, str], ...] = (
    ("index.html", "index.html", "Today",
     "Today's yes/no questions about tomorrow and what each forecaster said before the lock."),
    ("questions/index.html", "index.html", "All questions",
     "Every question ever asked, by topic, with its forecasts and its answer."),
    ("leaderboard.html", "leaderboard.html", "Leaderboard",
     "Who forecasts best on the same questions, scored against the base rate."),
    ("findings.html", "leaderboard.html", "Findings",
     "What the record shows so far, with intervals, and what it cannot show yet."),
    ("calibration.html", "leaderboard.html", "Calibration",
     "Said against happened: does 70% come true about 7 times in 10?"),
    ("value.html", "leaderboard.html", "Euro value",
     "What a better forecast is worth in euros when it schedules a battery."),
    ("backtests.html", "leaderboard.html", "Backtests",
     "One-year backtests of the classical models, kept apart from the live record."),
    ("experiments.html", "leaderboard.html", "Weekly retraining",
     "Weekly retraining, champion against challenger, and promotion by rule."),
    ("audit.html", "leaderboard.html", "Forecast audit",
     "One forecast traced from raw data to published probability and score."),
    ("topics/index.html", "leaderboard.html", "Topics",
     "Results per topic: electricity, weather, Wikipedia attention, exchange rates."),
    ("forecasters/index.html", "leaderboard.html", "Forecasters",
     "One profile per forecaster: what it sees, its versions and its record."),
    ("guide.html", "guide.html", "Guide and FAQ",
     "How to read this site, in plain language, and how to check it yourself."),
    ("methods.html", "guide.html", "Methods",
     "The rules: lock before truth, the common question set, scoring and the official start."),
    ("notes/index.html", "guide.html", "Engineering notes",
     "Six short notes on the decisions that hold the system together."),
    ("stack.html", "guide.html", "Tech stack",
     "Every library and service, what it does here and where its code is."),
    ("lab.html", "guide.html", "Experiments lab",
     "Pre-registered experiments with their results, negative ones included."),
    ("evals.html", "guide.html", "LLM evals",
     "The evaluation runs of the AI forecasters, and the check that caught a silent bug."),
    ("llm-engineering.html", "guide.html", "LLM engineering",
     "Prompt, model and tool choices measured against each other."),
    ("llm.html", "guide.html", "LLM observability",
     "Tokens, cost and latency per forecast, exported as OpenTelemetry."),
    ("aws.html", "guide.html", "Cloud (AWS)",
     "The retraining image and the cloud jobs, inside a fixed monthly cap."),
    ("status.html", "guide.html", "Status",
     "Health of the daily runs, data sources and budgets."),
    ("play.html", "play.html", "Can you beat the AI?",
     "Answer the same questions as the forecasters and compare."),
    ("ask.html", "play.html", "Ask the Arena",
     "Ask a question about the record in plain language."),
    ("data.html", "play.html", "Open data and SQL",
     "The whole record as Parquet and SQLite, with example queries."),
    ("api.html", "play.html", "JSON API",
     "Static JSON endpoints for the questions, forecasts and scores."),
    ("recruiters.html", "recruiters.html", "About me",
     "Jashdeep Singh, ML / AI engineer: what I built here and how to reach me."),
    ("for-ai-engineer.html", "recruiters.html", "For AI engineer roles",
     "Evaluation, cost and agents inside a budget: where this project shows them."),
    ("for-ml-engineer.html", "recruiters.html", "For ML engineer roles",
     "Serving, leakage control, retraining and monitoring: where this project shows them."),
    ("for-data-scientist.html", "recruiters.html", "For data scientist roles",
     "Pre-registration, intervals, calibration and SQL: where this project shows them."),
    ("for-software-engineer.html", "recruiters.html", "For software engineer roles",
     "An append-only ledger, restartable jobs, a dependency rule and CI: where to look."),
    ("case-study.html", "recruiters.html", "Case study",
     "The project in one page: the question, the method, the result."),
    ("about.html", "recruiters.html", "About this project",
     "Who runs this research project and why."),
    ("de.html", "recruiters.html", "Auf Deutsch",
     "Forecast Arena auf Deutsch: worum es geht und wo man anfängt."),
    ("pages.html", "", "All pages", "Every page of this site, grouped by the menu."),
    ("privacy.html", "", "Privacy", "What this site stores about visitors: nothing."),
    ("imprint.html", "", "Imprint", "Who is responsible for this site."),
)  # fmt: skip

#: The pages of a larger section that are always in the row under the header; the others are
#: under "More" (the owner's choice, 2026-12-30). A smaller section shows all of its pages.
MAIN_PAGES = frozenset({
    "leaderboard.html", "findings.html", "topics/index.html", "forecasters/index.html",
    "guide.html", "methods.html", "lab.html", "stack.html",
    "recruiters.html", "case-study.html",
})  # fmt: skip
ROW_SHOWS_ALL = 5

#: Short names for the row of section pages under the header (T652), where the full name of a
#: page would not fit ten to a line.
SHORT_NAMES = {
    "experiments.html": "Retraining",
    "audit.html": "Audit",
    "guide.html": "Guide",
    "notes/index.html": "Notes",
    "stack.html": "Stack",
    "lab.html": "Lab",
    "evals.html": "Evals",
    "llm-engineering.html": "LLM results",
    "llm.html": "LLM usage",
    "aws.html": "Cloud",
    "play.html": "Beat the AI",
    "data.html": "Open data",
    "for-ai-engineer.html": "AI engineer",
    "for-ml-engineer.html": "ML engineer",
    "for-data-scientist.html": "Data scientist",
    "for-software-engineer.html": "Software engineer",
    "about.html": "The project",
}

DEFAULT_DESCRIPTION = (
    "Forecast Arena: a live research benchmark where simple baselines, a classical ML model "
    "and AI forecasters predict tomorrow's electricity prices, weather, Wikipedia attention "
    "and more, and are scored against reality."
)

#: The group of each page, by href (pages not listed, such as question pages, use their index).
PAGE_GROUP = {href: group for href, group, _, _ in SITE_PAGES}
PAGE_NAME = {href: name for href, _, name, _ in SITE_PAGES}
PAGE_DESCRIPTION = {href: text for href, _, _, text in SITE_PAGES}


#: CC BY 4.0 asks to indicate changes: daily statistics, thresholds and returns are
#: computed by this project from the published values.
ATTRIBUTIONS = (
    f"electricity prices: {SMARD_ATTRIBUTION} ({SMARD_LICENCE}; daily statistics computed "
    "by this project)",
    f"weather: {WX_ATTRIBUTION} ({WX_LICENCE}; daily values computed by this project)",
    f"attention: {WIKI_ATTRIBUTION}",
    f"exchange rates: {ECB_ATTRIBUTION}",
    f"news headlines for the agent: {GDELT_ATTRIBUTION}",
)


FEED_BATCHES = 7


#: Marker of an unfinished owner-written draft (docs/legal/*.md); such files stay unpublished.
PLACEHOLDER = "[FILL IN"


SKIP_HELP = {
    "not_sampled": "the AI forecasters answer a fixed daily sample per topic, to cap cost",
    "budget_exhausted": "the daily AI token or request cap was reached",
    "parse_failure": "the AI answer did not match the required JSON format, even after a repair",
    "model_missing": "no model, setting or (for the ensemble) member forecast was available",
    "error": "the forecaster could not finish (for example, the AI provider refused the call)",
}


#: T635: the cause named in a skip's recorded detail, in plain words.
CAUSE_HELP: dict[Cause, str] = {
    "credit": "the AI provider refused the call: this project's prepaid credit had run out",
    "access": "the AI provider refused this project's key",
    "provider": "the call to the AI provider failed",
}
MEMBER_MISSING = "it combines other forecasters, and at least one of them has no forecast here"


def skip_text(code: str, detail: str = "") -> str:
    """Why a forecaster did not answer: the recorded cause if it names one, else the code's text."""
    if code == "error" and (cause := failure_cause(detail)):
        return CAUSE_HELP[cause]
    if code == "model_missing" and detail.startswith("no forecast from "):
        return MEMBER_MISSING
    return SKIP_HELP.get(code, code)


#: Libraries shown on the tech-stack page, with the version installed where the site is
#: built (read at build time, never typed in by hand).
STACK_LIBRARIES = (
    ("scikit-learn", "gradient-boosted quantile regression and classification, calibration"),
    ("numpy", "numerics"),
    ("scipy", "Student-t distributions for volatility models"),
    ("anthropic", "official Claude SDK for the LLM and agent forecasters"),
    ("pydantic", "typed, validated ledger records and settings"),
    ("jinja2", "static site generation"),
    ("click", "command-line interface for every job"),
    ("joblib", "model artefacts in the registry"),
    ("lightgbm", "challenger gradient-boosting models (quantile regression, classification)"),
    ("optuna", "hyperparameter search for the LightGBM challenger (time-series folds)"),
    ("shap", "SHAP explanations of LightGBM models"),
    ("statsmodels", "ETS and SARIMAX benchmarks in the power backtest"),
    ("llama-cpp-python", "runs the open-weights model of llm_local on the CPU (morning job)"),
    ("dbt-duckdb", "dbt models and tests (staging, marts) over the open data, built in CI"),
    ("fastapi", "the read-only REST API (`arena api`), served from the Docker image in CI"),
    ("uvicorn", "the ASGI server that runs the REST API"),
    ("streamlit", "the interactive dashboard (apps/dashboard), smoke-tested with AppTest in CI"),
    ("nbclient", "executes the analysis notebook (pandas, DuckDB, Polars on the open data) in CI"),
    (
        "polars",
        "the notebook's second engine: the Brier table from the Parquet files, checked"
        " against DuckDB",
    ),
    ("mcp", "official MCP SDK: the read-only `arena mcp` server over the ledger"),
    ("langgraph", "the agent_graph forecaster's state machine (plan, retrieve, tools, critique)"),
    ("fastembed", "local ONNX text embeddings for the agent's similar-questions tool (RAG)"),
    ("chronos-forecasting", "Chronos-Bolt tiny (pretrained time-series model), backtest only"),
    ("mlflow-skinny", "experiment tracking of the weekly retraining (SQLite backend)"),
    ("evidently", "data-drift reports on model inputs"),
)


# Information sets, AI / retired / experimental labels: all derived from the catalog (T383).

TEMPLATE_VERSION_NOTES = {
    1: "published on the morning of the batch day",
    2: "published the evening before the batch day; same text and lock",
}
