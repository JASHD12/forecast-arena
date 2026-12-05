"""Result of one serverless-LLM benchmark (T495; lab/prereg/serverless-llm-r1.md).

Evaluation only (SPEC 17): the pinned open model answers the golden questions inside an AWS Lambda
container; the file records latency, cold start, parse rate, descriptive Brier and the cost computed
from the billed duration. Nothing is estimated for a run that did not happen (I5): a function that
could not run is recorded with `serve_bench.not_runnable`.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

#: US$ per GB-second, x86, us-east-1, from the Lambda pricing page read on 2026-12-04
#: (docs/SOURCES.md). The Arm Event-function rate did not render on that page, so the cost below
#: is an upper bound: Arm functions are priced lower.
PRICE_GB_S_X86 = 0.0000166667
#: US$ per request, same page and date.
PRICE_PER_REQUEST = 0.20 / 1_000_000


def cost(
    reports: Sequence[Mapping[str, float]], gb_s_price: float = PRICE_GB_S_X86
) -> dict[str, Any]:
    """Billed GB-seconds, upper-bound cost and cost per 1,000 answers from REPORT lines."""
    billed = [r for r in reports if "billed_ms" in r and "memory_mb" in r]
    gb_s = sum(r["billed_ms"] / 1000 * r["memory_mb"] / 1024 for r in billed)
    usd = gb_s * gb_s_price + len(billed) * PRICE_PER_REQUEST
    n = len(billed)
    return {
        "invocations": n,
        "billed_gb_s": round(gb_s, 3),
        "usd_upper_bound": round(usd, 6),
        "usd_per_1000_answers": round(usd / n * 1000, 4) if n else None,
        "price_basis": "x86 GB-second and request price: an upper bound for arm64 (SOURCES.md)",
        "free_tier_ignored": True,
    }


def cold_starts(reports: Sequence[Mapping[str, float]]) -> dict[str, Any]:
    """Cold starts seen: Lambda's own Init Duration plus the model load measured by the handler."""
    init = [r["init_ms"] / 1000 for r in reports if r.get("init_ms")]
    load = [r["load_s"] for r in reports if r.get("load_s")]
    return {
        "cold_invocations": len(init),
        "init_s": round(max(init), 2) if init else None,
        "model_load_s": round(max(load), 2) if load else None,
    }


def not_runnable(function: str, model: str, reason: str) -> dict[str, Any]:
    """The recorded outcome of a function that could not answer (nothing is estimated, I5)."""
    return {
        "kind": "lambda-bench",
        "label": "measurement on the stated Lambda configuration; not a live forecast",
        "status": "not_runnable",
        "function": function,
        "model": model,
        "reason": reason,
    }


def build(
    *,
    function: str,
    model: str,
    memory_mb: int | None,
    cells: Mapping[int, Mapping[str, Any]],
    reports: Sequence[Mapping[str, float]],
    golden: str,
    golden_sha256: str,
    n: int,
) -> dict[str, Any]:
    """The JSON result of one run (same cell shape as `serve-bench`)."""
    c1 = cells.get(1) or {}
    answered = c1.get("answered")
    return {
        "kind": "lambda-bench",
        "label": "measurement on the stated Lambda configuration; not a live forecast",
        "status": "ran",
        "function": function,
        "model": model,
        "memory_mb": memory_mb,
        "architecture": "arm64",
        "golden": golden,
        "golden_sha256": golden_sha256,
        "n": n,
        "cells": {str(k): dict(v) for k, v in cells.items()},
        "parse_rate": (answered / n) if isinstance(answered, int) and n else None,
        "cold_start": cold_starts(reports),
        "cost": cost(reports),
    }
