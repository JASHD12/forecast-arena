"""Run prompt variants over the golden set and compute evaluation metrics (T124).

Variants are the LLM forecasters with their versioned prompts (`llm_plain` and
`llm_context`, plus `llm_local` when the local model is available): the same model, A/B
over the information and prompt each one gets. Every call goes through a `BudgetGuard`
with the eval's own caps and a `TracingLLM`, so tokens, repairs and errors are measured
from the same spans as in the live system.

Metrics per variant: answered share, Brier and log score, expected calibration error,
skill against the golden `base_rate`, JSON validity (first answer usable without a
repair), repair rate, skips by reason, tokens and estimated cost; plus paired Brier
differences between variants with a day-block interval.
"""

from __future__ import annotations

import random
from collections import Counter
from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from arena.agent.forecaster import AgentForecaster
from arena.clock import Clock
from arena.evals.golden import GoldenItem
from arena.forecasters.llm import LLMContext, LLMForecaster, LLMLocal, LLMPlain
from arena.forecasters.selfconsistency import SelfConsistency
from arena.forecasters.vision import LLMVision, LLMVisionOnly
from arena.llm.budget import BudgetGuard, Caps, GuardedLLM
from arena.llm.client import LLMClient, Usage
from arena.llm.spend import SpendController, SpendLLM
from arena.llm.tracing import Tracer, TracingLLM, scope
from arena.models import Forecast, Question, Skip
from arena.scoring.core import brier, brier_skill, log_score
from arena.scoring.stats import expected_calibration_error, paired_brier_difference
from arena.site.llm_obs import CACHE_READ_MULT, CACHE_WRITE_MULT, price_for

KIND = "evaluation"
VARIANTS: dict[str, type[LLMForecaster]] = {
    "llm_plain": LLMPlain,
    "llm_context": LLMContext,
    "llm_local": LLMLocal,
    "llm_context_sc5": SelfConsistency,  # T298: five samples averaged (5x the tokens)
    "llm_vision": LLMVision,  # T412: llm_context plus a chart of the as-of data
    "llm_vision_only": LLMVisionOnly,  # T412: the chart alone, no numbers (evaluation arm only)
}


#: Tool-using variant: the live agent's prompt and loop with the tools a replay can honour
#: (series from the stored as-of context, and the golden base rate). There is no news or
#: Wikipedia backend (a replay of a past day would need as-of snapshots of both), no ML peer
#: and no retriever, so a tool call to those is recorded as an error, and the result is labelled.
AGENT_VARIANT = "agent"
#: Experimental agent variants (T344): same loop and limits, different prompt and tools. The
#: analyst needs the replayed `ml` probabilities (`evals/golden/ml-probs-power.json`).
AGENT_VARIANTS = (
    "agent",
    "agent_quant",
    "agent_analyst",
    "agent_skills",
    "agent_committee",
    "agent_vision",
    "agent_memory",
)
AGENT_REQUESTS_PER_QUESTION = 6  # up to 4 tool turns, the final answer and one repair
#: The committee (T365): scout, two chair calls, skeptic, and one repair attempt each for the
#: chair's answers and the skeptic's critique.
COMMITTEE_REQUESTS_PER_QUESTION = 7


class GoldenBaseRate:
    """A peer that answers with each golden item's own base rate (replayed history only)."""

    forecaster_id = "base_rate"

    def __init__(self, items: Sequence[GoldenItem]) -> None:
        self.by_question = {it.question.question_id: it.base_rate for it in items}

    def version(self) -> str:
        """Fixed."""
        return "golden"

    def forecast(self, q: Question, ctx: dict[str, Any], asof: Any) -> Forecast | Skip:
        """The golden base rate of the question, or a skip when it has none."""
        p = self.by_question.get(q.question_id)
        if p is None:
            return Skip(
                question_id=q.question_id, forecaster_id=self.forecaster_id,
                reason_code="model_missing", detail="no golden base rate", created_at=asof,
            )  # fmt: skip
        return Forecast(
            forecast_id=f"{q.question_id}::base_rate", question_id=q.question_id,
            forecaster_id=self.forecaster_id, forecaster_version="golden", probability=p,
            created_at=asof,
        )  # fmt: skip


class ReplayML:
    """A peer that answers with replayed `ml` probabilities from a stored backtest (not live)."""

    forecaster_id = "ml"

    def __init__(self, probabilities: Mapping[str, float]) -> None:
        self.by_question = dict(probabilities)

    def version(self) -> str:
        """Fixed."""
        return "replay"

    def forecast(self, q: Question, ctx: dict[str, Any], asof: Any) -> Forecast | Skip:
        """The replayed probability of the question, or a skip when it has none (never a guess)."""
        p = self.by_question.get(q.question_id)
        if p is None:
            return Skip(
                question_id=q.question_id, forecaster_id=self.forecaster_id,
                reason_code="model_missing", detail="no replayed ml probability", created_at=asof,
            )  # fmt: skip
        return Forecast(
            forecast_id=f"{q.question_id}::ml", question_id=q.question_id,
            forecaster_id=self.forecaster_id, forecaster_version="replay", probability=p,
            created_at=asof,
        )  # fmt: skip


@dataclass(frozen=True)
class EvalCaps:
    """Hard caps for one eval run (separate from the live daily caps)."""

    max_requests: int = 80
    max_tokens: int = 60_000
    max_output_tokens: int = 400


def _valid_first_try(mine: list[dict[str, Any]], repaired: set[str]) -> float | None:
    """Share of answers that parsed on the first attempt, over the calls that produced an
    answer at all. Provider errors and budget stops say nothing about JSON validity, so
    they are left out (a run where every call failed shows None, not 100%)."""
    answered = [r for r in mine if r["skip"] not in ("error", "budget_exhausted")]
    if not answered:
        return None
    ok = [r for r in answered if r["question_id"] not in repaired and r["skip"] != "parse_failure"]
    return len(ok) / len(answered)


def sample(items: Sequence[GoldenItem], limit: int | None, seed: int = 0) -> list[GoldenItem]:
    """A seeded sample stratified by template, or every item when `limit` is None."""
    if limit is None or limit >= len(items):
        return list(items)
    by_t: dict[str, list[GoldenItem]] = {}
    for it in sorted(items, key=lambda i: i.question.question_id):
        by_t.setdefault(it.question.template, []).append(it)
    rng = random.Random(seed)
    for lst in by_t.values():
        rng.shuffle(lst)
    out: list[GoldenItem] = []
    while len(out) < limit:
        for t in sorted(by_t):
            if by_t[t] and len(out) < limit:
                out.append(by_t[t].pop())
    return sorted(out, key=lambda i: i.question.question_id)


def sample_per_topic(
    items: Sequence[GoldenItem],
    per_topic: int,
    seed: int = 0,
    *,
    only: Collection[str] | None = None,
) -> list[GoldenItem]:
    """`per_topic` questions of every topic, seeded and spread round-robin across batch days.

    `only` restricts the pool to those question ids (for example the questions that have a live
    `ml` forecast). A topic with fewer questions than `per_topic` contributes all of them.
    """
    pool = [i for i in items if only is None or i.question.question_id in only]
    rng = random.Random(seed)
    out: list[GoldenItem] = []
    for topic in sorted({topic_of(i.question.question_id) for i in pool}):
        by_day: dict[Any, list[GoldenItem]] = {}
        for it in sorted(pool, key=lambda i: i.question.question_id):
            if topic_of(it.question.question_id) == topic:
                by_day.setdefault(it.question.batch_date, []).append(it)
        for lst in by_day.values():
            rng.shuffle(lst)
        taken: list[GoldenItem] = []
        while len(taken) < per_topic and any(by_day.values()):
            for day in sorted(by_day):
                if by_day[day] and len(taken) < per_topic:
                    taken.append(by_day[day].pop())
        out.extend(taken)
    return sorted(out, key=lambda i: i.question.question_id)


def run(
    items: Sequence[GoldenItem],
    clients: Mapping[str, LLMClient],
    clock: Clock,
    *,
    golden: str,
    golden_sha256: str,
    caps: EvalCaps | None = None,
    now_id: Callable[[], str] | None = None,
    ml_probs: Mapping[str, float] | None = None,
    history: Sequence[GoldenItem] = (),
    agent_prompts: Mapping[str, str] | None = None,
    trace_sink: dict[str, dict[str, Any]] | None = None,
    spend: SpendController | None = None,
) -> dict[str, Any]:
    """Evaluate every variant in `clients` on `items`; returns the JSON-ready result.

    `history` is for `agent_memory` only: golden items outside the sample, whose outcomes the
    memory may recall once they have resolved (before the forecast time of each question).
    `agent_prompts` (prompt file name to version, for example `{"agent_system": "v10"}`) runs the
    plain `agent` variant with those prompt files instead of its own, in a subclass: the live
    class is never changed and the forecaster version string shows the new files (I8).
    `trace_sink` receives each agent variant's compact traces, by variant and question id.
    `spend` (T504) adds a hard USD cap: each call reserves its worst-case cost first and is
    refused (a `budget_exhausted` skip) when it would pass the cap; None changes nothing.
    """
    caps = caps or EvalCaps()
    guard = BudgetGuard(
        Caps(caps.max_requests, caps.max_tokens, caps.max_output_tokens, 0), Usage()
    )
    tracer = Tracer()
    rows: list[dict[str, Any]] = []
    versions: dict[str, str] = {}
    for name, client in clients.items():
        guarded: LLMClient = GuardedLLM(client, guard)
        if spend is not None:
            guarded = SpendLLM(
                guarded,
                spend,
                out_cap=caps.max_output_tokens,
                attempts=int(getattr(client, "max_attempts", 1)),
            )
        traced = TracingLLM(guarded, tracer, clock)
        f: Any
        if name in AGENT_VARIANTS:
            from arena.agent.quant import AgentAnalyst, AgentQuant, AgentSkills
            from arena.agent.vision import AgentVision

            peers: dict[str, Any] = {"base_rate": GoldenBaseRate(items)}
            if ml_probs is not None:
                peers["ml"] = ReplayML(ml_probs)
            cls = {
                "agent": AgentForecaster,
                "agent_quant": AgentQuant,
                "agent_analyst": AgentAnalyst,
                "agent_skills": AgentSkills,
                "agent_vision": AgentVision,
            }
            if name == "agent_committee":
                # The committee never sees `ml`. The replay has no news backend and no retriever, so
                # its news-scout answers "no evidence available" and the historian gives the base
                # rate only (stated in lab/prereg/agent-committee.md and on the card).
                from arena.agent.committee import AgentCommittee

                f = AgentCommittee(traced, peers={"base_rate": peers["base_rate"]})
            elif name == "agent_memory":
                # Walk-forward (lab/prereg/agent-memory-r1.md): the memory starts with the
                # outcomes of the golden questions outside the sample and gains each item of the
                # sample, with the arm's own answer, as it is scored. Recall only returns
                # cases whose answer arrived before the forecast time of the question asked.
                from arena.agent.memory import AgentMemory

                f = AgentMemory(traced, peers=peers, memory=memory_from_history(history))
            else:
                kind: type[AgentForecaster] = cls[name]
                if name == AGENT_VARIANT and agent_prompts:
                    kind = type(
                        "AgentPrompted",
                        (AgentForecaster,),
                        {"prompt_versions": {**AgentForecaster.prompt_versions, **agent_prompts}},
                    )
                f = kind(traced, peers=peers)
        else:
            f = VARIANTS[name](traced)
        f.max_output_tokens = caps.max_output_tokens
        versions[name] = f.version()
        order = (
            sorted(items, key=lambda i: (i.asof, i.question.question_id))
            if name == "agent_memory"
            else items
        )
        for it in order:
            with scope(name, it.question.question_id, f.prompt_version):
                r = f.forecast(it.question, it.context, it.asof)
            qid = it.question.question_id
            if name == "agent_memory":
                f.memory.add(case_of(it, r.probability if isinstance(r, Forecast) else None))
            if trace_sink is not None and qid in getattr(f, "traces", {}):
                trace_sink.setdefault(name, {})[qid] = f.traces[qid]
            loaded = skills_loaded(getattr(f, "traces", {}).get(qid))
            rows.append(
                {
                    "variant": name,
                    "question_id": it.question.question_id,
                    "day": it.question.batch_date.isoformat(),
                    "outcome": it.outcome,
                    "probability": r.probability if isinstance(r, Forecast) else None,
                    "skip": None if isinstance(r, Forecast) else r.reason_code,
                    # why a call failed (provider error text), so a result file names its cause
                    "detail": None if isinstance(r, Forecast) else str(r.detail)[:300],
                    # names only, no tool text: which skills the model loaded (H-S3, T400)
                    **(
                        {"skills_loaded": loaded}
                        if "load_skill" in {t.name for t in getattr(f, "tools", ())}
                        else {}
                    ),
                    # T420: how many times the model recalled its memory (H-M3 attribution rule)
                    **(
                        {"recalls": memory_recalls(getattr(f, "traces", {}).get(qid))}
                        if "recall_memory" in {t.name for t in getattr(f, "tools", ())}
                        else {}
                    ),
                    # T414: how many charts the model asked for (H-V attribution rule)
                    **(
                        {"charts": charts_requested(getattr(f, "traces", {}).get(qid))}
                        if "get_chart" in {t.name for t in getattr(f, "tools", ())}
                        else {}
                    ),
                }
            )
    started = clock.now()
    return {
        "kind": KIND,
        "run_id": now_id() if now_id else f"eval-{started:%Y%m%dT%H%M%S}",
        "created_at": started.isoformat(),
        "golden": golden,
        "golden_sha256": golden_sha256,
        "n_items": len(items),
        "caps": {"max_requests": caps.max_requests, "max_tokens": caps.max_tokens},
        "versions": versions,
        "metrics": metrics(rows, items, tracer),
        "paired": paired(rows, list(clients)),
        "paired_by_topic": paired_by_topic(rows, list(clients)),
        "rows": rows,
    }


def case_of(it: GoldenItem, probability: float | None) -> Any:
    """The memory case of a scored golden item: its answer arrives at `resolve_after`."""
    from arena.memory.store import Case

    q = it.question
    return Case(
        q.question_id, q.domain, q.template, q.text, q.resolve_after, it.outcome, probability
    )


def memory_from_history(history: Sequence[GoldenItem]) -> Any:
    """A memory holding the outcomes (no own answers) of golden items outside the sample."""
    from arena.memory.store import TrackRecordMemory

    return TrackRecordMemory(case_of(i, None) for i in history)


def skills_loaded(trace: Mapping[str, Any] | None) -> list[str]:
    """The skill names a question's agent loaded (from its compact trace; names only)."""
    calls = (trace or {}).get("tool_calls", [])
    return [str(c["args"]["name"]) for c in calls if c.get("tool") == "load_skill" and c.get("ok")]


def memory_recalls(trace: Mapping[str, Any] | None) -> int:
    """How many `recall_memory` calls of a question's agent succeeded (from its compact trace)."""
    calls = (trace or {}).get("tool_calls", [])
    return sum(1 for c in calls if c.get("tool") == "recall_memory" and c.get("ok"))


def charts_requested(trace: Mapping[str, Any] | None) -> int:
    """How many `get_chart` calls of a question's agent succeeded (from its compact trace)."""
    calls = (trace or {}).get("tool_calls", [])
    return sum(1 for c in calls if c.get("tool") == "get_chart" and c.get("ok"))


def topic_of(question_id: str) -> str:
    """The topic of a question: the first part of its id (`power-...`, `weather-...`)."""
    return question_id.split("-")[0]


def _by_topic(
    mine: Sequence[dict[str, Any]], base: Mapping[str, float | None]
) -> dict[str, dict[str, Any]]:
    """Per topic: questions, answers, Brier, and the base rate's Brier on the same answers."""
    out: dict[str, dict[str, Any]] = {}
    for topic in sorted({topic_of(r["question_id"]) for r in mine}):
        rs = [r for r in mine if topic_of(r["question_id"]) == topic]
        ok = [r for r in rs if r["probability"] is not None]
        ref: list[tuple[dict[str, Any], float]] = []
        for r in ok:
            b0 = base.get(r["question_id"])
            if b0 is not None:
                ref.append((r, b0))
        out[topic] = {
            "n": len(rs),
            "answered": len(ok),
            "brier": brier([r["probability"] for r in ok], [r["outcome"] for r in ok])
            if ok
            else None,
            "base_rate_brier_same_items": brier([x for _, x in ref], [r["outcome"] for r, _ in ref])
            if ref
            else None,
        }
    return out


def metrics(
    rows: Sequence[dict[str, Any]], items: Sequence[GoldenItem], tracer: Tracer
) -> dict[str, dict[str, Any]]:
    """Per variant (and the golden base rate as a reference)."""
    base = {it.question.question_id: it.base_rate for it in items}
    out: dict[str, dict[str, Any]] = {}
    for name in sorted({r["variant"] for r in rows}):
        mine = [r for r in rows if r["variant"] == name]
        ok = [r for r in mine if r["probability"] is not None]
        ps, ys = [r["probability"] for r in ok], [r["outcome"] for r in ok]
        spans = [s for s in tracer.spans if s.forecaster_id == name]
        repaired = {s.question_id for s in spans if s.repair}
        ref: list[tuple[dict[str, Any], float]] = []
        for r in ok:
            br = base.get(r["question_id"])
            if br is not None:
                ref.append((r, br))
        b = brier(ps, ys) if ok else None
        b0 = brier([x for _, x in ref], [r["outcome"] for r, _ in ref]) if ref else None
        inp = sum(s.input_tokens for s in spans)
        outp = sum(s.output_tokens for s in spans)
        cr = sum(s.cache_read_tokens for s in spans)
        cw = sum(s.cache_write_tokens for s in spans)
        price = price_for(spans[0].provider, spans[0].model) if spans else None
        billed_in = inp + CACHE_READ_MULT * cr + CACHE_WRITE_MULT * cw
        out[name] = {
            "n": len(mine),
            "answered": len(ok),
            "brier": b,
            "log_score": log_score(ps, ys) if ok else None,
            "ece": expected_calibration_error(ps, ys) if len(ok) >= 10 else None,
            "base_rate_brier_same_items": b0,
            "skill_vs_base_rate": brier_skill(b, b0) if b is not None and b0 else None,
            "json_valid_first_try": _valid_first_try(mine, repaired),
            "repair_rate": len(repaired) / len(mine) if mine else None,
            "skips": dict(Counter(r["skip"] for r in mine if r["skip"])),
            "calls": len(spans),
            "stop_reasons": dict(
                Counter(s.stop_reason or ("error" if s.error else "") for s in spans)
            ),
            "input_tokens": inp,
            "output_tokens": outp,
            "cache_read_tokens": cr,
            "cache_write_tokens": cw,
            "cost_usd": None if price is None else (billed_in * price[0] + outp * price[1]) / 1e6,
            "cost_usd_per_answered": None
            if price is None or not ok
            else (billed_in * price[0] + outp * price[1]) / 1e6 / len(ok),
            "model": spans[0].model if spans else None,
            "by_topic": _by_topic(mine, base),
        }
    return out


def paired_by_topic(rows: Sequence[dict[str, Any]], names: Sequence[str]) -> list[dict[str, Any]]:
    """`paired`, separately for each topic present (only when there is more than one topic)."""
    topics = sorted({topic_of(r["question_id"]) for r in rows})
    if len(topics) < 2:
        return []
    out = []
    for topic in topics:
        sub = [r for r in rows if topic_of(r["question_id"]) == topic]
        out += [{**p, "topic": topic} for p in paired(sub, names)]
    return out


def paired(rows: Sequence[dict[str, Any]], names: Sequence[str]) -> list[dict[str, Any]]:
    """Brier(a) - Brier(b) on the questions both answered, with a day-block interval."""
    by = {(r["variant"], r["question_id"]): r for r in rows if r["probability"] is not None}
    out = []
    for i, a in enumerate(names):
        for b in names[i + 1 :]:
            qids = sorted({q for v, q in by if v == a} & {q for v, q in by if v == b})
            if len(qids) < 2:
                continue
            iv = paired_brier_difference(
                [by[(a, q)]["day"] for q in qids],
                [by[(a, q)]["probability"] for q in qids],
                [by[(b, q)]["probability"] for q in qids],
                [by[(a, q)]["outcome"] for q in qids],
            )
            out.append(
                {
                    "a": a,
                    "b": b,
                    "n": len(qids),
                    "diff": iv.estimate,
                    "lo": iv.low,
                    "hi": iv.high,
                    "days": iv.days,
                }
            )
    return out
