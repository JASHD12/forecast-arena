"""Result of one `arena lab serve-bench` run (T478, T487): cells, hardware and repeat agreement.

Evaluation only (SPEC 17): it records what one engine measured on the golden questions and the
machine it ran on. Nothing is estimated for an engine that did not run (I5); a run that could not
start is recorded by `not_runnable`.
"""

from __future__ import annotations

import os
import platform
import shutil
import subprocess
from collections.abc import Mapping, Sequence
from typing import Any

AGREE_TOL = 0.02  # H-LR2: two repeats agree when |p1 - p2| <= this


def meminfo_gb(text: str | None = None) -> float | None:
    """Total RAM in GB from /proc/meminfo text (or the file), None where it does not exist."""
    if text is None:
        try:
            with open("/proc/meminfo", encoding="utf-8") as fh:  # noqa: PTH123
                text = fh.read()
        except OSError:
            return None
    for line in text.splitlines():
        if line.startswith("MemTotal:"):
            return round(int(line.split()[1]) / 1024 / 1024, 2)
    return None


def gpu_info() -> list[dict[str, Any]]:
    """GPU name and memory from `nvidia-smi`, [] when there is none."""
    exe = shutil.which("nvidia-smi")
    if not exe:
        return []
    out = subprocess.run(  # noqa: S603
        [exe, "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"],
        capture_output=True,
        text=True,
        check=False,
    )
    rows = []
    for line in out.stdout.splitlines():
        name, _, mem = line.partition(",")
        if mem.strip().isdigit():
            rows.append({"name": name.strip(), "vram_gb": round(int(mem) / 1024, 2)})
    return rows


def hardware() -> dict[str, Any]:
    """The machine, as measured (never assumed)."""
    return {
        "ram_gb": meminfo_gb(),
        "cpus": os.cpu_count(),
        "gpus": gpu_info(),
        "platform": platform.platform(),
    }


def agreement(runs: Sequence[Mapping[str, float]], tol: float = AGREE_TOL) -> dict[str, Any]:
    """Share of questions where the first two repeats differ by at most `tol`."""
    if len(runs) < 2:
        return {"repeats": len(runs), "compared": 0, "agree": None, "max_abs_diff": None}
    a, b = runs[0], runs[1]
    both = sorted(set(a) & set(b))
    diffs = [abs(a[q] - b[q]) for q in both]
    return {
        "repeats": len(runs),
        "compared": len(both),
        "agree": (sum(d <= tol for d in diffs) / len(diffs)) if diffs else None,
        "max_abs_diff": max(diffs) if diffs else None,
        "tolerance": tol,
    }


def build(  # noqa: PLR0913
    *,
    backend: str,
    model: str,
    cells: Mapping[int, Mapping[str, Any]],
    startup_seconds: float | None,
    golden: str,
    golden_sha256: str,
    repeats: Sequence[Mapping[str, float]],
    n: int,
    options: Mapping[str, str],
    hw: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """The JSON result of one engine run."""
    c1 = cells.get(1) or next(iter(cells.values()), {})
    answered = c1.get("answered")
    return {
        "kind": "serve-bench",
        "label": "measurement on the stated hardware; not a live forecast",
        "status": "ran",
        "backend": backend,
        "model": model,
        "options": dict(options),
        "golden": golden,
        "golden_sha256": golden_sha256,
        "n": n,
        "cells": {str(k): dict(v) for k, v in cells.items()},
        "cold_start_s": None if startup_seconds is None else round(startup_seconds, 1),
        "parse_rate": (answered / n) if isinstance(answered, int) and n else None,
        "agreement": agreement(repeats),
        "hardware": dict(hw) if hw is not None else hardware(),
    }


def not_runnable(backend: str, model: str, reason: str, hw: Mapping[str, Any]) -> dict[str, Any]:
    """The recorded outcome of an engine that could not run here (nothing estimated, I5)."""
    return {
        "kind": "serve-bench",
        "status": "not_runnable",
        "backend": backend,
        "model": model,
        "reason": reason,
        "hardware": dict(hw),
    }
