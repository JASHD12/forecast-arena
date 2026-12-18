# ruff: noqa: E501
"""Serving benchmark of vLLM against llama.cpp on the same questions (T426-T427), pre-registered in `lab/prereg/vllm-serving-r1.md`.

The same `llm_context` prompts and answer contract run through two backends on the same frozen questions: the
live setup (llama.cpp, Q4_K_M GGUF, one question at a time) and a vLLM server (bf16) at several concurrent
requests. Measured: requests and output tokens per second, latency percentiles, the share of answers that
parse, and the Brier score of the answers (descriptive; the two models differ in precision). Evaluation only;
nothing here changes a live forecaster (I4, I8). Every number comes from the stored result file (I5).
"""

from __future__ import annotations

import hashlib
import threading
import time as _time
from collections.abc import Callable, Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from arena.evals.golden import GoldenItem
from arena.lab.results import LabResult
from arena.llm.client import LLMClient, LLMResponse, ToolSpec, Turn
from arena.models import Forecast

PREREG = "lab/prereg/vllm-serving-r1.md"
LEVELS = (1, 4, 16)
SPEEDUP_MIN = 2.0
STARTUP_MAX_S = 120.0
BRIER_MARGIN = 0.01


class CountingClient:
    """Wraps an `LLMClient` and counts the output tokens of every call (thread-safe)."""

    def __init__(self, inner: LLMClient) -> None:
        self.inner = inner
        self.output_tokens = 0
        self._lock = threading.Lock()

    def __getattr__(self, name: str) -> Any:
        return getattr(self.inner, name)

    def complete(
        self, system: str, turns: Sequence[Turn], *, max_tokens: int, tools: Sequence[ToolSpec] = ()
    ) -> LLMResponse:
        """See `LLMClient.complete`."""
        resp = self.inner.complete(system, turns, max_tokens=max_tokens, tools=tools)
        with self._lock:
            self.output_tokens += resp.usage.output_tokens
        return resp


def _pct(values: Sequence[float], p: float) -> float:
    s = sorted(values)
    return s[min(len(s) - 1, round(p * (len(s) - 1)))] if s else 0.0


def measure(
    client: LLMClient,
    items: Sequence[GoldenItem],
    concurrency: int,
    *,
    make_forecaster: Callable[[LLMClient], Any],
    perf: Callable[[], float] = _time.perf_counter,
    probabilities: dict[str, float] | None = None,
) -> dict[str, float | int | None]:
    """Run every item through `llm_context` over `client` with `concurrency` requests in flight."""
    counting = CountingClient(client)
    f = make_forecaster(counting)

    def one(it: GoldenItem) -> tuple[float, Any]:
        t0 = perf()
        r = f.forecast(it.question, it.context, it.asof)
        return perf() - t0, r

    t0 = perf()
    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        results = list(pool.map(one, items))
    wall = max(perf() - t0, 1e-9)
    lat = [lat for lat, _ in results]
    if probabilities is not None:  # question id -> answered probability (repeat agreement, T487)
        for it, (_, r) in zip(items, results, strict=True):
            if isinstance(r, Forecast):
                probabilities[it.question.question_id] = r.probability
    answered = [
        (it, r) for it, (_, r) in zip(items, results, strict=True) if isinstance(r, Forecast)
    ]
    brier = (
        sum((r.probability - it.outcome) ** 2 for it, r in answered) / len(answered)
        if answered
        else None
    )
    return {
        "n": len(items),
        "answered": len(answered),
        "wall_s": round(wall, 3),
        "req_per_s": round(len(items) / wall, 4),
        "out_tokens_per_s": round(counting.output_tokens / wall, 3),
        "p50_s": round(_pct(lat, 0.5), 3),
        "p95_s": round(_pct(lat, 0.95), 3),
        "brier": None if brier is None else round(brier, 4),
    }


def build(
    cells: Mapping[str, Mapping[int, Mapping[str, float | int | None]]],
    *,
    startup_seconds: float | None,
    golden: str,
    golden_sha256: str,
    versions: Mapping[str, str],
    prereg_path: Path = Path(PREREG),
    created_at: datetime | None = None,
) -> LabResult:
    """The `LabResult` from the measured cells (`backend -> concurrency -> metrics`)."""
    metrics: dict[str, dict[str, float | int | str | None]] = {}
    for backend, by_level in cells.items():
        for level, m in sorted(by_level.items()):
            metrics[f"{backend} / c{level}"] = dict(m)
    if startup_seconds is not None:
        metrics["vllm / startup"] = {"seconds": round(startup_seconds, 1)}
    n = max((int(m["n"] or 0) for b in cells.values() for m in b.values()), default=0)
    return LabResult(
        experiment="vllm-serving-r1",
        title="Serving an open model with vLLM against llama.cpp (CPU runner)",
        created_at=(created_at or datetime.now(UTC)).isoformat(),
        why="vLLM is a widely used open-source inference server (continuous batching, an OpenAI-compatible API); "
        "whether it beats the one-question-at-a-time llama.cpp setup on a CPU runner is the test. (vllm-docs)",
        prereg_sha256=hashlib.sha256(prereg_path.read_bytes()).hexdigest(),
        dataset_sha256={f"golden:{golden}": golden_sha256},
        artefacts={"versions": "; ".join(f"{k} {v}" for k, v in versions.items())},
        metrics=metrics,
        paired=[],
        cost_usd=0.0,
        notes=[
            f"{n} frozen questions of `{golden}`, the `llm_context` prompts and answer contract, greedy decoding; llama.cpp one request at a time (as in the live job), vLLM at {', '.join(str(c) for c in LEVELS)} concurrent requests.",
            "Throughput is requests answered per wall-clock second over the whole batch; latency percentiles are per request; the cold start is the time from process start to the first healthy answer of `/health`.",
            "Versions: " + "; ".join(f"{k} `{v}`" for k, v in versions.items()) + ".",
        ],
        limits=[
            "One CPU runner (a few vCPUs, no GPU): absolute numbers are small and not what a GPU server would show; the comparison is of serving strategies on identical hardware.",
            "The models differ in precision (bf16 in vLLM, Q4_K_M in llama.cpp), so Brier scores are descriptive, not a test of accuracy.",
            "llama.cpp is measured sequentially because the live job runs it that way; its own server mode was not tried.",
            "Evaluation only: nothing launches or changes in the live record (I4, I8).",
        ],
        card="docs/lab/vllm-serving-r1.md",
    )


def verdicts(r: LabResult) -> list[dict[str, Any]]:
    """The pre-registered rules applied to the stored numbers."""
    top = max(LEVELS)
    v, ll = r.metrics[f"vllm / c{top}"], r.metrics["llama / c1"]
    ratio = float(v["req_per_s"] or 0) / float(ll["req_per_s"] or 1e-9)
    v1 = r.metrics["vllm / c1"]
    share_v = float(v1["answered"] or 0) / max(1.0, float(v1["n"] or 1))
    share_l = float(ll["answered"] or 0) / max(1.0, float(ll["n"] or 1))
    start = r.metrics["vllm / startup"]["seconds"]
    bv, bl = v1["brier"], ll["brier"]
    out = [
        {
            "rule": "H-S1",
            "passed": ratio >= SPEEDUP_MIN,
            "text": f"vLLM at {top} concurrent requests answers {ratio:.2f} times as many requests per second as llama.cpp one at a time (rule: at least {SPEEDUP_MIN:g}).",
        },
        {
            "rule": "H-S2",
            "passed": share_v >= share_l,
            "text": f"answers that parse and answer: vLLM {100 * share_v:.0f}%, llama.cpp {100 * share_l:.0f}% (rule: vLLM at least as many).",
        },
        {
            "rule": "H-S3",
            "passed": float(start or 1e9) < STARTUP_MAX_S,
            "text": f"cold start {float(start or 0):.0f} s (rule: under {STARTUP_MAX_S:g} s).",
        },
    ]
    if bv is not None and bl is not None:
        out.append(
            {
                "rule": "H-S4",
                "passed": float(bv) - float(bl) <= BRIER_MARGIN,
                "text": f"Brier of the answers: vLLM {float(bv):.4f}, llama.cpp {float(bl):.4f}; the rule allows vLLM to be at most {BRIER_MARGIN:g} worse (descriptive: the models differ in precision).",
            }
        )
    else:
        out.append(
            {
                "rule": "H-S4",
                "passed": False,
                "text": "no Brier score: one backend answered nothing.",
            }
        )
    return out
