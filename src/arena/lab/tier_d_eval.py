# ruff: noqa: E501
"""Lab result of Tier D: the tool-using agents on crypto and currency questions from price history (T408).

Pre-registered in `lab/prereg/tier-d-crypto-currencies.md` before the set was built and before any
call. One eval run on `evals/golden/replay-crypto-markets-history.jsonl` (60 crypto and 60 currency
questions built offline from the recorded CoinGecko and ECB history); the `ml` arm is the replayed
production model of each topic, the base rate is the production base-rate forecaster's probability.
Paired intervals are day-block 95% intervals computed here from the stored rows. Every number comes
from the stored files (I5). Tier D alone launches nothing.
"""

from __future__ import annotations

import hashlib
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from arena.evals.golden import load
from arena.lab.results import LabResult
from arena.lab.tier_c_eval import _pair, _row, _rows

PREREG = "lab/prereg/tier-d-crypto-currencies.md"
GOLDEN = Path("evals/golden/replay-crypto-markets-history.jsonl")
ML_PROBS = Path("evals/golden/replay-crypto-markets-history.ml-probs.json")
ARMS = ("agent", "agent_skills", "agent_analyst")
TOPICS = ("crypto", "markets")
LABEL = {"crypto": "crypto", "markets": "currencies"}
COST_RATIO_MAX = 1.75


def build(
    res: Mapping[str, Any],
    ml_doc: Mapping[str, Any],
    *,
    prereg_path: Path = Path(PREREG),
    golden_path: Path = GOLDEN,
) -> LabResult:
    """The `LabResult` of Tier D from the stored eval run, the replayed `ml` and the base rates."""
    items, sha = load(golden_path)
    if not (ml_doc["golden_sha256"] == res["golden_sha256"] == sha):
        raise ValueError(
            "the ml probabilities, the run and the golden file disagree on the golden file"
        )
    missing = [a for a in ARMS if a not in res["metrics"]]
    if missing:
        raise ValueError(f"the eval run has no arm {', '.join(missing)}")
    ml = {k: float(v) for k, v in ml_doc["probabilities"].items()}
    base = {i.question.question_id: float(i.base_rate) for i in items if i.base_rate is not None}
    metrics: dict[str, dict[str, float | int | str | None]] = {}
    paired: list[dict[str, Any]] = []
    for topic in TOPICS:
        name = LABEL[topic]
        rows = {arm: _rows(res, arm, topic) for arm in ARMS}
        qids = sorted(set.intersection(*(set(r) for r in rows.values())) & set(base))
        y = [rows["agent"][q]["outcome"] for q in qids]
        for arm in ARMS:
            metrics[f"{arm} / {name}"] = _row([rows[arm][q]["probability"] for q in qids], y)
        metrics[f"ml (replayed model) / {name}"] = _row([ml[q] for q in qids], y)
        metrics[f"base_rate / {name}"] = _row([base[q] for q in qids], y)
        probs = {arm: {q: r["probability"] for q, r in rows[arm].items()} for arm in ARMS}
        probs["ml"] = {q: ml[q] for q in qids}
        probs["base_rate"] = {q: base[q] for q in qids}
        ref = rows["agent"]
        for arm in ARMS[1:]:
            paired.append(_pair(probs, ref, arm, "agent", name))
        for arm in ARMS:
            paired.append(_pair(probs, ref, arm, "ml", name))
            paired.append(_pair(probs, ref, arm, "base_rate", name))
    cost = 0.0
    tokens = 0
    for arm in ARMS:
        m = res["metrics"][arm]
        cost += m["cost_usd"]
        tokens += m["input_tokens"] + m["output_tokens"]
        metrics[f"{arm} / all"] = {
            "n": m["answered"],
            "asked": m["n"],
            "brier": round(m["brier"], 4),
            "log_score": round(m["log_score"], 4),
            "ece": round(m["ece"], 4),
            "cost_usd_per_1k": round(1000 * m["cost_usd"] / m["n"], 4),
        }
    return LabResult(
        experiment="tier-d-crypto-currencies",
        title="The tool-using agents on crypto and currency questions (replay from price history)",
        created_at=res["created_at"],
        why="Daily crypto direction and currency moves are close to random; whether tools, skills "
        "or a reference model add anything there is a test of honesty as much as of accuracy. "
        "(anthropic-tool-use)",
        prereg_sha256=hashlib.sha256(prereg_path.read_bytes()).hexdigest(),
        dataset_sha256={
            "golden": sha,
            "ml_probs": hashlib.sha256(ML_PROBS.read_bytes()).hexdigest(),
            "coingecko_fixtures": "tests/fixtures/coingecko (five coins, 365 days)",
            "ecb_fixture": "tests/fixtures/ecb/exr_usd_jpy_2019-01-01.csv.gz",
        },
        artefacts={
            "eval_run": res["run_id"],
            "subset": "60 per topic, seed 0, one question per batch day where possible",
        },
        metrics=metrics,
        paired=paired,
        cost_usd=round(cost, 6),
        notes=[
            f"Run {res['run_id']} of llm-eval.yml on {res['golden']} ({res['n_items']} questions, 60 crypto and 60 currency questions built offline from the recorded CoinGecko and ECB history for batch days 2026-07-21 to 2026-11-10); a replay from price history, labelled evaluation, never the live record.",
            "`ml` is the replayed production model of each topic (no fitted parameters, walk-forward by construction), not the live forecaster; the base rate is the production base-rate forecaster on the history before each day. The replay has no news backend and no retriever; the `ml` probabilities were passed to every arm. `agent_quant` and `agent_committee` were not run (pre-registered).",
            "Versions: " + "; ".join(f"{a} `{res['versions'][a]}`" for a in ARMS) + ".",
            "Skips per arm: "
            + "; ".join(f"{a} {res['metrics'][a]['skips'] or 'none'}" for a in ARMS)
            + f". Tokens used {tokens:,} of the cap of {res['caps']['max_tokens']:,}.",
            "Paired differences are Brier(first) minus Brier(second) with day-block 95% intervals on the questions both answered; negative means the first is better. Topic in brackets.",
        ],
        limits=[
            "60 questions per topic, nearly one per batch day, over one year of one market regime; one run, one sample of the models' answers; eight confirmatory tests, no multiplicity correction.",
            "Replayed tools only (no news, no retriever) and a replayed `ml`; no arm was tuned on the set.",
            "A replay result alone launches or switches off nothing; the live comparison decides.",
        ],
        card="docs/lab/tier-d-crypto-currencies.md",
    )


def verdicts(r: LabResult) -> list[dict[str, Any]]:
    """The pre-registered rules applied to the stored numbers: name, passed, sentence."""

    def pair(a: str, b: str, topic: str) -> dict[str, Any]:
        n = LABEL[topic]
        return next(p for p in r.paired if (p["a"], p["b"]) == (f"{a} ({n})", f"{b} ({n})"))

    def iv(p: Mapping[str, Any]) -> str:
        return f"{p['diff']:+.4f} (95% day-block interval {p['lo']:+.4f} to {p['hi']:+.4f})"

    out: list[dict[str, Any]] = []
    for topic in TOPICS:
        p = pair("agent_analyst", "ml", topic)
        out.append(
            {
                "rule": f"H-D1 ({LABEL[topic]})",
                "passed": not p["lo"] > 0,
                "text": f"agent_analyst minus ml on {LABEL[topic]} {iv(p)}; the rule needs the interval not entirely above zero.",
            }
        )
    for topic in TOPICS:
        for arm in ("agent_skills", "agent_analyst"):
            p = pair(arm, "agent", topic)
            out.append(
                {
                    "rule": f"H-D2 ({arm}, {LABEL[topic]})",
                    "passed": bool(p["hi"] < 0),
                    "text": f"{arm} minus agent on {LABEL[topic]} {iv(p)}; the rule needs the whole interval below zero.",
                }
            )
    for topic in TOPICS:
        best = min((pair(a, "base_rate", topic) for a in ARMS), key=lambda p: p["diff"])
        out.append(
            {
                "rule": f"H-D3 ({LABEL[topic]})",
                "passed": bool(best["hi"] < 0),
                "text": f"the best arm against the base rate on {LABEL[topic]}: {best['a']} minus {best['b']} {iv(best)}; the rule needs at least one arm entirely below zero.",
            }
        )
    agent = float(r.metrics["agent / all"]["cost_usd_per_1k"] or 0)
    for arm in ("agent_skills", "agent_analyst"):
        c = float(r.metrics[f"{arm} / all"]["cost_usd_per_1k"] or 0)
        out.append(
            {
                "rule": f"H-D4 ({arm})",
                "passed": c <= COST_RATIO_MAX * agent,
                "text": f"{arm} costs {c / agent:.2f} times agent per question asked; the limit is {COST_RATIO_MAX:g}.",
            }
        )
    return out
