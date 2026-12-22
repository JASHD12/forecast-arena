# ruff: noqa: E501
"""A gated improvement loop for the `agent` forecaster's system prompt (T497, `lab/prereg/agent-improve-r1.md`).

Adapted from the idea of OpenAI's "agent improvement loop" cookbook (traces, feedback, diagnosis, handoff),
with what that example lacks: the candidate is re-run on questions it was not found on, and a rule fixed
beforehand accepts or rejects it. Forecasts have real outcomes, so feedback and the gate are computed by code
from Brier scores, not written by a model. The only model-written parts are the diagnosis and the edit, and
both are data: the edit is checked by `parse_proposal` and never executed.

Everything is injected (the evaluator, the reviewer, the clock), so tests and `--dry-run` use no network.
Evaluation only (SPEC 17): nothing here touches the live `agent` or a ledger.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from arena.evals.golden import GoldenItem
from arena.lab.results import LabResult
from arena.scoring.stats import paired_brier_difference

SCHEMA = 1
EXPERIMENT = "agent-improve-r1"
PREREG = "lab/prereg/agent-improve-r1.md"
#: Gate (pre-registered): estimate and interval bound of Brier(candidate) - Brier(current).
GATE_MAX_ESTIMATE = -0.005
GATE_MAX_UPPER = 0.005
GATE_MAX_PARSE_DROP = 0.02
GATE_MAX_TOKEN_RATIO = 1.25
LENGTH_RANGE = (0.70, 1.30)
CONTRACT_MARKER = "When you are done"
PLACEHOLDER = "{max_calls}"
#: Tools without a backend in a replay: their errors are not the agent's faults.
REPLAY_UNAVAILABLE = (
    "search_news",
    "get_wikipedia",
    "wikipedia",
    "similar_past_questions",
    "get_ml_forecast",
)
CONFIDENT = (0.2, 0.8)


@dataclass(frozen=True)
class EvalOutput:
    """What one evaluation run returns to the loop."""

    rows: list[dict[str, Any]]
    traces: dict[str, dict[str, Any]]
    metrics: dict[str, Any]
    version: str
    cost_usd: float


#: `evaluate(split, items, prompt_version)`; `prompt_version` None means the current agent.
Evaluator = Callable[[str, Sequence[GoldenItem], str | None], EvalOutput]
#: `review(system, user)` returns the reviewer's text and what the call cost in USD.
Reviewer = Callable[[str, str], tuple[str, float]]


def brier_of(row: dict[str, Any]) -> float | None:
    """Squared error of one answered row, or None when it has no probability."""
    p = row.get("probability")
    return None if p is None else (float(p) - float(row["outcome"])) ** 2


def export_traces(
    rows: Sequence[dict[str, Any]], traces: dict[str, dict[str, Any]]
) -> list[dict[str, Any]]:
    """One JSON-ready record per question: outcome, answer, Brier, skip reason and compact tool trace."""
    out = []
    for r in rows:
        t = traces.get(r["question_id"], {})
        out.append(
            {
                "schema": SCHEMA,
                "question_id": r["question_id"],
                "day": r["day"],
                "outcome": r["outcome"],
                "probability": r["probability"],
                "brier": brier_of(r),
                "skip": r["skip"],
                "detail": r.get("detail"),
                "tool_calls": [
                    {k: c.get(k) for k in ("tool", "args", "ok", "error")}
                    for c in t.get("tool_calls", [])
                ],
            }
        )
    return out


def feedback(records: Sequence[dict[str, Any]], *, worst: int = 5) -> dict[str, Any]:
    """Deterministic signals from exported traces (no model): worst answers, confident misses, tool
    errors (replay-unavailable tools counted apart), parse failures, calibration bins."""
    done = [r for r in records if r["probability"] is not None]
    mean_p = sum(r["probability"] for r in done) / len(done) if done else None
    rate = sum(r["outcome"] for r in done) / len(done) if done else None
    brier = sum(r["brier"] for r in done) / len(done) if done else None
    ranked = sorted(done, key=lambda r: (-r["brier"], r["question_id"]))
    misses = [
        r
        for r in ranked
        if (r["probability"] > CONFIDENT[1] and r["outcome"] == 0)
        or (r["probability"] < CONFIDENT[0] and r["outcome"] == 1)
    ]
    errors: dict[str, int] = {}
    unavailable: dict[str, int] = {}
    no_tool = 0
    for r in records:
        if not r["tool_calls"]:
            no_tool += 1
        for c in r["tool_calls"]:
            if c.get("ok") is False:
                bucket = unavailable if c["tool"] in REPLAY_UNAVAILABLE else errors
                bucket[c["tool"]] = bucket.get(c["tool"], 0) + 1
    bins = []
    for lo, hi in ((0.0, 0.2), (0.2, 0.4), (0.4, 0.6), (0.6, 0.8), (0.8, 1.0001)):
        b = [r for r in done if lo <= r["probability"] < hi]
        bins.append(
            {
                "bin": f"{lo:.1f}-{min(hi, 1.0):.1f}",
                "n": len(b),
                "mean_forecast": sum(r["probability"] for r in b) / len(b) if b else None,
                "yes_rate": sum(r["outcome"] for r in b) / len(b) if b else None,
            }
        )
    return {
        "n": len(records),
        "answered": len(done),
        "brier": brier,
        "mean_forecast": mean_p,
        "yes_rate": rate,
        "parse_failures": sum(1 for r in records if r["skip"] == "parse_failure"),
        "skips": len([r for r in records if r["skip"]]),
        "no_tool_questions": no_tool,
        "tool_errors": errors,
        "unavailable_in_replay": unavailable,
        "worst": [_brief(r) for r in ranked[:worst]],
        "confident_misses": [_brief(r) for r in misses[:worst]],
        "calibration": bins,
    }


def _brief(r: dict[str, Any]) -> dict[str, Any]:
    return {
        "question_id": r["question_id"],
        "probability": r["probability"],
        "outcome": r["outcome"],
        "brier": r["brier"],
        "tools": [f"{c['tool']}:{'ok' if c.get('ok') else 'error'}" for c in r["tool_calls"]],
    }


def build_reviewer_input(
    current_prompt: str, fb: dict[str, Any], rejections: Sequence[str] = ()
) -> str:
    """The user message of the reviewer: current prompt, computed feedback, earlier rejection reasons."""
    parts = [
        "CURRENT SYSTEM PROMPT\n<<<\n" + current_prompt + "\n>>>",
        "FEEDBACK FROM THE AGENT'S ANSWERS ON THE TRAINING QUESTIONS (computed from real outcomes)\n"
        + json.dumps(fb, indent=1, sort_keys=True),
    ]
    if rejections:
        parts.append(
            "EARLIER CANDIDATES OF THIS ROUND WERE REJECTED\n"
            + "\n".join(f"- {x}" for x in rejections)
        )
    return "\n\n".join(parts)


@dataclass(frozen=True)
class Proposal:
    """A checked edit: the diagnosis, the new prompt text and the claimed effect."""

    diagnosis: list[str]
    new_text: str
    expected_effect: str


def contract_of(prompt: str) -> str:
    """The final answer-format paragraph (from the marker to the end), which must survive any edit."""
    i = prompt.find(CONTRACT_MARKER)
    return prompt[i:].strip() if i >= 0 else ""


def parse_proposal(text: str, current_prompt: str) -> Proposal | str:
    """The checked proposal, or a string naming why it is invalid (recorded, never raised)."""
    m = re.search(r"\{.*\}", text, re.DOTALL)
    if m is None:
        return "no JSON object in the reply"
    try:
        doc = json.loads(m.group(0))
        edit = doc["edit"]
        new = edit["new_text"]
        diag = [str(x)[:300] for x in doc.get("diagnosis", [])][:5]
    except (ValueError, KeyError, TypeError):
        return "reply is not the expected JSON"
    if not isinstance(new, str) or edit.get("file") != "agent_system":
        return "edit must replace agent_system only"
    if PLACEHOLDER not in new:
        return f"placeholder {PLACEHOLDER} was removed"
    contract = contract_of(current_prompt)
    if contract and contract not in new:
        return "the final answer-format paragraph was changed or removed"
    ratio = len(new) / max(1, len(current_prompt))
    if not LENGTH_RANGE[0] <= ratio <= LENGTH_RANGE[1]:
        return f"length {ratio:.2f} of the current prompt is outside {LENGTH_RANGE}"
    if new.strip() == current_prompt.strip():
        return "the new text equals the current prompt"
    return Proposal(diag, new, str(doc.get("expected_effect", ""))[:300])


def next_version(prompt_dir: Path, name: str = "agent_system") -> str:
    """`vN` with N one above the highest existing file `<name>_vN.md`."""
    nums = [
        int(m.group(1))
        for p in prompt_dir.glob(f"{name}_v*.md")
        if (m := re.fullmatch(rf"{name}_v(\d+)\.md", p.name))
    ]
    return f"v{max(nums, default=0) + 1}"


def write_candidate(prompt_dir: Path, new_text: str, name: str = "agent_system") -> str:
    """Write the next free `<name>_vN.md`; never overwrites a file (exclusive create). Returns `vN`."""
    version = next_version(prompt_dir, name)
    with (prompt_dir / f"{name}_{version}.md").open("x", encoding="utf-8") as f:
        f.write(new_text if new_text.endswith("\n") else new_text + "\n")
    return version


@dataclass(frozen=True)
class GateResult:
    """The pre-registered accept/reject decision on one pair of runs."""

    accepted: bool
    reasons: list[str]
    n: int
    diff: float | None
    low: float | None
    high: float | None
    parse_rate_current: float
    parse_rate_candidate: float
    tokens_ratio: float | None


def _parse_rate(rows: Sequence[dict[str, Any]]) -> float:
    return 1.0 - sum(1 for r in rows if r["skip"] == "parse_failure") / max(1, len(rows))


def _tokens_per_question(out: EvalOutput) -> float:
    m = out.metrics
    per_question: float = (m.get("input_tokens", 0) + m.get("output_tokens", 0)) / max(
        1, m.get("n", len(out.rows))
    )
    return per_question


def gate(current: EvalOutput, candidate: EvalOutput) -> GateResult:
    """Accept only if all pre-registered conditions hold (see the prereg)."""
    cur = {r["question_id"]: r for r in current.rows if r["probability"] is not None}
    cand = {r["question_id"]: r for r in candidate.rows if r["probability"] is not None}
    qids = sorted(set(cur) & set(cand))
    reasons: list[str] = []
    diff = low = high = None
    if len(qids) < 2:
        reasons.append("fewer than 2 questions answered by both")
    else:
        iv = paired_brier_difference(
            [cur[q]["day"] for q in qids],
            [cand[q]["probability"] for q in qids],
            [cur[q]["probability"] for q in qids],
            [cur[q]["outcome"] for q in qids],
        )
        diff, low, high = iv.estimate, iv.low, iv.high
        if diff > GATE_MAX_ESTIMATE:
            reasons.append(f"Brier difference {diff:+.4f} is not at most {GATE_MAX_ESTIMATE}")
        if high >= GATE_MAX_UPPER:
            reasons.append(f"interval upper bound {high:+.4f} is not below {GATE_MAX_UPPER}")
    pc, pn = _parse_rate(current.rows), _parse_rate(candidate.rows)
    if pn < pc - GATE_MAX_PARSE_DROP:
        reasons.append(f"parse rate {pn:.3f} is more than 2 points below {pc:.3f}")
    tc = _tokens_per_question(current)
    ratio = _tokens_per_question(candidate) / tc if tc else None
    if ratio is not None and ratio > GATE_MAX_TOKEN_RATIO:
        reasons.append(f"tokens per question ratio {ratio:.2f} is above {GATE_MAX_TOKEN_RATIO}")
    return GateResult(not reasons, reasons, len(qids), diff, low, high, pc, pn, ratio)


@dataclass
class Iteration:
    """One proposal and what happened to it."""

    n: int
    status: str  # invalid_proposal | rejected | accepted | no_reply
    detail: str = ""
    version: str | None = None
    diagnosis: list[str] = field(default_factory=list)
    gate: GateResult | None = None
    cost_usd: float = 0.0


@dataclass
class RoundResult:
    """Everything the loop did, for the result file, the card and the handoff."""

    train: EvalOutput
    feedback: dict[str, Any]
    baseline_val: EvalOutput
    iterations: list[Iteration]
    accepted_version: str | None
    accepted_text: str | None
    test_current: EvalOutput | None
    test_candidate: EvalOutput | None
    test_gate: GateResult | None
    spent_usd: float
    stop_reason: str


def run_round(  # noqa: PLR0913
    *,
    evaluate: Evaluator,
    review: Reviewer,
    train: Sequence[GoldenItem],
    validation: Sequence[GoldenItem],
    test: Sequence[GoldenItem],
    current_prompt: str,
    reviewer_system: str,
    prompt_dir: Path,
    max_iter: int = 3,
    max_usd: float = 0.95,
    keep_accepted: bool = True,
) -> RoundResult:
    """Traces, feedback, up to `max_iter` proposals gated on validation, and a once-only test.

    Rejected candidate files are removed again; an accepted one stays only with `keep_accepted`.
    Stops cleanly (and says so in `stop_reason`) when the spend reaches `max_usd`.
    """
    spent = 0.0
    train_out = evaluate("train", train, None)
    spent += train_out.cost_usd
    fb = feedback(export_traces(train_out.rows, train_out.traces))
    base_val = evaluate("validation", validation, None)
    spent += base_val.cost_usd
    iterations: list[Iteration] = []
    rejections: list[str] = []
    accepted: tuple[str, str] | None = None
    cand_val: EvalOutput | None = None
    stop = "no candidate passed the gate"
    for i in range(1, max_iter + 1):
        if spent >= max_usd:
            stop = f"budget stop: {spent:.4f} of {max_usd:.2f} USD spent"
            break
        text, cost = review(reviewer_system, build_reviewer_input(current_prompt, fb, rejections))
        spent += cost
        prop = parse_proposal(text, current_prompt)
        if isinstance(prop, str):
            iterations.append(Iteration(i, "invalid_proposal", prop, cost_usd=cost))
            rejections.append(f"proposal {i} was invalid: {prop}")
            continue
        version = write_candidate(prompt_dir, prop.new_text)
        path = prompt_dir / f"agent_system_{version}.md"
        try:
            cand = evaluate("validation", validation, version)
            spent += cand.cost_usd
            g = gate(base_val, cand)
            ok = g.accepted
            iterations.append(
                Iteration(i, "accepted" if ok else "rejected", "; ".join(g.reasons), version,
                          prop.diagnosis, g, cost + cand.cost_usd)
            )  # fmt: skip
            if ok:
                accepted, cand_val = (version, prop.new_text), cand
                stop = "candidate accepted on validation"
                break
            rejections.append(f"candidate {i} was rejected: {'; '.join(g.reasons)}")
        finally:
            if path.exists() and (accepted is None or accepted[0] != version or not keep_accepted):
                path.unlink()
    t_cur = t_cand = t_gate = None
    if accepted is not None and cand_val is not None:
        if spent >= max_usd:
            stop = f"budget stop before the test set: {spent:.4f} of {max_usd:.2f} USD spent"
        else:
            # the candidate file must exist for the test run, even when it is removed afterwards
            path = prompt_dir / f"agent_system_{accepted[0]}.md"
            existed = path.exists()
            if not existed:
                path.write_text(accepted[1], encoding="utf-8")
            try:
                t_cur = evaluate("test", test, None)
                t_cand = evaluate("test", test, accepted[0])
            finally:
                if not keep_accepted and not existed and path.exists():
                    path.unlink()
            spent += t_cur.cost_usd + t_cand.cost_usd
            t_gate = gate(t_cur, t_cand)
    return RoundResult(
        train_out, fb, base_val, iterations, accepted[0] if accepted else None,
        accepted[1] if accepted else None, t_cur, t_cand, t_gate, spent, stop,
    )  # fmt: skip


def _gate_dict(g: GateResult | None) -> dict[str, Any] | None:
    if g is None:
        return None
    return {
        "accepted": g.accepted, "reasons": g.reasons, "n": g.n, "diff": g.diff, "lo": g.low,
        "hi": g.high, "parse_rate_current": g.parse_rate_current,
        "parse_rate_candidate": g.parse_rate_candidate, "tokens_ratio": g.tokens_ratio,
    }  # fmt: skip


def verdict(r: RoundResult) -> str:
    """One sentence, from the numbers only."""
    if r.accepted_version is None:
        return (
            "No proposed prompt passed the validation gate; the test set was not used. "
            f"({r.stop_reason})"
        )
    if r.test_gate is None:
        return f"{r.accepted_version} passed validation; the test did not run ({r.stop_reason})."
    t = r.test_gate
    return (
        f"{r.accepted_version} passed validation and the test gate "
        f"{'confirmed' if t.accepted else 'did not confirm'} it "
        f"(test Brier difference {t.diff:+.4f}, 95% interval {t.low:+.4f} to {t.high:+.4f}, n={t.n})."
        if t.diff is not None
        else f"{r.accepted_version} passed validation; the test had too few answers."
    )


def to_lab_result(
    r: RoundResult,
    *,
    created_at: datetime,
    prereg_text: str,
    datasets: dict[str, str],
    versions: dict[str, str],
) -> LabResult:
    """The stored result (evaluation, not a live score)."""

    def arm(o: EvalOutput | None) -> dict[str, float | int | str | None]:
        if o is None:
            return {"n": 0}
        m = o.metrics
        return {
            "n": m.get("n"), "answered": m.get("answered"), "brier": m.get("brier"),
            "parse_rate": _parse_rate(o.rows), "tokens_per_question": _tokens_per_question(o),
            "cost_usd": o.cost_usd, "version": o.version,
        }  # fmt: skip

    metrics = {
        "train_current": arm(r.train),
        "validation_current": arm(r.baseline_val),
        "test_current": arm(r.test_current),
        "test_candidate": arm(r.test_candidate),
    }
    paired: list[dict[str, Any]] = [
        {"split": "validation", "iteration": it.n, "version": it.version, "status": it.status,
         **(_gate_dict(it.gate) or {})}
        for it in r.iterations
    ]  # fmt: skip
    if r.test_gate is not None:
        gate = _gate_dict(r.test_gate) or {}
        paired.append({"split": "test", "version": r.accepted_version, **gate})
    return LabResult(
        experiment=EXPERIMENT,
        title="A gated improvement loop for the agent forecaster's system prompt",
        created_at=created_at.isoformat(),
        why="Companies close the loop from traces to a changed agent; here a change is accepted only if it "
        "beats the current prompt on questions it was not found on. (openai-agent-improvement-loop)",
        prereg_sha256=hashlib.sha256(prereg_text.encode("utf-8")).hexdigest(),
        dataset_sha256=datasets,
        artefacts={"agent_versions": json.dumps(versions, sort_keys=True)},
        metrics=metrics,
        paired=paired,
        cost_usd=round(r.spent_usd, 4),
        notes=[
            verdict(r),
            f"iterations: {len(r.iterations)}; invalid proposals: "
            f"{sum(1 for i in r.iterations if i.status == 'invalid_proposal')}; stop: {r.stop_reason}",
            "Evaluation on frozen sets, not a live score (I4). The live agent is unchanged (I8).",
        ],
        limits=[
            "90 validation questions over 15 days cannot resolve small effects; the gate is conservative.",
            "Up to three candidates are looked at on the same validation set; the test set is a different topic family.",
            "One model, replayed tools only (no news, Wikipedia or retrieval); provider sampling noise remains.",
        ],
    )


def handoff(r: RoundResult, *, round_id: str) -> str:
    """The note for the owner or a coding agent: diagnosis, the diff target, numbers, next steps."""
    lines = [f"# Handoff: agent improvement loop, round {round_id}", "", verdict(r), ""]
    lines += [
        "## Feedback on the training questions",
        "",
        "```json",
        json.dumps(r.feedback, indent=1, sort_keys=True),
        "```",
        "",
    ]
    lines += ["## Iterations", ""]
    for it in r.iterations:
        g = it.gate
        nums = (
            f" diff {g.diff:+.4f} [{g.low:+.4f}, {g.high:+.4f}] n={g.n}"
            if g and g.diff is not None
            else ""
        )
        lines.append(f"- {it.n}: {it.status} {it.version or ''}{nums} {it.detail}".rstrip())
        lines += [f"  - diagnosis: {d}" for d in it.diagnosis]
    lines += ["", "## Next steps for the owner", ""]
    if r.accepted_version and r.test_gate is not None and r.test_gate.accepted:
        lines += [
            f"1. Review `src/arena/llm/prompts/agent_system_{r.accepted_version}.md` (the only change).",
            "2. To trial it live, add a flag-off experimental forecaster that uses it, pre-register it, and stage it (SPEC 17 L1).",
        ]
    else:
        lines += [
            "1. Nothing to merge into the agent. Read the card; a negative result stands as published."
        ]
    lines.append("")
    return "\n".join(lines)


def make_evaluator(
    client: Any,
    clock: Any,
    goldens: dict[str, tuple[str, str]],
    *,
    max_output_tokens: int = 400,
    tokens_per_question: int = 12_000,
    spend: Any = None,
) -> Evaluator:
    """The real evaluator: `arena.evals.run.run` for the plain `agent` variant, with the prompt
    version of the candidate (None: the current agent). `goldens` maps a split to (name, sha256).
    The per-run token cap is `tokens_per_question` times the questions, so one run cannot run away.
    `spend` (a `SpendController`, T504) adds a hard USD cap inside every run, shared across the round."""
    from arena.evals.run import AGENT_REQUESTS_PER_QUESTION, EvalCaps, run

    def evaluate(split: str, items: Sequence[GoldenItem], version: str | None) -> EvalOutput:
        sink: dict[str, dict[str, Any]] = {}
        name, sha = goldens[split]
        res = run(
            items,
            {"agent": client},
            clock,
            golden=name,
            golden_sha256=sha,
            caps=EvalCaps(
                max_requests=max(1, len(items) * AGENT_REQUESTS_PER_QUESTION),
                max_tokens=max(1, len(items) * tokens_per_question),
                max_output_tokens=max_output_tokens,
            ),
            agent_prompts={"agent_system": version} if version else None,
            trace_sink=sink,
            spend=spend,
        )
        m = res["metrics"]["agent"]
        return EvalOutput(
            res["rows"], sink.get("agent", {}), m, res["versions"]["agent"], m["cost_usd"] or 0.0
        )

    return evaluate


def llm_reviewer(client: Any, *, max_tokens: int = 3000) -> Reviewer:
    """A reviewer over any `LLMClient`: one call, cost from the price table (0 if unknown/local)."""
    from arena.llm.client import UserText
    from arena.llm.pricing import price_for

    def review(system: str, user: str) -> tuple[str, float]:
        resp = client.complete(system, [UserText(user)], max_tokens=max_tokens, tools=())
        price = price_for(client.provider, resp.model) or (0.0, 0.0)
        u = resp.usage
        return resp.text, (u.input_tokens * price[0] + u.output_tokens * price[1]) / 1e6

    return review
