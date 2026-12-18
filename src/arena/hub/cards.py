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
ORDER BY brier, f.forecaster_id"""  # noqa: S608


AUDIT_PAIR = ("ml", "base_rate")
REPO_SLUG = DEFAULT_REPO_URL.removeprefix("https://github.com/")


def audit_commands(repo: str, official_start: str | None) -> str:
    """The commands that turn this dataset into the audit tool's input and run the tool (T602).

    `repo` is `<namespace>/forecast-arena`; the first command is `arena hub audit-input`, the
    second the standard-library tool in `examples/forecast-audit/` of the repository."""
    since = f" --since {official_start}" if official_start else ""
    cand, base = AUDIT_PAIR
    return (
        f"arena hub audit-input --data hf://datasets/{repo}/data/{since} \\\n"
        f"  --forecasters {cand},{base} --out audit-input\n"
        "python3 -I examples/forecast-audit/report.py \\\n"
        "  --cases audit-input/cases.csv --predictions audit-input/predictions.csv \\\n"
        f"  --candidate {cand} --baseline {base} --false-alert-cost 1 --miss-cost 4 \\\n"
        "  --on-missing no-alert --out audit-report"
    )


def citation(repo: str, year: str) -> str:
    """BibTeX for the dataset copy (no personal names: the project is the author)."""
    key = "forecast_arena_" + year
    return (
        f"@misc{{{key},\n"
        "  title        = {Forecast Arena: the public forecast record},\n"
        "  author       = {{Forecast Arena contributors}},\n"
        f"  year         = {{{year}}},\n"
        f"  howpublished = {{Hugging Face dataset {repo}, copied from the ledger branch of "
        f"{REPO_SLUG}}},\n"
        f"  url          = {{https://huggingface.co/datasets/{repo}}}\n"
        "}"
    )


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
    year = str(manifest.get("last_sealed_day") or manifest.get("official_start") or "")[:4]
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
- `derived/questions.json`, `derived/leaderboards.json`: what the project's read-only MCP tools
  answer (status, plain title, rule and source of each question; scores on every scored question,
  rehearsal included, per topic), so the Space reads them instead of scoring again.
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

## Audit a forecaster's decisions

The repository ships a small standard-library tool, `examples/forecast-audit/`: if alerts are
sent from a forecaster's probabilities, do decisions improve over a baseline, the missed days
included? These two commands turn this dataset into its input (one row per question; voided and
unresolved questions are `pending` and never scored) and run it with an alert when a missed event
costs four times a false alert:

```bash
git clone {DEFAULT_REPO_URL} && cd {REPO_SLUG.split("/")[1]} && pip install .
{audit_commands(repo, manifest.get("official_start"))}
```

The input format is in `examples/forecast-audit/SCHEMA.md`. Timing is labelled `declared`, as a
file cannot prove its own publication time; the ledger check below is what proves it.

## Citation

```bibtex
{citation(repo, year or "n.d.")}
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


# ----- model and lab-dataset repositories (T558) ---------------------------------------------

GITHUB_BLOB = f"{DEFAULT_REPO_URL}/blob/main/"
SPLITS = ["test_oct", "test_nov", "test_all"]


def _yaml_block(meta: dict[str, Any]) -> str:
    """A small YAML front matter (strings and lists of strings only; no PyYAML needed)."""
    lines = ["---"]
    for key, value in meta.items():
        if isinstance(value, list):
            lines.append(f"{key}:")
            lines += [f"- {v}" for v in value]
        elif isinstance(value, str) and "\n" in value:
            lines.append(f"{key}:\n{value}")
        else:
            lines.append(f"{key}: {value}")
    lines.append("---")
    return "\n".join(lines) + "\n"


def _json_file(root: Any, rel: str | None) -> dict[str, Any]:
    import json

    if not rel:
        return {}
    data = json.loads((root / rel).read_text(encoding="utf-8"))
    return data if isinstance(data, dict) else {}


def _reading(diff: float, lo: float, hi: float) -> str:
    """The project's fixed wording for a paired Brier difference (negative = better)."""
    if lo <= 0 <= hi:
        return "no supported difference"
    return "supported: better" if diff < 0 else "supported: worse"


def _metric_table(result: dict[str, Any], arms: list[str], splits: list[str]) -> list[str]:
    rows = [
        "| Arm | Test split | Questions | Brier | Log score | ECE |",
        "|---|---|---|---|---|---|",
    ]
    metrics = result.get("metrics") or {}
    for split in splits:
        for arm in arms:
            m = metrics.get(f"{arm} / {split}")
            if m:
                rows.append(
                    f"| `{arm}` | {split} | {m['n']} | {m['brier']} | {m['log_score']} | "
                    f"{m['ece']} |"
                )
    return rows


def _paired_table(result: dict[str, Any], arm: str) -> list[str]:
    rows = [
        "| Comparison | Test split | Questions | Days | Brier difference | 95% interval "
        "| Reading |",
        "|---|---|---|---|---|---|---|",
    ]
    for p in result.get("paired") or []:
        if p["a"] != arm:
            continue
        rows.append(
            f"| `{p['a']}` minus `{p['b']}` | {p['split']} | {p['n']} | {p['days']} | "
            f"{p['diff']:.4f} | [{p['lo']:.4f}, {p['hi']:.4f}] | "
            f"{_reading(p['diff'], p['lo'], p['hi'])} |"
        )
    return rows


def _files_table(entry: dict[str, Any]) -> list[str]:
    rows = ["| File | SHA-256 | Source |", "|---|---|---|"]
    for f in entry["files"]:
        pin = f.get("sha256") or f.get("sha256_gunzip")
        kind = "decompressed content" if "sha256_gunzip" in f else "file"
        rows.append(f"| `{f['path']}` | `{pin}` ({kind}) | `{f['source']}` |")
    return rows


def _links(entry: dict[str, Any], result: dict[str, Any]) -> list[str]:
    out = []
    if entry.get("lab_card"):
        out.append(f"- Lab card: [{entry['lab_card']}]({GITHUB_BLOB}{entry['lab_card']})")
    if entry.get("result"):
        out.append(f"- Result file: [{entry['result']}]({GITHUB_BLOB}{entry['result']})")
    if entry.get("lineage"):
        out.append(f"- Lineage record: [{entry['lineage']}]({GITHUB_BLOB}{entry['lineage']})")
    if result.get("prereg_sha256"):
        out.append(f"- Pre-registration SHA-256: `{result['prereg_sha256']}`")
    return out


def _footer(result: dict[str, Any]) -> str:
    limits = "\n".join(f"- {x}" for x in result.get("limits") or [])
    notes = "\n".join(f"- {x}" for x in result.get("notes") or [])
    parts = []
    if notes:
        parts.append("## Notes from the result file\n\n" + notes)
    if limits:
        parts.append("## What this does not show\n\n" + limits)
    parts.append(
        "## Credits\n\nTrained and evaluated on German day-ahead electricity prices: "
        f"{ATTRIBUTIONS[0]}.\n\n{AI_NOTICE}"
    )
    return "\n\n".join(parts) + "\n"


def repo_card(entry: dict[str, Any], namespace: str | None, root: Any) -> str:
    """The README.md of a model or lab-dataset repository named in `hub/manifest.json`."""
    ns = namespace or "<namespace>"
    makers = {"adapter": _adapter_card, "gguf": _gguf_card, "tsfm": _tsfm_card, "sft": _sft_card}
    return makers[entry["card"]](entry, ns, root)


def _platt(lineage: dict[str, Any], which: int) -> tuple[list[float], str]:
    cal = (lineage.get("calibrations") or [])[which]
    return [float(x) for x in cal["platt"]], str(cal["fitted_on"])


def _adapter_card(entry: dict[str, Any], ns: str, root: Any) -> str:
    result = _json_file(root, entry.get("result"))
    lineage = _json_file(root, entry.get("lineage"))
    (a, b), fitted_on = _platt(lineage, 0)
    recipe = lineage.get("recipe") or {}
    loss = f"{recipe.get('train_loss_first', '')} and {recipe.get('train_loss_last', '')}"
    table = _metric_table(result, ["qlora_1_5b", "base_1_5b", "base_rate", "ml"], SPLITS)
    meta = _yaml_block(
        {
            "license": entry["licence"],
            "library_name": "peft",
            "base_model": entry["base_model"],
            "base_model_relation": "adapter",
            "pipeline_tag": "text-generation",
            "language": ["en"],
            "datasets": [f"{ns}/forecast-arena-sft"],
            "tags": ["forecasting", "qlora", "lora", "calibration", "energy", "forecast-arena"],
        }
    )
    body = f"""
# {result.get("title", entry["name"])}

{policy_notice()}

**Evaluation model, not the live record.** A LoRA adapter (QLoRA, 4-bit NF4 base) for
[`{entry["base_model"]}`](https://huggingface.co/{entry["base_model"]}) at revision
`{entry["base_revision"]}`, trained to answer the project's next-day German electricity
questions with one token, YES or NO. The forecast is the margin
`logit(YES) - logit(NO)` at the answer position, mapped to a probability by a Platt map:
`p = sigmoid({a} * margin + {b})`, clipped to [0.01, 0.99]. That map was fitted on
{fitted_on}; it belongs to that runtime (4-bit base plus adapter) and is not valid for another.

Why: {result.get("why", "")}

## Training

| | |
|---|---|
| Method | {recipe.get("method", "")} |
| Training rows | {recipe.get("train_rows", "")} |
| GPU | {recipe.get("gpu", "")} |
| Training seconds | {recipe.get("seconds_training", "")} |
| Training loss, first and last | {loss} |
| Code commit | `{lineage.get("code_commit", "")}` |

The data is [`{ns}/forecast-arena-sft`](https://huggingface.co/datasets/{ns}/forecast-arena-sft):
replayed live prompts, splits by batch day (train before validation before test).

## Test results (from `{entry.get("result")}`)

{chr(10).join(table)}

{chr(10).join(_paired_table(result, "qlora_1_5b"))}

Brier score: lower is better. Differences are day-block bootstrap intervals; one whose interval
includes zero is not called a difference.

## Use

```python
import torch
from peft import PeftModel
from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig

base_id, rev = "{entry["base_model"]}", "{entry["base_revision"]}"
tok = AutoTokenizer.from_pretrained(base_id, revision=rev)
base = AutoModelForCausalLM.from_pretrained(
    base_id, revision=rev, torch_dtype=torch.float16,
    quantization_config=BitsAndBytesConfig(
        load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_use_double_quant=True,
        bnb_4bit_compute_dtype=torch.float16),
)
model = PeftModel.from_pretrained(base, "{ns}/{entry["name"]}")
yes_id, no_id = {lineage.get("yes_id")}, {lineage.get("no_id")}
# prompt: the `system` and `user` text of a row, in the Qwen chat format, ending with the
# assistant turn (arena.forecasters.own.ft_runtime.chatml); margin = logits[yes_id] - logits[no_id]
```

`eval/scores_qlora_1_5b.jsonl` holds the recorded margin and probability of every validation and
test row, so a new run can be checked against it.

## Files

{chr(10).join(_files_table(entry))}

## Links

{chr(10).join(_links(entry, result))}

"""
    return meta + body + _footer(result)


def _gguf_card(entry: dict[str, Any], ns: str, root: Any) -> str:
    result = _json_file(root, entry.get("result"))
    lineage = _json_file(root, entry.get("lineage"))
    (a, b), fitted_on = _platt(lineage, 1)
    gguf = lineage.get("gguf") or {}
    table = _metric_table(result, ["gguf_q4", "qlora_1_5b", "base_rate", "ml"], SPLITS)
    base = entry["base_model"].replace("{ns}", ns)
    meta = _yaml_block(
        {
            "license": entry["licence"],
            "base_model": base,
            "base_model_relation": "quantized",
            "pipeline_tag": "text-generation",
            "language": ["en"],
            "datasets": [f"{ns}/forecast-arena-sft"],
            "tags": ["gguf", "llama.cpp", "forecasting", "calibration", "forecast-arena"],
        }
    )
    body = f"""
# Forecast Arena QLoRA model, GGUF Q4_K_M (the file the experimental forecaster runs)

{policy_notice()}

The adapter [`{base}`](https://huggingface.co/{base}) merged into its base model and quantised to
`{gguf.get("quantisation", "")}` with llama.cpp commit `{gguf.get("llama_cpp_commit", "")}`. This
exact file runs on a CPU in the project's daily job as the experimental forecaster
`llm_local_ft` (outside the headline board, frozen, labelled experimental).

Its probability is `sigmoid({a} * margin + {b})`, clipped to [0.01, 0.99], with
`margin = logit(YES) - logit(NO)`; that map was fitted on {fitted_on}. Merging and quantising
changed the margins, so the map of the 4-bit adapter run does not apply here.

## Test results (from `{entry.get("result")}`)

{chr(10).join(table)}

{chr(10).join(_paired_table(result, "gguf_q4"))}

## Files

{chr(10).join(_files_table(entry))}

## Links

{chr(10).join(_links(entry, result))}

"""
    return meta + body + _footer(result)


def _tsfm_card(entry: dict[str, Any], ns: str, root: Any) -> str:
    result = _json_file(root, entry.get("result"))
    metrics = result.get("metrics") or {}
    size = metrics.get("tsfm_own / size") or {}
    meta = _yaml_block(
        {
            "license": entry["licence"],
            "library_name": "pytorch",
            "pipeline_tag": "time-series-forecasting",
            "tags": ["time-series", "transformer", "electricity-prices", "forecast-arena"],
        }
    )
    rows = [
        "| Model | Test days | Profile pinball loss | 80% band coverage (%) |",
        "|---|---|---|---|",
    ]
    for key, m in metrics.items():
        if key.startswith("profile / "):
            cov = m.get("coverage80_pct", "")
            rows.append(
                f"| `{key.split(' / ', 1)[1]}` | {m['n']} | {m['profile_pinball']} | {cov} |"
            )
    value = ["| Device | Comparison | Days | EUR a year | 95% interval |", "|---|---|---|---|---|"]
    for key, m in metrics.items():
        if key.endswith("tsfm_own minus lightgbm") and not key.startswith("seed"):
            value.append(
                f"| {key.split(' / ')[0]} | own transformer minus LightGBM | {m['n']} | "
                f"{m['vs_lightgbm_eur_year']} | {m['vs_lightgbm_ci']} |"
            )
    body = f"""
# {result.get("title", entry["name"])}

{policy_notice()}

**Evaluation model, not the live record.** A small decoder-only transformer written for this
project: the hourly German day-ahead prices of the last 21 days in, quantiles of the 24 prices of
the next day out (EUR/MWh). {size.get("params", "")} parameters, trained on a CPU in
{size.get("train_minutes", "")} minutes. It is compared with the project's LightGBM quantile model
on the same test days.

## Test results (from `{entry.get("result")}`)

{chr(10).join(rows)}

Lower pinball loss is better. In money, on the project's illustrative devices:

{chr(10).join(value)}

## Use

```python
from huggingface_hub import hf_hub_download
from safetensors.torch import load_file

from arena.lab.tsfm.model import Config, TSModel  # pip install "git+{DEFAULT_REPO_URL}"

sd = load_file(hf_hub_download("{ns}/{entry["name"]}", "model.safetensors"))
model = TSModel(Config(depth=len({{k.split(".")[1] for k in sd if k.startswith("blocks.")}})))
model.load_state_dict(sd)
model.use_calendar = True
```

`model.safetensors` is the committed `evals/tsfm/tsfm-own-r1.pt` saved in another format; the
weights hash recorded in the result file is checked on the written file. `config.json` holds the
size.

## Files

{chr(10).join(_files_table(entry))}

## Links

{chr(10).join(_links(entry, result))}

"""
    return meta + body + _footer(result)


def _sft_card(entry: dict[str, Any], ns: str, root: Any) -> str:
    data = _json_file(root, entry.get("data_manifest"))
    splits = data.get("splits") or {}
    names = {"train": "train", "val": "validation", "test_oct": "test_oct", "test_nov": "test_nov"}
    files = {f["split"]: f["path"] for f in entry["files"]}
    cfg = "\n".join(
        f"  - split: {names[k]}\n    path: {files[names[k]]}"
        for k in ("train", "val", "test_oct", "test_nov")
    )
    meta = _yaml_block(
        {
            "license": entry["licence"],
            "pretty_name": "Forecast Arena fine-tuning set (replayed power questions)",
            "language": ["en"],
            "task_categories": ["text-classification"],
            "tags": ["forecasting", "calibration", "energy", "evaluation", "forecast-arena"],
            "size_categories": [_size_category(sum(int(s["rows"]) for s in splits.values()))],
            "configs": f"- config_name: default\n  data_files:\n{cfg}",
        }
    )
    rows = [
        "| Split | Window | Rows | Days | YES rate | SHA-256 of the content |",
        "|---|---|---|---|---|---|",
    ]
    for key in ("train", "val", "test_oct", "test_nov"):
        s = splits[key]
        rows.append(
            f"| {names[key]} | {s['window'][0]} to {s['window'][1]} | {s['rows']} | {s['days']} | "
            f"{s['yes_rate']} | `{s['sha256']}` |"
        )
    text = (root / entry["lab_card"]).read_text(encoding="utf-8")
    paras = [
        p.replace("\n", " ") for p in text.split("\n\n") if p.startswith(("Leakage", "Limits"))
    ]
    body = f"""
# Forecast Arena fine-tuning set: replayed power questions

{policy_notice()}

**Evaluation and training data, not the live record.** Each row is one of the project's next-day
German electricity questions for a past batch day, with the exact prompt the live `llm_context`
forecaster would have received (`system`, `user`), the base rate known at that time, and the
outcome. Built by replaying the production question, context and resolution code.

{chr(10).join(rows)}

Columns: `id` (question id), `split`, `batch_date`, `asof` (the as-of time of the context),
`domain`, `template`, `system`, `user`, `outcome` (1 = YES), `base_rate`.

{chr(10).join(paras)}

Used to train and test [`{ns}/forecast-arena-qwen2.5-1.5b-qlora`](https://huggingface.co/{ns}/forecast-arena-qwen2.5-1.5b-qlora).
The `.jsonl.gz` files are copied unchanged from `lab/data/forecast-sft/`; the hashes above are
those of the decompressed files.

## Files

{chr(10).join(_files_table(entry))}

## Credits

{ATTRIBUTIONS[0]}. The rows are licensed CC BY 4.0 like the project's record.

{AI_NOTICE}
"""
    return meta + body
