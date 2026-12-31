"""Result files of the experiments lab (SPEC 17): schema, loading and the budget total.

Every lab result is an evaluation, never part of the live record (rule L1). Result files live in
`evals/results/lab-<experiment>.json`; the LLM evals page skips them, the Lab page shows them.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

#: Owner decision 2026-12-31 (2.00 from 2026-11-21, then 2.50, 3.00, 3.50, 5.00, 6.50).
BUDGET_LIMIT_USD = 100.00


class LabResult(BaseModel):
    """One experiment's result, as stored."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    kind: Literal["evaluation"] = "evaluation"
    experiment: str
    title: str
    created_at: str
    why: str = Field(description="One line: why companies use this technique (with a source id).")
    prereg_sha256: str | None = None
    dataset_sha256: dict[str, str] = Field(default_factory=dict)
    artefacts: dict[str, str] = Field(default_factory=dict)
    metrics: dict[str, dict[str, float | int | str | None]] = Field(default_factory=dict)
    paired: list[dict[str, Any]] = Field(default_factory=list)
    cost_usd: float = 0.0
    notes: list[str] = Field(default_factory=list)
    limits: list[str] = Field(default_factory=list, description="What the result does not show.")
    card: str | None = None


#: Experiments that are planned and not yet run (shown as such, never with numbers).
PLANNED: tuple[tuple[str, str], ...] = (
    (
        "Agreement of the LLM judge with human labels",
        "waits for 30 human labels; until then the judge scores are an uncalibrated ranking",
    ),
    (
        "Cost routing with the simpler ml-first rule on fresh days",
        "pre-registered 2026-11-23 (lab/prereg/routing-ml-only.md); evaluated after 2026-12-24",
    ),
    (
        "Serving engines compared (vLLM, SGLang, llama.cpp, TensorRT-LLM), golden questions",
        (
            "pre-registered 2026-12-04 (lab/prereg/serving-r2.md); the llama.cpp server arm ran "
            "(docs/lab/serving-r2.md), the GPU engines are pending"
        ),
    ),
    (
        "LiteRT-LM serving of Qwen4-35B-A3B on a Colab GPU",
        "pre-registered (arms H-LR1, H-LR2); pending the owner's Colab run (H75)",
    ),
    (
        "In-browser model tier for Ask the Arena: real-browser test",
        "built and opt-in; tested with a fake engine only, a real-browser test is still open",
    ),
)


#: The five areas the lab index groups its results under (T541), in display order. Every result
#: file must belong to one area (a test enforces it), so a new experiment cannot silently land
#: outside the index.
LAB_GROUPS: tuple[tuple[str, tuple[str, ...]], ...] = (
    (
        "Classical ML and statistics",
        (
            "decision-value-r1",
            "calibration",
            "conformal",
            "stacking",
            "regimes",
            "anomaly",
            "bandit",
            "ope-r1",
            "horizon-r1",
            "estimates-r1",
            "selector-r1",
            "router-r1",
        ),
    ),
    (
        "LLM agents",
        (
            "analyst-and-calibration",
            "agent-skills",
            "agent-skills-r2",
            "agent-quant-r2",
            "agent-committee",
            "agent-committee-r2",
            "agent-committee-r3",
            "agent-memory-r1",
            "agent-improve-r1",
            "tier-c-weather-attention",
            "tier-d-crypto-currencies",
            "sentiment",
            "vision-charts-r1",
            "model-tier-r1",
            "routing",
            "retrieval-hybrid",
            "vectordb",
            "guardrails",
        ),
    ),
    (
        "Fine-tuning and models built here",
        (
            "tsfm-own-r1",
            "autoresearch-r1",
            "residual-tx-r1",
            "nanoforecaster-r1",
            "qlora-r1",
            "dpo-r1",
            "distill-r1",
            "prompt-opt",
            "tokenizer-study-r1",
        ),
    ),
    (
        "Serving and products",
        ("vllm-serving-r1", "hub-space-r1", "ask-arena", "docs-assistant", "sql-analyst-r1"),
    ),
    (
        "Evaluation method",
        (
            "pareto",
            "macro-evals-r1",
            "tool-evals",
            "claims-r1",
            "grounding",
            "judge",
            "judge-agent",
            "judge-llm",
        ),
    ),
)


def lab_group(experiment: str) -> str | None:
    """The index area of one experiment, or None if it is in no area (a test fails then)."""
    return next((name for name, members in LAB_GROUPS if experiment in members), None)


def grouped(results: list[LabResult]) -> list[tuple[str, list[LabResult]]]:
    """Results by area in the order of LAB_GROUPS (and in that order within an area)."""
    by = {r.experiment: r for r in results}
    out = []
    for name, members in LAB_GROUPS:
        rows = [by[m] for m in members if m in by]
        if rows:
            out.append((name, rows))
    return out


def load_lab_results(results_dir: Path | None) -> list[LabResult]:
    """Committed lab results, newest first; an invalid file raises (never hidden)."""
    if results_dir is None or not results_dir.is_dir():
        return []
    out = [
        LabResult.model_validate(json.loads(p.read_text(encoding="utf-8")))
        for p in sorted(results_dir.glob("lab-*.json"))
    ]
    docs = results_dir.parent.parent / "docs" / "lab"
    # a result without a `card` path uses the card file named after its experiment, when one
    # exists; otherwise it stays without one (never a link to nothing)
    out = [
        r.model_copy(update={"card": f"docs/lab/{r.experiment}.md"})
        if not r.card and (docs / f"{r.experiment}.md").is_file()
        else r
        for r in out
    ]
    return sorted(out, key=lambda r: r.created_at, reverse=True)


def total_cost(results: list[LabResult]) -> float:
    """Sum of the paid-call cost of all lab results, in US dollars."""
    return round(sum(r.cost_usd for r in results), 6)


def check_budget(results: list[LabResult], limit: float = BUDGET_LIMIT_USD) -> float:
    """Return the total; raise if it is above the lab limit (rule L5)."""
    total = total_cost(results)
    if total > limit + 1e-9:
        raise ValueError(f"lab spend {total:.2f} USD is above the limit of {limit:.2f} USD")
    return total


#: Metric columns the Lab page can show, in order, with their headings.
COLUMNS: dict[str, str] = {
    "n": "Questions",
    "ndcg5": "nDCG@5",
    "mrr": "MRR",
    "p_at_5": "Precision@5",
    "brier": "Brier",
    "log_score": "Log score",
    "ece": "ECE",
    "flagged": "Flagged",
    "detected_pct": "Detected %",
    "false_positive_pct": "False positives %",
    "numbers": "Numbers checked",
    "months": "Months",
    "raw80": "80% band, raw",
    "conformal80": "80% band, conformal",
    "raw90": "90% band, raw",
    "conformal90": "90% band, conformal",
    "answerable": "Answerable questions",
    "hit_pct": "Hit %",
    "false_refusal_pct": "False refusals %",
    "no_invented_pct": "No invented numbers %",
    "weighted_kappa": "Weighted kappa",
    "exact_match_pct": "Exact match %",
    "out_of_scope": "Out of scope",
    "correct_refusal_pct": "Correct refusals %",
    "not_in_prompt_pct": "Numbers not in the prompt %",
    "rationales_with_not_in_prompt_pct": "Rationales with such a number %",
    "latency_ms_p50": "Latency p50 (ms)",
    "size_mb": "Size (MB)",
    "cost_usd_per_1k": "US$ per 1,000",
    "cost_usd_per_1k_answered": "US$ per 1,000 answered",
    "on_frontier": "On the frontier",
    "loss_share_pct": "Share of Brier loss %",
    "mean_tool_calls": "Tool calls per question",
    "tool_error_rate_pct": "Failed tool calls %",
    "mean_tokens": "Tokens per question",
    "questions": "Questions with the tool",
    "no_source_calls": "Source tools without a source",
    "supported": "Supported",
    "contradicted": "Contradicted",
    "unverifiable": "Unverifiable",
    "contradiction_rate_pct": "Contradiction rate %",
    "accuracy_pct": "Execution accuracy %",
    "guard_rejected": "Rejected by guard",
    "exec_errors": "Execution errors",
    "no_sql": "No SQL",
    "cost_eur_day": "Cost per day (EUR)",
    "saving_eur_year": "Saving vs no price information (EUR/year)",
    "saving_ci": "95% interval (EUR/year)",
    "vs_persistence_eur_year": "Saving vs yesterday's prices (EUR/year)",
    "vs_persistence_ci": "95% interval vs yesterday (EUR/year)",
    "capture_pct": "Share of perfect foresight %",
    "profile_pinball": "Hourly pinball loss (EUR/MWh)",
    "coverage80_pct": "10 to 90 range covers %",
    "vs_lightgbm_eur_year": "Saving vs LightGBM plan (EUR/year)",
    "vs_lightgbm_ci": "95% interval vs LightGBM (EUR/year)",
    "params": "Parameters",
    "trials": "Trials",
    "bias": "Mean error (bias)",
    "rmse": "Root mean square error",
    "contains_control": "Control token in the prompt",
    "tokens_per_number": "Tokens per number",
    "all_digits_single_pct": "Numbers with one token per digit %",
    "numbers_with_merged_digits": "Numbers with merged digits",
    "test_pinball": "Test pinball (EUR/MWh)",
    "val_pinball": "Validation pinball (EUR/MWh)",
    "train_minutes": "Training minutes (CPU)",
    "brier_with_contradiction": "Brier with a contradiction",
    "brier_loss": "Brier loss against the record",
    "verdict": "Verdict (limit 0.005)",
    "max_probability_diff": "Largest probability difference",
    "margin_mean_abs_diff": "Mean margin difference",
    "margin_correlation": "Margin correlation",
    "first_call_s": "First call (s)",
    "latency_p50_s": "p50 (s)",
    "latency_p95_s": "p95 (s)",
    "brier_without": "Brier without",
}


def lab_cards(results: list[LabResult]) -> list[dict[str, Any]]:
    """Result dictionaries for the page, each with the metric columns it actually has."""
    out = []
    for r in results:
        d = r.model_dump()
        d["cols"] = [c for c in COLUMNS if any(c in m for m in r.metrics.values())]
        out.append(d)
    return out


def card_markdown(r: LabResult) -> str:
    """The experiment card, generated from the result file (rule L7); every figure is copied."""
    cols = [c for c in COLUMNS if any(c in m for m in r.metrics.values())]
    lines = [
        f"# {r.title}",
        "",
        "**EVALUATION: an experiment of the lab, not the live record (SPEC 17).**",
        "",
        f"Result file: `evals/results/lab-{r.experiment}.json`, created {r.created_at}.",
        "",
        f"Why companies use it: {r.why}",
        "",
    ]
    if r.metrics:
        lines += ["| Variant | " + " | ".join(COLUMNS[c] for c in cols) + " |"]
        lines += ["|---|" + "---|" * len(cols)]
        for name, m in r.metrics.items():
            lines.append(f"| {name} | " + " | ".join(str(m.get(c, "-")) for c in cols) + " |")
        lines.append("")
    for p in r.paired:
        if "lo" not in p:  # a gate row without an interval (for example an invalid proposal)
            lines.append(
                f"- {p.get('split', '?')} iteration {p.get('iteration', '?')}: "
                f"{p.get('status', '?')}."
            )
            continue
        if "a" not in p:  # a gate row: candidate minus current
            sig = (
                "interval excludes zero" if p["lo"] > 0 or p["hi"] < 0 else "interval includes zero"
            )
            lines.append(
                f"- {p.get('split', '?')} iteration {p.get('iteration', '?')} "
                f"({p.get('version')}): "
                f"{p.get('status')}; candidate minus current Brier {p['diff']:+.4f}, 95% interval "
                f"[{p['lo']:+.4f}, {p['hi']:+.4f}] over {p['n']} questions ({sig}). "
                + " ".join(f"{x}." for x in p.get("reasons", []))
            )
            continue
        sig = "interval excludes zero" if p["lo"] > 0 or p["hi"] < 0 else "interval includes zero"
        if "p_holm" in p:  # the registered reading also needs the corrected p-value
            sig += f"; Holm-adjusted p {p['p_holm']:.3f}: {p['label']}"
        lines.append(
            f"- {p['a']} minus {p['b']}: Brier difference {p['diff']:+.4f}, 95% interval "
            f"[{p['lo']:+.4f}, {p['hi']:+.4f}] over {p['n']} questions ({sig})."
        )
    lines += [""] + [f"- {n}" for n in r.notes]
    if r.limits:
        lines += ["", "## What this does and does not show", ""] + [f"- {x}" for x in r.limits]
    lines += ["", f"Paid-call cost: US${r.cost_usd:.2f}.", ""]
    return "\n".join(lines)


def budget_spent(path: Path) -> float | None:
    """Total US$ of paid lab runs from the `LAB_BUDGET.md` table (the record of spend).

    Sums the "US$" column of the table; None when the file is missing. The per-result `cost_usd`
    fields do not cover every paid run (for example the distillation labels), so the page total is
    taken from here.
    """
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return None
    total = 0.0
    for line in lines:
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) == 6 and re.fullmatch(r"\d+\.\d+", cells[4]):
            total += float(cells[4])
    return round(total, 6)
