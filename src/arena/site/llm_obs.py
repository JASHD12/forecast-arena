"""LLM observability (T123): spans from `agent_traces/`, usage, latency and estimated cost.

Cost is an *estimate*: tokens recorded in the spans times a dated list price. It is not an
invoice. Output tokens include thinking tokens (the provider bills them as output). The
local model (`llama_cpp`) costs nothing per call.
"""

from __future__ import annotations

import json
import math
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from typing import Any

from arena.ledger import Ledger, layout

#: model id prefix -> (input USD per 1M tokens, output USD per 1M tokens), for prompts up
#: to 100K tokens (ours are far smaller). Source and date are shown with every figure.
PRICES: dict[str, tuple[float, float]] = {
    "claude-haiku-5-5": (0.10, 0.50),
    "claude-sonnet-5-5": (2.00, 10.00),  # second judge model (T328); docs/SOURCES.md
    # Amazon Ergo-1.0 on Bedrock, on-demand (Bedrock model card, read 2026-12-03; docs/SOURCES.md).
    # Cache reads cost 0.03 of the input price there; the shared 0.1 multiplier over-counts (safe).
    "global.amazon.ergo-1.0": (1.00, 3.00),
    "us.amazon.ergo-1.0": (1.10, 3.30),
    # Claude Haiku 5.5 on Bedrock through the EU geo profile (T465b). ASSUMPTION: the Anthropic
    # list price; a geo profile can carry a surcharge and the Bedrock price page was not read, so
    # the cost shown is a lower bound until the AWS bill is compared (docs/SOURCES.md).
    "eu.anthropic.claude-haiku-5-5": (0.10, 0.50),
    # T564: open-weights arm through Hugging Face Inference Providers, one pinned provider each
    # (`GET https://router.huggingface.co/v1/models`, read 2026-12-16; provider prices without
    # markup; docs/SOURCES.md). Evaluation only, never a live forecaster.
    "deepseek-ai/DeepSeek-V4.1-Flash:relace": (0.15, 0.20),
    "Qwen/Qwen3-235B-A22B-Instruct-2507:deepinfra": (0.09, 0.55),
    "zai-org/GLM-4.7-Flash:cloudflare": (0.0605, 0.40),
}
PRICE_SOURCE = "Anthropic list prices for Claude Haiku 5.5 as of 2026-11-03 (docs/SOURCES.md)"
#: T190: prompt-cache reads and 5-minute cache writes, as multiples of the input price
#: (Claude Haiku 5.5; docs/SOURCES.md).
CACHE_READ_MULT, CACHE_WRITE_MULT = 0.1, 1.25
FREE_PROVIDERS = frozenset({"llama_cpp"})


def price_for(provider: str, model: str) -> tuple[float, float] | None:
    """(input, output) USD per 1M tokens, (0, 0) for local models, None if unknown."""
    if provider in FREE_PROVIDERS:
        return (0.0, 0.0)
    for prefix, p in PRICES.items():
        if model.startswith(prefix):
            return p
    return None


def load_spans(ledger: Ledger) -> list[dict[str, Any]]:
    """Every span in the ledger, with its batch day added."""
    out: list[dict[str, Any]] = []
    for rel in ledger.list_files("agent_traces"):
        day = layout.day_of(rel)
        for line in ledger.read_bytes(rel).decode("utf-8").splitlines():
            if not line.strip():
                continue
            for s in json.loads(line).get("spans", []):
                out.append({**s, "day": day})
    return out


def traces_by_question(ledger: Ledger) -> dict[str, list[dict[str, Any]]]:
    """Trace lines (tool calls, outcome, spans) per question id, sorted by forecaster."""
    out: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for rel in ledger.list_files("agent_traces"):
        for line in ledger.read_bytes(rel).decode("utf-8").splitlines():
            if line.strip():
                t = json.loads(line)
                out[str(t.get("question_id", ""))].append(t)
    return {k: sorted(v, key=lambda t: str(t.get("forecaster_id"))) for k, v in out.items()}


def _pct(xs: list[float], q: float) -> float | None:
    if not xs:
        return None
    s = sorted(xs)
    return s[min(len(s) - 1, max(0, math.ceil(q * len(s)) - 1))]


@dataclass(frozen=True)
class UsageRow:
    """Calls of one forecaster on one day."""

    day: date | None
    forecaster_id: str
    model: str
    calls: int
    errors: int
    repairs: int
    input_tokens: int
    output_tokens: int
    p50_ms: float | None
    p95_ms: float | None
    cost_usd: float | None
    cache_read_tokens: int = 0
    cache_write_tokens: int = 0


def usage_rows(spans: list[dict[str, Any]]) -> list[UsageRow]:
    """One row per (day, forecaster, model), newest day first."""
    groups: dict[tuple[Any, str, str, str], list[dict[str, Any]]] = defaultdict(list)
    for s in spans:
        key = (s.get("day"), s["forecaster_id"], s.get("provider", ""), s.get("model", ""))
        groups[key].append(s)
    rows = []
    for (day, fid, provider, model), ss in groups.items():
        inp = sum(int(s.get("input_tokens", 0)) for s in ss)
        outp = sum(int(s.get("output_tokens", 0)) for s in ss)
        cr = sum(int(s.get("cache_read_tokens", 0)) for s in ss)
        cw = sum(int(s.get("cache_write_tokens", 0)) for s in ss)
        price = price_for(provider, model)
        cost = None
        if price is not None:
            billed_in = inp + CACHE_READ_MULT * cr + CACHE_WRITE_MULT * cw
            cost = (billed_in * price[0] + outp * price[1]) / 1e6
        ms = [float(s["duration_ms"]) for s in ss if s.get("error") is None]
        rows.append(
            UsageRow(
                day,
                fid,
                model,
                len(ss),
                sum(1 for s in ss if s.get("error")),
                sum(1 for s in ss if s.get("repair")),
                inp,
                outp,
                _pct(ms, 0.5),
                _pct(ms, 0.95),
                cost,
                cache_read_tokens=cr,
                cache_write_tokens=cw,
            )
        )
    return sorted(rows, key=lambda r: (str(r.day), r.forecaster_id), reverse=True)


def totals(rows: list[UsageRow]) -> dict[str, Any]:
    """Totals over all rows (cost only over rows with a known price)."""
    known = [r.cost_usd for r in rows if r.cost_usd is not None]
    return {
        "calls": sum(r.calls for r in rows),
        "input_tokens": sum(r.input_tokens for r in rows),
        "output_tokens": sum(r.output_tokens for r in rows),
        "cache_read_tokens": sum(r.cache_read_tokens for r in rows),
        "cache_write_tokens": sum(r.cache_write_tokens for r in rows),
        "cost_usd": sum(known) if known else None,
        "unpriced": sum(1 for r in rows if r.cost_usd is None),
    }


@dataclass(frozen=True)
class ToolUseRow:
    """How the answers of one forecaster on one topic used tools (from the stored traces)."""

    forecaster_id: str
    topic: str
    answers: int
    without_tools: int
    tool_calls: int
    by_tool: tuple[tuple[str, int], ...]

    @property
    def mean_calls(self) -> float:
        """Tool calls per answer."""
        return self.tool_calls / self.answers if self.answers else 0.0


def tool_use_rows(traces: Iterable[dict[str, Any]]) -> list[ToolUseRow]:
    """Tool calls per answer, per forecaster and topic: only traces whose forecast was written.

    A forecaster without tools (`llm_context`) shows as zero calls: that is the control. The
    topic is the first part of the question id. No behaviour changes; this keeps the finding that
    the agent seldom uses its tools visible (T380).
    """
    answers: dict[tuple[str, str], int] = defaultdict(int)
    bare: dict[tuple[str, str], int] = defaultdict(int)
    calls: dict[tuple[str, str], int] = defaultdict(int)
    tools: dict[tuple[str, str], dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for t in traces:
        if t.get("outcome") != "forecast":
            continue
        key = (str(t.get("forecaster_id", "")), str(t.get("question_id", "")).split("-")[0])
        used = [str(c.get("tool", "?")) for c in t.get("tool_calls") or []]
        answers[key] += 1
        calls[key] += len(used)
        bare[key] += 0 if used else 1
        for name in used:
            tools[key][name] += 1
    return sorted(
        (
            ToolUseRow(
                fid,
                topic,
                n,
                bare[(fid, topic)],
                calls[(fid, topic)],
                tuple(sorted(tools[(fid, topic)].items(), key=lambda kv: (-kv[1], kv[0]))),
            )
            for (fid, topic), n in answers.items()
        ),
        key=lambda r: (r.forecaster_id, r.topic),
    )
