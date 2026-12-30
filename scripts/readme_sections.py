"""Generate the README's results and skills sections (T142) from committed sources:
`python scripts/readme_sections.py` rewrites them, `--check` fails if they are stale.

- Results: the per-forecaster tables of the committed backtest model cards
  (docs/models/*.md), labelled as backtests; never live numbers typed by hand (I5).
- Skills: the skill -> code table of the 'For recruiters' page (src/arena/site/recruiters.py).
- Highlights (T184): five bullets whose figures are parsed from the model cards and the
  committed LLM eval results, so the README never carries a hand-typed number (I5).
- Stack: one line of the skill names from the same table.
"""

import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from arena.site.pages.roles import ROLES  # noqa: E402
from arena.site.profile_cards import readme_banner  # noqa: E402
from arena.site.recruiters import PROOFS  # noqa: E402

SITE = "https://jashd12.github.io/forecast-arena"

CARDS = (
    ("power", "Electricity: champion vs baselines"),
    ("power-lgbm", "Electricity: LightGBM challenger"),
    ("power-ts", "Electricity: time-series benchmarks"),
)


def _first_table(md: str) -> str:
    lines, out, on = md.splitlines(), [], False
    for ln in lines:
        if ln.startswith("| Forecaster |"):
            on = True
        if on:
            if not ln.startswith("|"):
                break
            out.append(ln)
    return "\n".join(out)


def results() -> str:
    parts = [
        "All numbers below are **backtests**: past days replayed through the production "
        "code, not the live record. Lower Brier is better; always saying 50% scores "
        "0.25. Generated from the model cards in `docs/models/`."
    ]
    for stem, title in CARDS:
        md = (ROOT / "docs" / "models" / f"{stem}.md").read_text(encoding="utf-8")
        span = re.search(r"Batches (\S+) to (\S+) \((\d+) batch days\)", md)
        when = f" ({span.group(1)} to {span.group(2)}, {span.group(3)} days)" if span else ""
        parts.append(f"**{title}**{when}\n\n{_first_table(md)}")
    return "\n\n".join(parts)


def _card(stem: str) -> str:
    return (ROOT / "docs" / "models" / f"{stem}.md").read_text(encoding="utf-8")


def _brier(md: str, fid: str) -> str:
    m = re.search(rf"^\| {re.escape(fid)} \| \d+ \| ([0-9.]+) \|", md, re.M)
    if not m:
        raise SystemExit(f"no Brier row for {fid}")
    return m.group(1)


def _diff(md: str, label: str) -> tuple[str, str, bool]:
    m = re.search(rf"^\| {re.escape(label)} \| ([-+0-9.]+) \| (\[[^\]]+\]) \| (yes|no)", md, re.M)
    if not m:
        raise SystemExit(f"no comparison row {label!r}")
    return m.group(1), m.group(2), m.group(3) == "yes"


def highlights() -> str:
    power, lgbm, mlp, ts = (_card(c) for c in ("power", "power-lgbm", "power-mlp", "power-ts"))
    span = re.search(r"\((\d+) batch days\)", power)
    days = span.group(1) if span else "?"
    d, ci, _ = _diff(power, "ml - base_rate")
    ld, lci, lok = _diff(lgbm, "ml_lgbm - ml")
    md, mci, mok = _diff(mlp, "ml_mlp - ml")
    ts_rows = {
        fid: _brier(ts, fid) for fid in ("ts_chronos2", "ts_chronos", "ts_sarimax", "ts_ets")
    }
    glob = _card("power-global")
    gd, gci, gok = _diff(glob, "ml_glgbm - ml")
    lab = _lab_bullets()
    runs = [
        json.loads(f.read_text(encoding="utf-8"))
        for f in sorted((ROOT / "evals" / "results").glob("eval-*.json"))
    ]
    runs = [r for r in runs if not any(v.endswith("|so") for v in r["versions"].values())]
    runs = [r for r in runs if "llm_plain" in r["metrics"]]  # JSON-validity story
    first, last = runs[0], runs[-1]
    pct = lambda r: f"{100 * r['metrics']['llm_plain']['json_valid_first_try']:.0f}%"  # noqa: E731
    lines = [
        f"- **A classical model that clearly beats the base rate** (backtest, {days} days of "
        f"German electricity): Brier {_brier(power, 'ml')} vs {_brier(power, 'base_rate')}, "
        f"paired difference {d} {ci}. Calibrated gradient-boosted quantile regression.",
        f"- **Honest champion/challenger:** an Optuna-tuned LightGBM challenger improved Brier by "
        f"{ld} {lci} ({'supported' if lok else 'not supported'}); a PyTorch network "
        f"({md} {mci}, {'supported' if mok else 'interval includes zero'}), four "
        f"time-series models (Chronos-2 {ts_rows['ts_chronos2']}, Chronos-Bolt "
        f"{ts_rows['ts_chronos']}, SARIMAX {ts_rows['ts_sarimax']}, ETS {ts_rows['ts_ets']}) and a "
        f"global LightGBM ({gd} {gci}, {'supported' if gok else 'interval includes zero'}) "
        "did not beat the champion, and say so.",
        f"- **LLM engineering with evals:** a frozen golden set caught a silent output-cap "
        f"truncation; first-try valid JSON went from {pct(first)} to {pct(last)}. Tool-using "
        "agent, LangGraph agent, RAG over past questions, tracing, hard daily cost caps.",
        "- **Forecasts locked before the truth:** an append-only, hash-chained ledger on a git "
        "branch; `arena ledger verify --git` lets anyone check that no forecast was written "
        "after its question locked. Failures are recorded as skips, never filled in.",
        "- **Runs itself:** scheduled GitHub Actions jobs, CI-gated promotion to a stable "
        "branch, health checks with incident issues, Docker, Kubernetes (kind), dbt and "
        "Airflow validated in CI.",
        *lab,
        *_inference_bullets(),
    ]
    return "\n".join(lines)


def _inference_bullets() -> list[str]:
    """Engine simulator and multi-step estimate bullets, read from their result files (I5)."""
    out: list[str] = []
    sim = ROOT / "evals" / "results" / "engine-sim-r1.json"
    if sim.is_file():
        d = json.loads(sim.read_text(encoding="utf-8"))
        pol = {p["policy"]: p for p in d["policies"]}
        base, hc, rx = pol["none"], pol["hash_chain"], pol["radix"]
        pct = lambda p: 100 * p["prefill_saved"] / base["prompt_tokens"]  # noqa: E731
        out.append(
            "- **How an inference engine spends tokens (simulation, not a measurement):** a "
            "paged-KV, chunked-prefill and prefix-cache simulator replays the project's real "
            f"prompts ({base['requests']} requests, {base['prompt_tokens']} proxy tokens): "
            f"vLLM-style hash-chain caching saves {hc['prefill_saved']} prompt tokens "
            f"({pct(hc):.1f}%), SGLang-style radix caching {rx['prefill_saved']} ({pct(rx):.1f}%). "
            "A serving harness over five engines is pre-registered; its runs are pending "
            "(`lab/prereg/serving-r2.md`)."
        )
    hor = ROOT / "evals" / "results" / "lab-horizon-r1.json"
    if hor.is_file():
        m = json.loads(hor.read_text(encoding="utf-8"))["metrics"]
        met = sum(v["h_hor1"] == "met" for v in m.values())
        out.append(
            f"- **Estimates beyond tomorrow, offered only where measured:** {met} of {len(m)} "
            "topic-and-lead checks (crypto and currencies, two to seven steps ahead) met the "
            "pre-registered calibration rule in a backtest; the site answers a lead only when "
            "that rule is met and the live next-day check is not 'not met', and these are "
            "estimates, never forecasts of record "
            "([card](docs/lab/horizon-r1.md))."
        )
    return out


def _lab_bullets() -> list[str]:
    """Bullets about the experiments lab, every figure read from the committed result files."""
    res = ROOT / "evals" / "results"
    ft = json.loads((res / "lab-qlora-r1.json").read_text(encoding="utf-8"))
    pair = {(p["a"], p["b"]): p for p in ft["paired"] if p["split"] == "test_all"}

    def fmt(a: str, b: str) -> str:
        p = pair[(a, b)]
        return f"{p['diff']:+.4f} [{p['lo']:+.4f}, {p['hi']:+.4f}]"

    dpo = json.loads((res / "lab-dpo-r1.json").read_text(encoding="utf-8"))
    dp = {(p["a"], p["b"]): p for p in dpo["paired"] if p["split"] == "test_all"}

    def fmt_dpo(a: str, b: str) -> str:
        p = dp[(a, b)]
        return f"{p['diff']:+.4f} [{p['lo']:+.4f}, {p['hi']:+.4f}]"

    po = json.loads((res / "lab-prompt-opt.json").read_text(encoding="utf-8"))
    pp = {(p["a"], p["b"]): p for p in po["paired"] if p["split"] == "test_all"}

    def fmt_po(a: str, b: str) -> str:
        p = pp[(a, b)]
        return f"{p['diff']:+.4f} [{p['lo']:+.4f}, {p['hi']:+.4f}]"

    conf = json.loads((res / "lab-conformal.json").read_text(encoding="utf-8"))["metrics"]["mean"]
    docs = json.loads((res / "lab-docs-assistant.json").read_text(encoding="utf-8"))
    dm = docs["metrics"]["docs_assistant"]

    def lab_pair(name: str, a: str, b: str) -> dict[str, float | int]:
        doc = json.loads((res / f"lab-{name}.json").read_text(encoding="utf-8"))
        return next(x for x in doc["paired"] if x["a"] == a and x["b"] == b)

    def iv(x: dict[str, float | int]) -> str:
        return f"{x['diff']:+.4f} [{x['lo']:+.4f}, {x['hi']:+.4f}]"

    an = lab_pair("analyst-and-calibration", "agent_analyst", "ml")
    qt = lab_pair("agent-quant-r2", "agent_quant", "agent")
    sk = lab_pair("agent-skills-r2", "agent_skills", "agent_quant")
    cm = lab_pair("agent-committee-r3", "agent_committee", "agent_skills")
    tc = lab_pair("tier-c-weather-attention", "agent_analyst (attention)", "ml (attention)")
    td = lab_pair("tier-d-crypto-currencies", "agent_analyst (crypto)", "ml (crypto)")
    v1 = lab_pair("vision-charts-r1", "llm_vision (all)", "llm_context (all)")
    v2 = lab_pair("vision-charts-r1", "agent_vision (all)", "agent (all)")
    mem = lab_pair("agent-memory-r1", "agent_memory (all)", "agent_skills (all)")
    recall = json.loads(
        (ROOT / "evals/results/lab-agent-memory-r1.json").read_text(encoding="utf-8")
    )["metrics"]["agent_memory / recall"]["share_recalled"]
    agents_bullet = (
        "- **Agent experiments, pre-registered, negative results published:** an LLM that starts "
        "from the classical model's forecast and changes it only for evidence "
        f"(`agent_analyst`) beat the replayed ML model by {iv(an)} on {an['n']} electricity "
        f"questions (interval below zero; replay, one topic), and by {iv(tc)} on "
        f"{tc['n']} Wikipedia-attention questions, but not on crypto ({iv(td)}, interval includes "
        "zero). The calculator agent "
        f"({iv(qt)} against the plain agent), the skills agent ({iv(sk)} against the calculator "
        f"agent) and the committee of specialist agents over the A2A protocol ({iv(cm)} against "
        f"the skills agent on {cm['n']} questions) did not meet their pre-registered rules "
        "(intervals include zero); letting a model see a chart of the same data did not help "
        f"either ({iv(v1)} for the text-plus-chart model, {iv(v2)} for the agent with a chart "
        f"tool, {v1['n']} questions), and an agent with a memory of its own track record did not "
        f"beat the same agent without it ({iv(mem)}, {mem['n']} questions; it called the memory "
        f"tool on {100 * recall:.1f}% of the questions where the rule counted, so nothing is "
        "credited to it). Four of these experiments were retired for cost on 2026-11-30; the "
        "others run live by the owner's decision, outside the headline board."
    )
    vlm = json.loads((ROOT / "evals/results/lab-vllm-serving-r1.json").read_text(encoding="utf-8"))[
        "metrics"
    ]
    vl = {
        "top": 16,
        "top_rps": vlm["vllm / c16"]["req_per_s"],
        "base_rps": vlm["llama / c1"]["req_per_s"],
        "ratio": vlm["vllm / c16"]["req_per_s"] / vlm["llama / c1"]["req_per_s"],
        "start": vlm["vllm / startup"]["seconds"],
    }
    return [
        agents_bullet,
        "- **LLM fine-tuning, measured honestly:** a QLoRA fine-tune of Qwen2.5-1.5B on replayed "
        f"questions beat its untuned self ({fmt('qlora_1_5b', 'base_1_5b')}) but not the base "
        f"rate ({fmt('qlora_1_5b', 'base_rate')}) and not the ML model "
        f"({fmt('qlora_1_5b', 'ml')}); pre-registered, time-split, negative result published "
        "(paired Brier differences, 46 test days). Preference tuning (DPO) also beat the untuned "
        f"model ({fmt_dpo('dpo_1_5b', 'base_1_5b')}) but was no different from plain "
        f"fine-tuning ({fmt_dpo('dpo_1_5b', 'qlora_1_5b')}) and still worse than the base rate "
        f"({fmt_dpo('dpo_1_5b', 'base_rate')}). The shipped 4-bit GGUF kept "
        "almost none of "
        f"that gain (Brier {fmt('gguf_q4', 'base_1_5b')} against the untuned model, "
        f"{fmt('gguf_q4', 'base_rate')} against the base rate): it runs live as an experiment "
        "and the loss from quantisation is itself a finding.",
        "- **Prompt optimisation, pre-registered:** a search over eight prompt variants for the "
        "free 1.5B model, chosen on validation data only, beat the live prompt on the frozen "
        "test sets "
        f"({fmt_po('winner', 'baseline')}) but stayed worse than the base rate "
        f"({fmt_po('winner', 'base_rate')}): prompting helps a little, it does not rescue a small "
        "model here.",
        _tsfm_bullet(),
        _more_models_bullet(),
        f"- **Uncertainty and serving:** conformal price bands raise 80% coverage from "
        f"{100 * conf['raw80']:.1f}% to {100 * conf['conformal80']:.1f}% over {conf['months']} "
        "months; LightGBM models are exported to ONNX with parity tests and served behind a "
        "REST endpoint; a cited, offline docs assistant answers "
        f"{dm['hit_pct']:.0f}% of a hand-written question set and refuses "
        f"{dm['correct_refusal_pct']:.0f}% of the out-of-scope ones.",
        "- **Serving an open model, benchmarked:** vLLM (continuous batching, OpenAI-compatible "
        f"API) at {vl['top']} concurrent requests answered {vl['ratio']:.1f} times as many "
        f"requests per second as the live llama.cpp setup on the same CPU runner "
        f"({vl['top_rps']} against {vl['base_rps']}), about as fast at one request at a time; "
        f"its cold start was {vl['start']:.0f} s against a pre-registered limit of 120 s (not "
        "met by a hair). Evaluation only: the live open models stay on llama.cpp.",
        _evaluation_bullet(res),
    ]


def _evaluation_bullet(res: Path) -> str:
    """The evaluation-engineering bullet (T499 to T504); every figure read from result files."""

    def metrics(name: str) -> dict[str, dict[str, float | int | str | None]]:
        doc = json.loads((res / f"lab-{name}.json").read_text(encoding="utf-8"))
        return dict(doc["metrics"])

    def notes(name: str) -> list[str]:
        return list(json.loads((res / f"lab-{name}.json").read_text(encoding="utf-8"))["notes"])

    cl = metrics("claims-r1")["agent"]
    sq = metrics("sql-analyst-r1")["oracle"]
    sa = metrics("sql-analyst-r1")["api"]
    return (
        "- **Evaluation engineering, offline and labelled as evaluation:** a gated improvement "
        "loop for the agent's prompt (reviewer proposal checked by code, paired day-block "
        "accept gate, once-only test split; the first paid round found no prompt that passed "
        "the gate), a "
        f"cost-quality Pareto analysis ({notes('pareto')[0].rstrip('.')}), failure clusters of "
        "agent "
        f"traces ({notes('macro-evals-r1')[0].split(';')[0]}), a tool audit "
        f"({notes('tool-evals')[0].rstrip('.')}), a claim-level evidence check "
        f"(for the `agent`, of {cl['n']} claims {cl['supported']} supported, "
        f"{cl['contradicted']} contradicted and {cl['unverifiable']} unverifiable; parser "
        "precision unknown until the owner labels a "
        "sample) and a read-only SQL analyst whose guard rejects writes, files and other tables "
        f"(harness check {sq['correct']}/{sq['n']} on {sq['n']} reference queries; the "
        f"configured API model answered {sa['correct']} of {sa['n']} correctly), plus a USD "
        "spending controller that refuses calls it cannot cover "
        "([cards](docs/lab/))."
    )


def live_line() -> str:
    """One sentence on the live record for the long result block."""
    verdict = live_verdict()
    if not verdict:
        return "Whether LLM agents beat the classical model is **too early to tell**."
    return f"First pre-registered read-out: {verdict}"


def headline() -> str:
    """The README's 'Result so far' block (P3): one backtest result, its caveat, live status."""
    power = _card("power")
    span = re.search(r"\((\d+) batch days\)", power)
    n = re.search(r"^\| ml \| (\d+) \|", power, re.M)
    days = int(span.group(1)) if span else 0
    d, ci, ok = _diff(power, "ml - persistence")
    per_day = round(int(n.group(1)) / days) if n and days else 0
    return (
        f"**Result so far (backtest, not the live record):** over {days} days of German "
        f"day-ahead electricity, the gradient-boosted model scores Brier {_brier(power, 'ml')} "
        f'against {_brier(power, "persistence")} for "same as last time" and '
        f"{_brier(power, 'base_rate')} for the base rate (lower is better; always saying 50% "
        f"scores 0.25). Paired difference to persistence: {d} {ci}"
        f"{', supported' if ok else ', interval includes zero'}. "
        f"Caveat: the {n.group(1) if n else '?'} questions come from only {days} independent "
        f"days (about {per_day} correlated questions per day), so intervals resample "
        "whole days.\n\n"
        "**Live record:** the first batch was 2026-11-13; days before 2026-11-23 are rehearsal and "
        "do not count towards the headline scores, and the official record has run since "
        "2026-11-23 (`meta/official_start.json` on the ledger branch). "
        f"{live_line()} The "
        "[Status page](https://jashd12.github.io/forecast-arena/status.html) shows the "
        "current counts."
    )


def lab() -> str:
    """The Experiments lab table: committed results with their cards, then what is pending."""
    from arena.lab.results import PLANNED, grouped, load_lab_results

    rows = ["| Technique | Status | Card |", "|---|---|---|"]
    for area, results in grouped(load_lab_results(ROOT / "evals" / "results")):
        rows.append(f"| **{area}** | | |")  # T541: five areas instead of one long list
        for r in results:
            card = f"[{r.card}]({r.card})" if r.card else "-"
            rows.append(f"| {r.title} | evaluated (not a live score) | {card} |")
    rows.append("| **Planned** | | |")
    for title, state in PLANNED:
        rows.append(f"| {title} | {state} | - |")
    rows.append("")
    rows.append(
        "Live experimental forecasters stay outside the headline board and the ensemble; "
        "several missed their pre-registered rules, and four were **retired on 2026-11-30** "
        "for cost (their earlier forecasts and cards stay). Each status, the retired list and "
        "the cascade router that was **not built** are on the "
        "[Lab page](https://jashd12.github.io/forecast-arena/lab.html); see also "
        "[what I measured about LLMs]"
        "(https://jashd12.github.io/forecast-arena/llm-engineering.html) "
        "and the [explainer](docs/explainers/06-experiments-lab.md)."
    )
    return "\n".join(rows)


def audit() -> str:
    """The forecast-audit block: the headline sentence and the commands, from the report (I5)."""
    from arena.site.forecast_audit import load_case

    case = load_case()
    if case is None:
        return "_The forecast-audit example files are missing._"
    return (
        "**[forecast-audit](examples/forecast-audit/)**: a small offline tool (Python 3.12 "
        "standard library only) that asks whether alerts sent from a model's probabilities "
        "beat a baseline, including the days the model misses. Two CSV files in, a JSON and "
        "an HTML report out.\n\n"
        f"{case['headline_en']} This is a replay of frozen records, not a live result. "
        "[Read the case](https://jashd12.github.io/forecast-arena/audit.html) or run it:\n\n"
        "```bash\nmake forecast-audit-demo\n```"
    )


def _standings() -> dict:
    return json.loads((ROOT / "docs" / "data" / "standings.json").read_text(encoding="utf-8"))


def _row(board: dict, fid: str) -> dict:
    return next(r for r in board["rows"] if r["id"] == fid)


def _lab(name: str) -> dict:
    return json.loads((ROOT / "evals" / "results" / f"lab-{name}.json").read_text(encoding="utf-8"))


def contact() -> str:
    """The contact line: only facts the owner put in `site_content/recruiter_facts.json` (H16)."""
    path = ROOT / "site_content" / "recruiter_facts.json"
    facts = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    parts = [facts[k] for k in ("city", "availability", "languages") if facts.get(k)]
    links = []
    if facts.get("linkedin"):
        links.append(f"[LinkedIn]({facts['linkedin']})")
    if facts.get("cv_url"):
        links.append(f"[CV]({facts['cv_url']})")
    if facts.get("email"):
        links.append(f"[{facts['email']}](mailto:{facts['email']})")
    line = " · ".join([*parts, *links])
    return f"**Contact and facts:** {line}" if line else ""


def top_caption() -> str:
    """The line under the standings chart, from the committed snapshot."""
    s = _standings()
    b = s["official"]
    label = f" **{b['label']}.**" if b["label"] else ""
    return (
        f"*Chart: the live official record since {s['official_start']}, rebuilt daily with the "
        "site; Brier score, lower is better; bars are 95% intervals. The comparisons below are a "
        f"snapshot of {s['generated_on']} ({b['questions']} official questions over "
        f"{s['official_days']} days;{label or ' no label'}); research project, not advice.*"
    )


def _value_bullet() -> str:
    """The euro-value bullet (decision-value-r1), copied from its result file (I5)."""
    m = _lab("decision-value-r1")["metrics"]
    b, e = m["battery / model_risk"], m["ev / model_risk"]
    return (
        "- **What the forecast is worth in euros (backtest):** scheduling a home battery on the "
        "forecast of tomorrow's German day-ahead prices instead of on no price information would "
        f"have saved {b['saving_eur_year']:.0f} EUR a year {b['saving_ci']} on {b['n']} test "
        f"days, {b['capture_pct']}% of what perfect foresight saves, and "
        f"{b['vs_persistence_eur_year']:+.0f} EUR against planning on yesterday's prices "
        f"{b['vs_persistence_ci']}; for an electric car the saving is {e['saving_eur_year']:.0f} "
        "EUR a year. Spot energy only, illustrative devices "
        "([card](docs/lab/decision-value-r1.md), [try it](https://jashd12.github.io/forecast-arena/value.html))."
    )


def _tsfm_bullet() -> str:
    """The own-transformer bullet (tsfm-own-r1), copied from its result file (I5)."""
    m = _lab("tsfm-own-r1")["metrics"]
    t, g = m["profile / tsfm_own"], m["profile / lightgbm"]
    d = m["battery / tsfm_own minus lightgbm"]
    return (
        "- **A transformer trained from scratch (backtest):** a "
        f"{m['tsfm_own / size']['params']:,}-parameter model for tomorrow's 24 hourly prices, "
        "trained in three stages on CPU, scores pinball loss "
        f"{t['profile_pinball']} against {g['profile_pinball']} for LightGBM "
        f"on {t['n']} test days, but its 80% range covers {t['coverage80_pct']}% of hours "
        f"(LightGBM {g['coverage80_pct']}%), and in euros it is a tie "
        f"({d['vs_lightgbm_eur_year']:+.1f} EUR a year on the battery {d['vs_lightgbm_ci']}). "
        "It also runs in your browser "
        "([card](docs/lab/tsfm-own-r1.md), [try it](https://jashd12.github.io/forecast-arena/value.html))."
    )


def _more_models_bullet() -> str:
    """Two more from-scratch models and what they measured, copied from their result files (I5)."""
    n = _lab("nanoforecaster-r1")["metrics"]
    r = _lab("residual-tx-r1")["metrics"]
    a, b = n["nano / test_nov"], n["base_rate / test_nov"]
    d = r["battery / residual_tx minus lightgbm"]
    params = n["nano / size"]["params"]
    return (
        "- **Two more models built from scratch, both negative (evaluation):** "
        f"a {params:,}-parameter byte-level GPT for the yes/no questions scores Brier "
        f"{a['brier']} against {b['brier']} for the base rate on {a['n']} November questions; "
        "a residual transformer over LightGBM (the Uber DeepETA pattern) changes the battery "
        f"plan by {d['vs_lightgbm_eur_year']:+.1f} EUR a year {d['vs_lightgbm_ci']}. "
        "Both are published as they came out "
        "([GPT](docs/lab/nanoforecaster-r1.md), [residual](docs/lab/residual-tx-r1.md))."
    )


def top() -> str:
    """Three result bullets (where ML wins, where the agent wins, one negative result) and the
    news-tone result, all from `docs/data/standings.json` and the committed lab results (I5)."""
    s = _standings()
    w, p, a = (s["topics_all_days"][k] for k in ("weather", "power", "attention"))
    wml, wag, wcx = (_row(w, f) for f in ("ml", "agent", "llm_context"))
    pml, pag = _row(p, "ml"), _row(p, "agent")
    aag, aml = _row(a, "agent"), _row(a, "ml")
    rank = "ahead of" if aag["brier"] < aml["brier"] else "behind"
    c = _lab("agent-committee-r2")["paired"][0]
    cm = _lab("agent-committee-r2")["metrics"]
    cost = (
        cm["agent_committee / eval"]["cost_usd_per_1k"]
        / cm["agent_skills / eval"]["cost_usd_per_1k"]
    )
    qp = next(x for x in _lab("qlora-r1")["paired"] if x["b"] == "base_rate")
    sent = _lab("sentiment")
    sp = next(x for x in sent["paired"] if x["split"] == "bigmove" and x["b"] == "ml")
    lines = [
        _value_bullet(),
        f"- **Where the ML model wins, and why:** on weather it scores Brier {wml['brier']:.3f} "
        f"against {wag['brier']:.3f} for the AI agent and {wcx['brier']:.3f} for the AI with data "
        f"({w['questions']} questions, rehearsal and official days together); on electricity "
        f"{pml['brier']:.3f} against {pag['brier']:.3f}. The ML model turns the DWD forecast into "
        "a probability with a fixed error model; the language models only read the same forecast "
        "as numbers. Too early to tell, but that is the pattern.",
        f"- **Where the AI agent wins:** on Wikipedia attention, a news-driven topic, the AI agent "
        f"scores Brier {aag['brier']:.3f}, {rank} the ML model's {aml['brier']:.3f} "
        f"({a['questions']} questions; the intervals overlap).",
        f"- **One honest negative result:** a committee of specialist agents did not beat one "
        f"agent with skills (Brier difference {c['diff']:+.4f} [{c['lo']:+.4f}, {c['hi']:+.4f}], "
        f"{c['n']} questions) and cost about {cost:.1f} times as much per question; a QLoRA "
        f"fine-tune of a 1.5B model was worse than the base rate ({qp['diff']:+.4f} "
        f"[{qp['lo']:+.4f}, {qp['hi']:+.4f}], {qp['n']} questions) ([committee]"
        "(docs/lab/agent-committee-r2.md), [fine-tune](docs/lab/qlora-r1.md)); news tone from "
        f"GDELT added no measurable gain to `ml` on crypto moves ({sp['diff']:+.4f} "
        f"[{sp['lo']:+.4f}, {sp['hi']:+.4f}], {sp['n']} questions; backtest; "
        "[card](docs/lab/sentiment.md)).",
    ]
    return "\n".join(lines)


def stack() -> str:
    """One line with the ten core items; the full table follows in the README (T390)."""
    names = [skill for skill, _, _, _ in PROOFS]
    more = f" · and {len(names) - 10} more in the table below" if len(names) > 10 else ""
    return "**Stack:** " + " · ".join(names[:10]) + more


def _count(pattern: str) -> int:
    return len(list(ROOT.glob(pattern)))


def glance() -> str:
    """One line of counts, each computed from files in the repository (I5)."""
    tests = json.loads((ROOT / "docs" / "badges" / "tests.json").read_text())["message"]
    cov = json.loads((ROOT / "docs" / "badges" / "coverage.json").read_text())["message"]
    snap = _standings()
    return (
        f"**At a glance:** {tests} tests, {cov} coverage · {_count('.github/workflows/*.yml')} "
        f"workflows · {_count('evals/results/lab-*.json')} lab evaluations · "
        f"{_count('docs/explainers/[0-9]*.md')} explainers · "
        f"{_count('docs/adr/[0-9]*.md')} decision records · official record since "
        f"{snap['official_start']}"
    )


def built() -> str:
    """How this was built, one line from docs/data/authorship.json (T542; I5)."""
    d = json.loads((ROOT / "docs" / "data" / "authorship.json").read_text(encoding="utf-8"))
    return (
        "**How this was built:** I wrote the specification and the rules, made the decisions and "
        f"merged {d['pull_requests_merged']} pull requests; AI coding agents wrote the code "
        f"({d['agent_commits']} commits) under {d['integrity_rules']} integrity rules that tests "
        "and CI enforce. [The full account](docs/HOW_THIS_WAS_BUILT.md)."
    )


def engineering() -> str:
    """Engineering in numbers, from docs/data/quality.json (T586; I5)."""
    q = json.loads((ROOT / "docs" / "data" / "quality.json").read_text(encoding="utf-8"))
    longest = q["longest_function"]
    return (
        f"**Engineering in numbers:** {q['source_lines']:,} lines of Python in "
        f"{q['source_files']} modules · {q['test_functions']:,} test functions "
        f"({q['tests_badge']}), {q['coverage_badge']} coverage · "
        f"{'strict mypy on the whole package · ' if q['mypy_strict'] else ''}ruff rule families "
        f"{', '.join(q['ruff_families'])} · {q['functions_over_60_lines']} functions over 60 "
        f"lines, the longest {longest['lines']} · {q['size_exceptions']} named size-limit "
        "exceptions, a list that can only shrink · measured by "
        "[`scripts/quality_report.py`](scripts/quality_report.py)"
    )


def skills() -> str:
    rows = ["| Skill | In this project | Code |", "|---|---|---|"]
    for skill, what, _, paths in PROOFS:
        code = "<br>".join(f"`{p}`" for p in paths)
        rows.append(f"| {skill} | {what} | {code} |")
    return "\n".join(rows)


def _readout_r1() -> dict[str, Any]:
    """The first read-out as the technical report committed it (T545a)."""
    data = json.loads((ROOT / "docs" / "report" / "readout.json").read_text(encoding="utf-8"))
    return dict(data["readout"]["r1"])


def live_verdict() -> str:
    """The first read-out in the words registered for its outcome, or "" while it is pending."""
    r1 = _readout_r1()
    if r1["status"] != "complete":
        return ""
    pairs = {(c["a"], c["b"]): c for c in r1["overall"]}

    def text(a: str, b: str) -> str:
        c = pairs[a, b]
        return f"{c['diff']:+.4f} [{c['low']:+.4f}, {c['high']:+.4f}]"

    first = f"in the first {r1['official_days']} official days"
    verdict = {
        "supported: agent is better": f"{first} the LLM agent beat the classical model",
        "supported: ml is better": f"{first} the classical model beat the LLM agent",
    }.get(
        pairs["agent", "ml"]["label"],
        f"{first} the data cannot tell the LLM agent and the classical model apart",
    )
    sanity = pairs["ml", "base_rate"]
    known = "beats" if sanity["label"] == "supported: ml is better" else "does not clearly beat"
    return (
        f"{verdict} (Brier difference {text('agent', 'ml')} on {r1['common_questions']} questions; "
        f"negative favours the agent). The classical model {known} the base rate "
        f"({text('ml', 'base_rate')})."
    )


def answer() -> str:
    """One plain sentence with the current answer to the research question (T574, I5)."""
    from datetime import date, timedelta

    from arena.analytics.readout import WINDOWS

    if verdict := live_verdict():
        r1 = _readout_r1()
        second = date.fromisoformat(r1["last_day"]) + timedelta(days=WINDOWS["r2"] - WINDOWS["r1"])
        return (
            f"**The answer so far:** {verdict}\n\n"
            "The rules were fixed before the read-out "
            "([pre-registration](lab/prereg/live-readout-r1.md), "
            "[every topic](docs/report/forecast-arena-report.md#results)). "
            f"Next read-out: {WINDOWS['r2']} official days ({second} or later)."
        )
    s = _standings()
    start = date.fromisoformat(s["official_start"])
    day30 = start + timedelta(days=WINDOWS["r1"] - 1)
    return (
        f"**The answer so far:** too early to tell. The official record started on {start}; "
        f"the first pre-registered read-out is on day {WINDOWS['r1']} ({day30} or later), "
        "with its rules fixed in advance ([pre-registration](lab/prereg/live-readout-r1.md))."
    )


def results_table() -> str:
    """Four results, one number each, all from committed files (T574, I5)."""
    power = _card("power")
    span = re.search(r"\((\d+) batch days\)", power)
    days = int(span.group(1)) if span else 0
    d, ci, ok = _diff(power, "ml - base_rate")
    b = _lab("decision-value-r1")["metrics"]["battery / model_risk"]
    c = _lab("agent-committee-r2")["paired"][0]
    live = "Too early to tell until the day-30 read-out"
    if live_verdict():
        r1 = _readout_r1()
        a = next(x for x in r1["overall"] if (x["a"], x["b"]) == ("agent", "ml"))
        live = (
            f"{a['label'][0].upper()}{a['label'][1:]} after {r1['official_days']} days: "
            f"{a['diff']:+.4f} [{a['low']:+.4f}, {a['high']:+.4f}]"
        )
    committee = "Yes" if c["hi"] < 0 else "No, worse" if c["lo"] > 0 else "No gain shown"
    return "\n".join(
        [
            "| Question | Result | Evidence |",
            "|---|---|---|",
            f"| Does the AI agent beat the classical model? | {live} | "
            f"[live record]({SITE}/leaderboard.html) |",
            f"| Does the classical model beat the base rate on electricity prices? | "
            f"{'Yes' if ok else 'Not shown'}: Brier {_brier(power, 'ml')} vs "
            f"{_brier(power, 'base_rate')}, difference {d} {ci} | "
            f"backtest, {days} days ([card](docs/models/power.md)) |",
            f"| What is the price forecast worth to a home battery? | "
            f"{b['saving_eur_year']:.0f} EUR a year {b['saving_ci']}, {b['capture_pct']}% of "
            f"perfect foresight | backtest, {b['n']} days "
            "([card](docs/lab/decision-value-r1.md)) |",
            f"| Is a committee of agents better than one agent? | "
            f"{committee}: {c['diff']:+.3f} [{c['lo']:+.3f}, {c['hi']:+.3f}], at higher cost | "
            f"evaluation, {c['n']} questions ([card](docs/lab/agent-committee-r2.md)) |",
        ]
    )


def banner_stats() -> list[tuple[str, str]]:
    """The three numbers of the README banner, from committed files (T660, I5)."""
    span = re.search(r"\((\d+) batch days\)", _card("power"))
    stats = [
        (f"{span.group(1)} days" if span else "", "of price backtests"),
        (f"{_count('evals/results/lab-*.json')} lab runs", "failures included"),
    ]
    r1 = _readout_r1()
    if r1["status"] == "complete":
        asked, days = r1["common_questions"], r1["official_days"]
        stats.insert(0, (f"{asked} questions", f"in {days} live days"))
    return [s for s in stats if s[0]]


def banners() -> dict[str, str]:
    """The README banner in both themes, by repository path."""
    return {
        f"docs/img/banner-{theme}.svg": readme_banner(banner_stats(), theme)
        for theme in ("light", "dark")
    }


def banner() -> str:
    """The `<picture>` at the top of the README; its text alternative says what it shows."""
    stats = ", ".join(f"{a} {b}" for a, b in banner_stats())
    return (
        f'<a href="{SITE}/"><picture><source media="(prefers-color-scheme: dark)" '
        'srcset="docs/img/banner-dark.svg"><img src="docs/img/banner-light.svg" width="100%" '
        'alt="Can an AI agent beat a classical model? Every forecast is locked before the answer '
        f'exists. {stats}."></picture></a>'
    )


#: The one row of each role page that the README shows.
ROLE_ROW = {
    "for-ai-engineer.html": "json_change",
    "for-ml-engineer.html": "serving_p95",
    "for-data-scientist.html": "euro",
    "for-software-engineer.html": "verify_s",
}


def _role_numbers() -> dict[str, str]:
    """The role numbers that committed files hold (the site computes the others from the ledger)."""
    from arena.site.shaping import eval_runs, json_validity_change

    res = ROOT / "evals" / "results"
    battery = _lab("decision-value-r1")["metrics"]["battery / model_risk"]
    out = {"euro": f"{battery['saving_eur_year']:.0f} EUR a year (backtest)"}
    if change := json_validity_change(eval_runs(res)):
        out["json_change"] = f"valid JSON {change['before']} → {change['after']} (evaluation)"
    timing = json.loads((res / "ledger-timing-r1.json").read_text(encoding="utf-8"))
    out["verify_s"] = (
        f"{timing['ledger']['files']:,} files verified in {timing['seconds']['verify_chain']} s"
    )
    load = json.loads((res / "serve-load-r1.json").read_text(encoding="utf-8"))
    cell = next(c for c in load["cells"] if (c["mode"], c["clients"]) == ("single", 1))
    out["serving_p95"] = f"p95 {cell['p95_ms']:g} ms with one client"
    return out


def roles() -> str:
    """One thing to look at per role, from the role pages of the site (T660)."""
    nums = _role_numbers()
    out = ["| If you hire for | Look at | Number | Code |", "|---|---|---|---|"]
    for role in ROLES:
        row = next(r for r in role.rows if r.number == ROLE_ROW[role.href])
        name = row.code.rsplit("/", 1)[-1]
        out.append(
            f"| **[{role.name}]({SITE}/{role.href})** | {row.asks} | "
            f"{nums.get(row.number, '-')} | [`{name}`]({row.code}) |"
        )
    return "\n".join(out)


#: Which generated blocks live in which file (T574: the README is short; detail is in docs/).
TARGETS: dict[str, tuple[str, ...]] = {
    "README.md": ("banner", "answer", "resultstable", "roles", "built", "contact"),
    "docs/CODE_TOUR.md": ("glance", "engineering"),
    "docs/lab/README.md": (
        "headline",
        "top",
        "highlights",
        "lab",
        "audit",
        "stack",
        "results",
        "skills",
    ),
}


def blocks() -> dict[str, str]:
    """Every generated block by name."""
    return {
        "banner": banner(),
        "answer": answer(),
        "roles": roles(),
        "resultstable": results_table(),
        "top": top(),
        "glance": glance(),
        "engineering": engineering(),
        "built": built(),
        "contact": contact(),
        "headline": headline(),
        "highlights": highlights(),
        "lab": lab(),
        "audit": audit(),
        "stack": stack(),
        "results": results(),
        "skills": skills(),
    }


def relink(md: str, prefix: str) -> str:
    """Prefix repository-relative Markdown links, for a block shown in a file below the root."""
    if not prefix:
        return md
    return re.sub(
        r"\]\((?!https?://|#|mailto:|\.\./)([^)]+)\)", lambda m: f"]({prefix}{m.group(1)})", md
    )


def render(
    text: str, names: tuple[str, ...], made: dict[str, str] | None = None, prefix: str = ""
) -> str:
    """Replace each named block between its markers; a missing marker is an error.
    `prefix` ("../../" for docs/lab/README.md) keeps repository-relative links working."""
    made = made if made is not None else blocks()
    for name in names:
        body = relink(made[name], prefix)
        start, end = f"<!-- {name}:start -->", f"<!-- {name}:end -->"
        pat = re.compile(re.escape(start) + r".*?" + re.escape(end), re.S)
        if not pat.search(text):
            raise SystemExit(f"missing the {start} ... {end} markers")
        text = pat.sub(lambda _m, b=body, s=start, e=end: f"{s}\n{b}\n{e}", text)
    return text


if __name__ == "__main__":
    made = blocks()
    stale = []
    for rel, names in TARGETS.items():
        path = ROOT / rel
        old = path.read_text(encoding="utf-8")
        prefix = "../" * rel.count("/")
        new = render(old, names, made, prefix)
        if new != old:
            stale.append(rel)
            if "--check" not in sys.argv:
                path.write_text(new, encoding="utf-8")
    for rel, svg in banners().items():
        path = ROOT / rel
        if not path.is_file() or path.read_text(encoding="utf-8") != svg:
            stale.append(rel)
            if "--check" not in sys.argv:
                path.write_text(svg, encoding="utf-8")
    if "--check" in sys.argv:
        if stale:
            print(
                f"generated sections are stale in {', '.join(stale)}: "
                "run python scripts/readme_sections.py"
            )
            sys.exit(1)
        print("README sections up to date")
    else:
        print("README sections written")
