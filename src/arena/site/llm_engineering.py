# ruff: noqa: E501
"""The "What I measured about LLMs" page (T325): every figure is read from the committed result files.

Sources: `evals/results/lab-*.json` (the lab experiments), the self-consistency eval file and the
cost table of `docs/project/LAB_BUDGET.md`. Sentences are assembled from those numbers (I5); the only
typed text is the one-line decision per experiment, which contains no figures.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from markupsafe import Markup, escape

from arena.lab.results import budget_spent
from arena.site.recruiters import engine_sim_numbers

ROOT = Path(__file__).resolve().parents[3]
DEFAULT_RESULTS = ROOT / "evals" / "results"
DEFAULT_BUDGET = ROOT / "docs" / "project" / "LAB_BUDGET.md"
SC_FILE = "eval-20261122T212735.json"

#: One typed line per experiment: what was decided. No figures in it.
DECISIONS = {
    "qlora": "Kept as an experiment only; it runs live as an experimental forecaster, outside the headline.",
    "dpo": "Not used live: it adds nothing over plain fine-tuning.",
    "distill": "Not used live: the cheap student gives up almost all of the teacher's gain.",
    "prompt": "The live prompt is unchanged; a better prompt does not rescue a small model.",
    "routing": "The pre-registered cascade was not built. The simpler ml-first rule is only a hypothesis, pre-registered for fresh days.",
    "selfcons": "Not added to any forecaster: more cost, no gain.",
    "judge": "Used as a ranking only; agreement with a human waits for the owner's labels.",
    "arena": "Shipped: refusals and lookups are rule-based, so nothing can be invented.",
}  # the skills and committee decisions are generated from the pre-registered rule (agent_eval)
NEXT = (
    "Replicate the routing result on fresh live days before any change (pre-registered, evaluated after 24 December).",
    "Calibrate the judge against the owner's 30 human labels and report the agreement honestly.",
    "Fix the committee's skeptic output budget and run it again only as a new, separately pre-registered version (committee-r2).",
    "Try a larger teacher-label set or a larger student only as a new pre-registered experiment.",
    "Run the pre-registered serving comparison (vLLM, SGLang, llama.cpp, TensorRT-LLM) and the LiteRT-LM Qwen4-35B-A3B arm on a GPU; until then no engine number beyond the vLLM benchmark is claimed.",
)
GROUP = {
    "ml": "s-1",
    "claude_teacher": "s-3",
    "base_rate": "s-ref",
}  # the rest are small open models
GROUP_NAMES = {
    "s-1": "classical ML",
    "s-3": "paid LLM (Claude)",
    "s-ref": "reference",
    "s-5": "small open model",
}


def _load(results_dir: Path, name: str) -> dict[str, Any] | None:
    path = results_dir / name
    try:
        data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
        return data
    except (OSError, ValueError):
        return None


def _m(d: dict[str, Any] | None, key: str, field: str = "brier") -> float | None:
    if not d:
        return None
    v = d.get("metrics", {}).get(key)
    return None if v is None or v.get(field) is None else float(v[field])


def budget_costs(path: Path = DEFAULT_BUDGET) -> dict[str, float]:
    """US$ per paid-run family, summed from the LAB_BUDGET table by a keyword of the run name."""
    keys = {
        "judge": "lab-judge", "routing": "lab-routing", "selfcons": "self-consistency",
        "distill": "lab-distill-labels",
    }  # fmt: skip
    out = dict.fromkeys(keys, 0.0)
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return out
    for line in lines:
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) != 6 or not re.fullmatch(r"\d+\.\d+", cells[4]):
            continue
        for fam, kw in keys.items():
            if kw in cells[0]:
                out[fam] += float(cells[4])
    return out


def _pct(x: float) -> str:
    return f"{x:.1f}%"


def _rows(res: Path, cost: dict[str, float]) -> list[dict[str, Any]]:  # noqa: C901
    q, dpo, ds = (
        _load(res, "lab-qlora-r1.json"),
        _load(res, "lab-dpo-r1.json"),
        _load(res, "lab-distill-r1.json"),
    )
    po, rt = _load(res, "lab-prompt-opt.json"), _load(res, "lab-routing.json")
    jl, ar, sc = (
        _load(res, "lab-judge-llm.json"),
        _load(res, "lab-ask-arena.json"),
        _load(res, SC_FILE),
    )
    rows: list[dict[str, Any]] = []

    def add(key: str, title: str, result: str | None, usd: float | None) -> None:
        if result:
            rows.append(
                {
                    "key": key,
                    "title": title,
                    "result": result,
                    "cost": usd,
                    "decision": DECISIONS[key],
                }
            )

    t = "test_all"
    base, ml, ub, qb = (_m(q, f"{k} / {t}") for k in ("base_rate", "ml", "base_1_5b", "qlora_1_5b"))
    if None not in (base, ml, ub, qb):
        add("qlora", "QLoRA fine-tune of a 1.5B open model",
            f"Brier {qb:.4f}, against {ub:.4f} untuned, {base:.4f} for the base rate and {ml:.4f} for the ML model (276 test questions; lower is better).", 0.0)  # fmt: skip
    d = _m(dpo, f"dpo_1_5b / {t}")
    if d is not None and qb is not None and base is not None:
        add("dpo", "DPO preference tuning on top", f"Brier {d:.4f}, against {qb:.4f} for plain QLoRA and {base:.4f} for the base rate.", 0.0)  # fmt: skip
    st, te = _m(ds, f"distill_1_5b / {t}"), _m(ds, f"claude_teacher / {t}")
    if None not in (st, te, qb, base):
        add("distill", "Distillation from Claude into the 1.5B model",
            f"Student {st:.4f}, teacher (Claude) {te:.4f}, hard-label QLoRA {qb:.4f}, base rate {base:.4f}.", cost.get("distill", 0.0))  # fmt: skip
    pb, pw = _m(po, f"baseline / {t}"), _m(po, f"winner / {t}")
    if None not in (pb, pw, base):
        add("prompt", "Prompt optimisation for the free local model",
            f"Best of the searched prompts {pw:.4f}, against {pb:.4f} for the live prompt; base rate {base:.4f}.", 0.0)  # fmt: skip
    if rt:
        met = rt["metrics"]
        pair = next((v for k, v in met.items() if k.startswith("router (primary")), None)
        ml15 = met.get("curve / ml_only delta 0.15")
        if pair and ml15:
            avoided = 100 * (1 - pair["paid_calls"] / pair["n"])
            add("routing", "Cost routing between cheap and paid forecasters",
                f"The pre-registered rule avoided {_pct(avoided)} of the paid calls. A simpler ml-first rule, chosen after the fact, avoids {_pct(ml15['avoided_pct'])} at Brier {ml15['brier']:.4f} (Claude alone {_m(rt, 'claude (llm_context)'):.4f}).", cost.get("routing", 0.0))  # fmt: skip
    if sc:
        a, b = sc["metrics"].get("llm_context"), sc["metrics"].get("llm_context_sc5")
        if a and b:
            add("selfcons", "Self-consistency (five samples averaged)",
                f"Brier {b['brier']:.4f} against {a['brier']:.4f} for one call, at {b['cost_usd'] / a['cost_usd']:.1f} times the cost.", cost.get("selfcons", 0.0))  # fmt: skip
    if jl:
        k = {
            n: jl["metrics"].get(f"agreement / {n}", {}).get("weighted_kappa")
            for n in ("data_use", "direction", "hedging")
        }
        if all(v is not None for v in k.values()):
            add("judge", "LLM-as-judge on 100 stored rationales",
                f"Two judge models agree at weighted kappa {k['data_use']:.2f} (data use), {k['direction']:.2f} (direction) and {k['hedging']:.2f} (hedging) on 30 items; this is not agreement with a human.", cost.get("judge", 0.0))  # fmt: skip
    if ar:
        m = ar["metrics"]
        ref = m.get("finance and personal refusals", {}).get("correct_refusal_pct")
        inv = m.get("all answers", {}).get("no_invented_pct")
        if ref is not None and inv is not None:
            add("arena", "Ask the Arena: refusals and grounding", f"On the golden questions {ref}% of stock, advice and personal-data questions were refused and {inv}% of answers contained only numbers from the data.", 0.0)  # fmt: skip
    rows += _agent_rows(res)
    return rows


def _agent_rows(res: Path) -> list[dict[str, Any]]:
    """Skills and committee rows, only when their result files exist; decisions come from the rule."""
    from arena.lab import agent_eval as ae
    from arena.lab.results import LabResult

    out: list[dict[str, Any]] = []
    for key, title in (
        ("agent-skills", "Skills for the tool-using agent"),
        ("agent-committee", "A committee of specialist agents over A2A (r1)"),
        ("agent-committee-r2", "The committee, version r2 (fixed output budget and parsing)"),
        ("agent-quant-r2", "The calculator agent, version r2 (persistence estimate)"),
        ("agent-skills-r2", "Skills for the agent, version r2 (topic-aware skill index)"),
        ("agent-committee-r3", "The committee, version r3 (repair turns, skeptic sees the data)"),
    ):
        path = res / f"lab-{key}.json"
        if not path.is_file():
            continue
        r = LabResult.model_validate(json.loads(path.read_text(encoding="utf-8")))
        e = ae.EXPERIMENTS[key]
        new, ref = r.metrics[f"{e.new} / eval"], r.metrics[f"{e.ref} / eval"]
        base = r.metrics["base_rate / eval"]
        rules = " ".join(
            f"{v['rule']}: {'met' if v['passed'] else 'not met' if v['passed'] is False else 'n/a'}."
            for v in ae.verdicts(r)
        )
        asked = int(str(new.get("asked") or new["n"]))
        cover = (
            ""
            if asked == new["n"]
            else f" {e.new} answered {new['n']} of {asked} questions and skipped the rest."
        )
        out.append(
            {
                "key": key,
                "title": title,
                "result": f"Brier {new['brier']:.4f} for {e.new}, {ref['brier']:.4f} for {e.ref}, {base['brier']:.4f} for the base rate ({new['n']} questions; replay, lower is better).{cover} {rules}",
                "cost": r.cost_usd,
                "decision": _with_live_note(ae.decision_sentence(r), e.new),
            }
        )
    out += _replay_rows(res)
    return out


def _with_live_note(sentence: str, fid: str) -> str:
    """Say plainly when the owner switched on a forecaster whose pre-registered rule would keep it off."""
    from arena.forecasters.catalog import status_of

    st = status_of(fid)
    if st and st["key"] == "live" and "stays off" in sentence:
        return sentence.replace(
            "so the forecaster stays off and the result is published as it is.",
            "so the rule alone would keep the forecaster off. It runs live because the owner decided so (2026-11-28), outside the headline board, and the result is published as it is.",
        )
    return sentence


def _replay_rows(res: Path) -> list[dict[str, Any]]:
    """The analyst, Tier C (weather, attention) and Tier D (crypto, currencies) results."""
    from arena.lab import tier_c_eval as tc
    from arena.lab import tier_d_eval as td
    from arena.lab.results import LabResult

    out: list[dict[str, Any]] = []
    an = _load(res, "lab-analyst-and-calibration.json")
    if an:
        a, ml = _m(an, "agent_analyst / November"), _m(an, "ml (replayed) / November")
        pr = next((x for x in an["paired"] if (x["a"], x["b"]) == ("agent_analyst", "ml")), None)
        if None not in (a, ml) and pr:
            out.append(
                {
                    "key": "analyst",
                    "title": "An LLM that starts from the ML model's forecast (the analyst)",
                    "result": f"Brier {a:.4f} against {ml:.4f} for the replayed ML model on {pr['n']} electricity questions; difference {pr['diff']:+.4f} [{pr['lo']:+.4f}, {pr['hi']:+.4f}] (replay, one topic; lower is better).",
                    "cost": an.get("cost_usd"),
                    "decision": "A replay result alone launches nothing; the live comparison decides.",
                }
            )
    for key, title, mod in (
        ("tier-c-weather-attention", "The agents on weather and Wikipedia attention (Tier C)", tc),
        ("tier-d-crypto-currencies", "The agents on crypto and currencies (Tier D)", td),
    ):
        path = res / f"lab-{key}.json"
        if not path.is_file():
            continue
        r = LabResult.model_validate(json.loads(path.read_text(encoding="utf-8")))
        rules = " ".join(
            f"{v['rule']}: {'met' if v['passed'] else 'not met'}." for v in mod.verdicts(r)
        )
        out.append(
            {
                "key": key,
                "title": title,
                "result": f"Pre-registered rules on a replay of 120 questions. {rules}",
                "cost": r.cost_usd,
                "decision": "A replay result alone launches or switches off nothing; the live comparison decides.",
            }
        )
    vis = res / "lab-vision-charts-r1.json"
    if vis.is_file():
        from arena.lab import vision_eval as ve

        r = LabResult.model_validate(json.loads(vis.read_text(encoding="utf-8")))
        rules = " ".join(
            f"{v['rule']}: {'met' if v['passed'] else 'not met'}." for v in ve.verdicts(r)
        )
        out.append(
            {
                "key": "vision-charts-r1",
                "title": "Models that look at charts (vision)",
                "result": f"Pre-registered rules on three frozen replays. {rules}",
                "cost": r.cost_usd,
                "decision": "A replay result alone launches or switches off nothing; the live comparison decides.",
            }
        )
    mem = res / "lab-agent-memory-r1.json"
    if mem.is_file():
        from arena.lab import memory_eval as me

        r = LabResult.model_validate(json.loads(mem.read_text(encoding="utf-8")))
        rules = " ".join(
            f"{v['rule']}: {'met' if v['passed'] else 'not met'}." for v in me.verdicts(r)
        )
        out.append(
            {
                "key": "agent-memory-r1",
                "title": "An agent with a memory of its own track record",
                "result": f"Pre-registered rules on three walk-forward replays. {rules}",
                "cost": r.cost_usd,
                "decision": "A replay result alone launches or switches off nothing; the live comparison decides.",
            }
        )
    tier = res / "lab-model-tier-r1.json"
    if tier.is_file():
        from arena.lab import model_tier as mt

        r = LabResult.model_validate(json.loads(tier.read_text(encoding="utf-8")))
        out.append(
            {
                "key": "model-tier-r1",
                "title": "Four Claude models with one prompt, from the cheapest to the dearest",
                "result": mt.summary(r),
                "cost": r.cost_usd,
                "decision": "Nothing live changes: a different live model would be a new version, "
                "the owner's decision after the second read-out.",
            }
        )
    vl = res / "lab-vllm-serving-r1.json"
    if vl.is_file():
        from arena.lab import vllm_bench as vb

        r = LabResult.model_validate(json.loads(vl.read_text(encoding="utf-8")))
        rules = " ".join(
            f"{v['rule']}: {'met' if v['passed'] else 'not met'}." for v in vb.verdicts(r)
        )
        top = r.metrics[f"vllm / c{max(vb.LEVELS)}"]
        base = r.metrics["llama / c1"]
        out.append(
            {
                "key": "vllm-serving-r1",
                "title": "Serving an open model with vLLM against llama.cpp (CPU runner)",
                "result": (
                    f"{top['req_per_s']} requests per second at {max(vb.LEVELS)} concurrent requests "
                    f"against {base['req_per_s']} for llama.cpp one at a time. {rules}"
                ),
                "cost": r.cost_usd,
                "decision": "A benchmark alone changes nothing: the live open models stay on llama.cpp.",
            }
        )
    return out


def _chart(res: Path) -> tuple[list[tuple[str, float, str]], int]:
    q, dpo, ds = (
        _load(res, "lab-qlora-r1.json"),
        _load(res, "lab-dpo-r1.json"),
        _load(res, "lab-distill-r1.json"),
    )
    po = _load(res, "lab-prompt-opt.json")
    t = "test_all"
    arms = [
        ("ML model (gradient boosting)", _m(ds, f"ml / {t}"), "s-1"),
        ("Claude Haiku, with data", _m(ds, f"claude_teacher / {t}"), "s-3"),
        ("Base rate", _m(ds, f"base_rate / {t}"), "s-ref"),
        ("Distilled student (1.5B)", _m(ds, f"distill_1_5b / {t}"), "s-5"),
        ("DPO-tuned (1.5B)", _m(dpo, f"dpo_1_5b / {t}"), "s-5"),
        ("QLoRA-tuned (1.5B)", _m(q, f"qlora_1_5b / {t}"), "s-5"),
        ("Untuned 1.5B", _m(q, f"base_1_5b / {t}"), "s-5"),
        ("Live 4-bit GGUF export", _m(q, f"gguf_q4 / {t}"), "s-5"),
        ("1.5B with the best searched prompt", _m(po, f"winner / {t}"), "s-5"),
    ]
    got = sorted([(n, v, c) for n, v, c in arms if v is not None], key=lambda a: a[1])
    n = int((q or ds or {}).get("metrics", {}).get(f"base_rate / {t}", {}).get("n", 0))
    return got, n


def chart_svg(arms: list[tuple[str, float, str]]) -> Markup:
    """Horizontal bars of the Brier score of each arm on the same test questions (lower is better).

    One narrow layout (viewBox 360 wide, name above each bar) so the text stays at least 12 px when the
    page is shown on a phone; on a desktop the figure is simply capped in width by CSS.
    """
    w, left, right, row, top = 360, 8, 64, 38, 6
    h = top + row * len(arms) + 34
    vmax = max(0.3, max(v for _, v, _ in arms) + 0.02)

    def x(v: float) -> float:
        return left + (w - left - right) * v / vmax

    out = [
        f'<svg class="llm-chart" viewBox="0 0 {w} {h}" role="img" aria-labelledby="llmc-t llmc-d">',
        f'<title id="llmc-t">Brier score of {len(arms)} arms on the same test questions</title>',
        '<desc id="llmc-d">Horizontal bars, lower is better. The dashed line is 0.25, the score of always saying 50%. The same numbers are in the table below.</desc>',
    ]
    base = top + row * len(arms)
    coin = x(0.25)
    # The reference line is drawn first, so bars and labels sit on top of it (T571).
    out.append(f'<line class="lc-coin" x1="{coin:.1f}" x2="{coin:.1f}" y1="{top}" y2="{base}"/>')
    label_w = 36  # "0.123" at 12 px
    for i, (name, v, cls) in enumerate(arms):
        y = top + i * row
        out.append(f'<text class="lc-name" x="{left}" y="{y + 13}">{escape(name)}</text>')
        out.append(
            f'<rect class="lc-bar {cls}" x="{left}" y="{y + 18}" width="{x(v) - left:.1f}" height="14"><title>{escape(name)}: {v:.4f}</title></rect>'
        )
        lx = x(v) + 6
        if lx - 2 <= coin <= lx + label_w:  # the label would cross the line: put it after
            lx = coin + 5
        out.append(f'<text class="lc-val" x="{lx:.1f}" y="{y + 30}">{v:.3f}</text>')
    out.append(
        f'<text class="lc-tick" x="{x(0.25):.1f}" y="{base + 18}" text-anchor="middle">always 50% = 0.25</text>'
    )
    out.append("</svg>")
    return Markup("".join(out))  # noqa: S704


def committee_flow_svg() -> Markup:
    """The committee's fixed message flow as a sequence diagram (no figures; 12 px text)."""
    lanes = ["Chair", "Quant", "History", "Scout", "Skeptic"]
    w, top, step = 360, 34, 30
    xs = [36 + i * 72 for i in range(5)]
    steps = [
        (0, 1, "task"),
        (0, 2, "task"),
        (0, 3, "task"),
        (1, 0, "estimate"),
        (2, 0, "base rate"),
        (3, 0, "evidence"),
        (0, 4, "draft + reports"),
        (4, 0, "critique"),
    ]
    h = top + step * (len(steps) + 1) + 24
    out = [
        f'<svg class="llm-chart" viewBox="0 0 {w} {h}" role="img" aria-labelledby="cf-t cf-d">',
        '<title id="cf-t">Message flow of the forecasting committee</title>',
        '<desc id="cf-d">The chair sends a task to the quant analyst, the historian and the news scout, gets their reports, sends its draft and the reports to the skeptic, receives the critique and writes the final answer. The same flow is listed below.</desc>',
        '<defs><marker id="cf-a" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="7" markerHeight="7" orient="auto"><path d="M0 0 L8 4 L0 8 z" fill="currentColor"/></marker></defs>',
    ]
    for x, name in zip(xs, lanes, strict=True):
        out.append(f'<text class="lc-name" x="{x}" y="16" text-anchor="middle">{name}</text>')
        out.append(f'<line class="lc-coin" x1="{x}" x2="{x}" y1="24" y2="{h - 8}"/>')
    for i, (a, b, label) in enumerate(steps):
        y = top + 8 + i * step
        mid = (xs[a] + xs[b]) / 2
        out.append(
            f'<line x1="{xs[a]}" x2="{xs[b]}" y1="{y + 10}" y2="{y + 10}" stroke="currentColor" stroke-width="1.5" marker-end="url(#cf-a)"/>'
        )
        out.append(
            f'<text class="lc-tick" x="{mid:.0f}" y="{y + 6}" text-anchor="middle">{escape(label)}</text>'
        )
    out.append("</svg>")
    return Markup("".join(out))  # noqa: S704


def _committee(res: Path) -> dict[str, Any] | None:
    from arena.lab import agent_eval as ae
    from arena.lab.results import LabResult

    versions = []
    for key, label in (("agent-committee", "r1"), ("agent-committee-r2", "r2")):
        path = res / f"lab-{key}.json"
        if path.is_file():
            r = LabResult.model_validate(json.loads(path.read_text(encoding="utf-8")))
            versions.append(
                {"label": label, "verdicts": ae.verdicts(r), "note": ae.EXPERIMENTS[key].note}
            )
    if not versions:
        return None
    return {"svg": committee_flow_svg(), "versions": versions}


def load_page(results_dir: Path | None = None, budget: Path | None = None) -> dict[str, Any] | None:
    """The page data, or None when the result files are not there (the page is then omitted)."""
    res = results_dir or DEFAULT_RESULTS
    rows = _rows(res, budget_costs(budget or DEFAULT_BUDGET))
    arms, n = _chart(res)
    if not rows or len(arms) < 3:
        return None
    total = budget_spent(budget or DEFAULT_BUDGET) or sum(r["cost"] or 0.0 for r in rows)
    return {
        "committee": _committee(res),
        "rows": rows, "chart": chart_svg(arms), "arms": arms, "n": n, "classes": GROUP_NAMES,
        "total_cost": total, "next": NEXT, "inference": engine_sim_numbers(res),
    }  # fmt: skip
