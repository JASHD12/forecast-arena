"""Cards (README.md with YAML metadata) for the Hugging Face copies (T556, T558).

Every number comes from the MANIFEST, the standings files or a lab result file (I5); a card is
regenerated and compared by `arena hub check-card`, never edited by hand.
"""

from __future__ import annotations

from typing import Any

from arena.analytics.sql import COLUMN_DOCS
from arena.config import DEFAULT_REPO_URL, DEFAULT_SITE_URL
from arena.hub import policy
from arena.scoring.core import CLIP_HIGH, CLIP_LOW
from arena.site.content import ATTRIBUTIONS

AI_NOTICE = (
    "AI disclosure: the code of this project was written by AI coding agents under the owner's "
    "review; the forecasters include large language models."
)
TABLE_ORDER = ("forecasts", "questions", "resolutions", "skips")
NUMBERS_START = "<!-- numbers: generated from MANIFEST.json and standings/summary.json -->"
NUMBERS_END = "<!-- /numbers -->"


def brier_sql(prefix: str, official_start: str | None) -> str:
    """Mean clipped Brier score per forecaster over the copied tables (the headline arithmetic).

    `prefix` is where the Parquet files are: `hf://datasets/<ns>/forecast-arena/data/` on the Hub
    or a local folder in tests."""
    where = f"\nWHERE q.batch_date >= DATE '{official_start}'" if official_start else ""
    return f"""SELECT f.forecaster_id,
       count(*) AS n,
       round(avg(power(least(greatest(f.probability, {CLIP_LOW}), {CLIP_HIGH})
                       - r.outcome, 2)), 4) AS brier
FROM '{prefix}forecasts.parquet' f
JOIN '{prefix}resolutions.parquet' r USING (question_id)
JOIN '{prefix}questions.parquet' q USING (question_id){where}
GROUP BY ALL
ORDER BY brier, f.forecaster_id"""


def _size_category(n: int) -> str:
    for limit, name in ((1_000, "n<1K"), (10_000, "1K<n<10K"), (100_000, "10K<n<100K")):
        if n < limit:
            return name
    return "100K<n<1M"


def _fmt(x: float | None, digits: int = 4) -> str:
    return "" if x is None else f"{x:.{digits}f}"


def dataset_card(manifest: dict[str, Any], summary: dict[str, Any]) -> str:
    """The README.md of the dataset repository."""
    ns = manifest.get("namespace") or "<namespace>"
    repo = f"{ns}/forecast-arena"
    rows = manifest["rows"]
    configs = []
    for i, t in enumerate(TABLE_ORDER):
        configs.append(
            f"- config_name: {t}\n"
            + ("  default: true\n" if i == 0 else "")
            + f"  data_files:\n  - split: train\n    path: data/{t}.parquet"
        )
    yaml = "\n".join(
        [
            "---",
            f"license: {manifest['licence']}",
            "pretty_name: Forecast Arena, the public forecast record",
            "language:\n- en",
            "tags:\n- forecasting\n- probabilistic-forecasting\n- calibration\n- llm-evaluation"
            "\n- benchmark\n- energy\n- time-series",
            "task_categories:\n- tabular-classification\n- time-series-forecasting",
            f"size_categories:\n- {_size_category(int(rows.get('forecasts', 0)))}",
            "configs:\n" + "\n".join(configs),
            "---",
        ]
    )
    board = summary.get("rows") or []
    scope = summary.get("scope")
    scope_text = (
        f"official record from {summary.get('official_start')}"
        if scope == "official"
        else "rehearsal days; the official record has not started"
    )
    numbers = [
        NUMBERS_START,
        "| | |",
        "|---|---|",
        f"| Questions | {rows.get('questions', 0)} |",
        f"| Forecasts | {rows.get('forecasts', 0)} |",
        f"| Resolved questions (scoring-eligible) | {rows.get('resolutions', 0)} |",
        f"| Recorded skips | {rows.get('skips', 0)} |",
        f"| Last sealed day | {manifest.get('last_sealed_day') or 'none yet'} |",
        f"| Official start | {manifest.get('official_start') or 'not yet'} |",
        "",
        f"Standings ({scope_text}; {summary.get('questions', 0)} questions over "
        f"{summary.get('days', 0)} days). Brier score, lower is better, with its 95% day-block "
        "bootstrap interval; the last column is the paired difference to the base rate on the "
        "same questions, worded by the project's fixed rule (a difference whose interval "
        "includes zero is not called a difference).",
        "",
        "| Forecaster | Questions | Brier | 95% interval | Minus base rate | Reading |",
        "|---|---|---|---|---|---|",
    ]
    for r in board:
        diff = r.get("brier_minus_base_rate")
        diff_text = (
            ""
            if diff is None
            else f"{_fmt(diff)} [{_fmt(r.get('diff_low'))}, {_fmt(r.get('diff_high'))}]"
        )
        numbers.append(
            f"| `{r['forecaster_id']}` | {r['n']} | {_fmt(r['brier'])} | "
            f"[{_fmt(r['brier_low'])}, {_fmt(r['brier_high'])}] | {diff_text} | {r['verdict']} |"
        )
    if not board:
        numbers.append("| no scored questions yet | | | | | |")
    numbers.append(NUMBERS_END)

    columns = []
    for t in TABLE_ORDER:
        columns.append(f"**`{t}`**\n")
        columns += [f"- `{c}`: {doc}" for c, doc in COLUMN_DOCS[t].items()]
        columns.append("")
    redacted = manifest.get("redacted_observed_values") or {}
    redacted_text = ", ".join(f"{k} {v}" for k, v in sorted(redacted.items())) or "none"
    policy_lines = [
        f"- `{dom}`: values {'kept' if keep else 'left empty'} ({why})"
        for dom, (keep, why) in sorted(policy.REDISTRIBUTION.items())
        if dom != "toy"
    ]
    commit = manifest.get("ledger_commit")
    commit_line = f"ledger commit `{commit}`" if commit else "a ledger checkout without git history"
    sql = brier_sql(f"hf://datasets/{repo}/data/", manifest.get("official_start"))
    body = f"""
# Forecast Arena: the public forecast record

{policy_notice()}

Every morning [Forecast Arena]({DEFAULT_SITE_URL}) asks about 25 yes/no questions about the next
day from public data (German electricity prices, weather, exchange rates, Wikipedia attention,
crypto). Several forecasters publish a probability **before the answer exists**: simple
baselines, a classical ML model, LLMs and LLM agents. The answers arrive from the data sources and
every forecast is scored. The research question: **when does an LLM agent beat a classical model
at forecasting, and when does it not?**

This dataset is a copy of the append-only, hash-chained ledger kept on the `ledger` branch of
[{DEFAULT_REPO_URL.removeprefix("https://github.com/")}]({DEFAULT_REPO_URL}). It is built by code
in GitHub Actions and only ever extended.

## Numbers

{chr(10).join(numbers)}

## Load it

```python
from datasets import load_dataset

forecasts = load_dataset("{repo}", "forecasts", split="train")
```

```python
import duckdb

print(duckdb.sql(\"\"\"
{sql}
\"\"\"))
```

The query above is the headline arithmetic (probabilities clipped to [{CLIP_LOW}, {CLIP_HIGH}]).
The table under "Numbers" lists only the forecasters that answered every question the base rate
answered; the AI forecasters answer a daily sample, so the query also returns them on fewer
questions. On the official record a topic added later enters the overall table only once it has
settled, so for such topics the query can differ from the table. The intervals and the paired
differences need the day-block bootstrap of the project's scoring code; they are in
`standings/leaderboard.json` and `standings/summary.json`.

## Files

- `data/*.parquet`: the four tables the project's site publishes (subsets of this dataset).
- `standings/leaderboard.json`, `standings/latest.json`: the site's API files for this copy.
- `standings/summary.json`: the headline board with the reading of each difference.
- `derived/estimates.json`: this morning's `ml` distributions for topics whose pre-registered
  calibration gate is open, each with the label "{_estimate_label()}".
- `derived/forecasters.json`: who each forecaster is (baseline, ML, LLM, agent; experimental or
  retired).
- `MANIFEST.json`: the {commit_line}, the chain hash of the last sealed day
  (`{manifest.get("chain_sha256") or "none"}`), row counts, and the SHA-256 of every file.

## Columns

{chr(10).join(columns)}
## What is left out, and why

- Players' answers, agent traces and rationales are not exported (personal data and long text).
- Measured values (`resolutions.observed_value`) are copied only where the source's terms allow
  redistribution; outcomes are always kept. Redistribution policy version
  {manifest.get("policy_version")}:
{chr(10).join(policy_lines)}
- Values left empty in this copy: {redacted_text}.
- `resolutions` holds only scoring-eligible first resolutions, as on the site; a question voided
  later disappears from it, so compare copies by ledger commit, not by row.

## Check it against the source

```bash
git clone --branch ledger {DEFAULT_REPO_URL} ledger
git -C ledger log -1 --format=%H   # compare with ledger_commit in MANIFEST.json
pip install "git+{DEFAULT_REPO_URL}"
arena --ledger-dir ledger ledger verify --git
```

## Credits and licence

The forecasts, outcomes and scores are this project's own records, licensed CC BY 4.0. Source data
stays under its own terms:

{chr(10).join(f"- {a}" for a in ATTRIBUTIONS)}

{AI_NOTICE}
"""
    return yaml + "\n" + body


def policy_notice() -> str:
    """The research notice shown on every card and in the Space."""
    from arena.hub.dataset import NOTICE

    return f"> {NOTICE}"


def _estimate_label() -> str:
    from arena.site.chatpack import ESTIMATE_LABEL

    return ESTIMATE_LABEL


def numbers_section(card: str) -> str:
    """The generated numbers part of a card (between the markers)."""
    a = card.index(NUMBERS_START)
    b = card.index(NUMBERS_END, a)
    return card[a + len(NUMBERS_START) : b]
