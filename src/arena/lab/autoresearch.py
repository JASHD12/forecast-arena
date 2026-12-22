"""Autoresearch-style tuning loop, reproducible and safe (T515).

The pattern is Karpathy's autoresearch (MIT): a fixed evaluator, one editable space, a fixed
budget per experiment, keep or discard against the best so far, a log of every run, and a
simplicity preference. Differences, on purpose:

- the proposer is a seeded search over a declared space, not an agent (S9);
- the budget is a number of training steps, not wall-clock time, so runs reproduce anywhere;
- kept and discarded runs are rows in a log, nothing is committed or reset (S5);
- the number of trials is capped before the run and the best configuration is scored on the
  test period exactly once (`Once`), so the card can show the validation-to-test gap.
"""

from __future__ import annotations

import hashlib
import itertools
import json
import random
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

Config = dict[str, Any]
#: (config) -> (validation pinball, parameter count); raises on a failed run.
Evaluate = Callable[[Config], tuple[float, int]]


class TestUsedTwice(RuntimeError):
    """The test period was asked for a second time."""

    __test__ = False  # not a pytest class


class Once:
    """A guard that lets the test evaluation run a single time."""

    def __init__(self) -> None:
        self.used = False

    def use(self) -> None:
        """Mark the test period as used; raise if it already was."""
        if self.used:
            raise TestUsedTwice("the test period may be scored only once")
        self.used = True


@dataclass(frozen=True)
class Trial:
    """One row of the results log."""

    run_id: int
    config: Config
    config_hash: str
    val_pinball: float | None
    params: int
    seconds: float
    status: str  # keep | discard | crash
    description: str


def config_hash(cfg: Mapping[str, Any]) -> str:
    """Short stable hash of a configuration."""
    return hashlib.sha256(json.dumps(cfg, sort_keys=True).encode()).hexdigest()[:10]


def grid_size(space: Mapping[str, Sequence[Any]]) -> int:
    """Number of distinct configurations in the space."""
    n = 1
    for v in space.values():
        n *= len(v)
    return n


def propose(space: Mapping[str, Sequence[Any]], default: Config, seed: int, n: int) -> list[Config]:
    """The default first, then `n - 1` distinct configurations drawn with a seeded generator."""
    keys = sorted(space)
    everything = [
        dict(zip(keys, v, strict=True)) for v in itertools.product(*(space[k] for k in keys))
    ]
    rng = random.Random(seed)
    rng.shuffle(everything)
    out = [dict(default)]
    for c in everything:
        if len(out) >= n:
            break
        if c != default:
            out.append(c)
    return out


def describe(cfg: Mapping[str, Any], base: Mapping[str, Any]) -> str:
    """What differs from the default, for the log."""
    diff = [f"{k}={cfg[k]}" for k in sorted(cfg) if cfg[k] != base.get(k)]
    return ", ".join(diff) or "default"


def run_search(
    space: Mapping[str, Sequence[Any]],
    default: Config,
    evaluate: Evaluate,
    *,
    seed: int,
    max_trials: int,
    clock: Callable[[], float] = time.monotonic,
) -> list[Trial]:
    """Run up to `max_trials` configurations; keep a trial only if it beats the best so far.

    A crash is logged and the loop goes on. Ties on validation prefer the smaller model."""
    trials: list[Trial] = []
    best = float("inf")
    best_params = 0
    for i, cfg in enumerate(propose(space, default, seed, max_trials)):
        t0 = clock()
        try:
            val, params = evaluate(cfg)
            status = "keep" if (val, params) < (best, best_params or 10**12) else "discard"
            if status == "keep":
                best, best_params = val, params
            row = Trial(
                i,
                cfg,
                config_hash(cfg),
                round(val, 4),
                params,
                round(clock() - t0, 1),
                status,
                describe(cfg, default),
            )
        except Exception as exc:  # a failed run is a log row, not a stop  # noqa: BLE001
            row = Trial(
                i,
                cfg,
                config_hash(cfg),
                None,
                0,
                round(clock() - t0, 1),
                "crash",
                f"{describe(cfg, default)}: {type(exc).__name__}",
            )
        trials.append(row)
    return trials


def best_trial(trials: Sequence[Trial]) -> Trial:
    """The kept trial with the lowest validation pinball."""
    kept = [t for t in trials if t.status == "keep"]
    if not kept:
        raise ValueError("no trial finished")
    return min(kept, key=lambda t: (t.val_pinball if t.val_pinball is not None else 1e18, t.params))


def results_tsv(trials: Sequence[Trial]) -> str:
    """The log in autoresearch's tab-separated layout."""
    head = "run_id\tconfig_hash\tval_pinball\tparams\tseconds\tstatus\tdescription"
    rows = [
        "\t".join(
            [
                str(t.run_id),
                t.config_hash,
                "" if t.val_pinball is None else str(t.val_pinball),
                str(t.params),
                str(t.seconds),
                t.status,
                t.description,
            ]
        )
        for t in trials
    ]
    return "\n".join([head, *rows]) + "\n"


def progress_svg(trials: Sequence[Trial]) -> str:
    """Best validation pinball so far against trial number, as an inline-able SVG."""
    w, h, pad = 560, 260, 40
    vals = [t.val_pinball for t in trials if t.val_pinball is not None]
    if not vals:
        return ""
    lo, hi = min(vals), max(vals)
    span = (hi - lo) or 1.0
    n = max(len(trials) - 1, 1)

    def sx(i: float) -> float:
        return pad + (w - 2 * pad) * i / n

    def sy(v: float) -> float:
        return h - pad - (h - 2 * pad) * (v - lo) / span

    best = float("inf")
    line: list[str] = []
    dots: list[str] = []
    for t in trials:
        if t.val_pinball is None:
            continue
        best = min(best, t.val_pinball)
        line.append(f"{sx(t.run_id):.1f},{sy(best):.1f}")
        fill = "currentColor" if t.status == "keep" else "none"
        dots.append(
            f'<circle cx="{sx(t.run_id):.1f}" cy="{sy(t.val_pinball):.1f}" r="3" fill="{fill}" '
            f'stroke="currentColor"><title>trial {t.run_id}: {t.val_pinball}</title></circle>'
        )
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" role="img" '
        f'aria-label="Best validation pinball loss against trial number">'
        f'<polyline points="{" ".join(line)}" fill="none" stroke="currentColor" stroke-width="2"/>'
        + "".join(dots)
        + f'<text x="{pad}" y="16" font-size="12" fill="currentColor">'
        f"validation pinball (EUR/MWh): {lo:.3f} to {hi:.3f}; filled = kept</text>"
        f'<text x="{w / 2:.0f}" y="{h - 8}" font-size="12" text-anchor="middle" '
        'fill="currentColor">trial</text>'
        "</svg>"
    )
