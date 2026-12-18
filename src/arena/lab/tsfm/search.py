"""The tsfm-own-r1 transformer bound to the autoresearch loop (T515)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date, timedelta
from typing import Any

import numpy as np

from arena.backtest import decision_value as dv
from arena.backtest import power_profile as pp
from arena.lab import autoresearch as ar
from arena.lab.tsfm import evaluate as ev
from arena.lab.tsfm import train as T
from arena.scoring.stats import day_block_bootstrap

SPACE: dict[str, tuple[Any, ...]] = {
    "depth": (1, 2, 3),
    "dropout": (0.0, 0.1),
    "lr_scale": (0.5, 1.0, 2.0),
    "weight_decay": (0.0, 0.01, 0.1),
    "optimizer": ("adamw", "muon"),
    "context": (14, 21),
}
DEFAULT: ar.Config = {
    "depth": 2,
    "dropout": 0.0,
    "lr_scale": 1.0,
    "weight_decay": 0.01,
    "optimizer": "adamw",
    "context": 21,
}
TRIAL_STEPS = (600, 300, 300)
FINAL_STEPS = (3000, 1500, 1500)
MAX_TRIALS = 30


def stages_for(cfg: Mapping[str, Any], steps: Sequence[int]) -> tuple[T.Stage, ...]:
    """The three stages of a configuration (the budget is the only thing `steps` changes)."""
    ctx, k = int(cfg["context"]), float(cfg["lr_scale"])
    common: dict[str, Any] = {
        "weight_decay": float(cfg["weight_decay"]),
        "optimizer": str(cfg["optimizer"]),
    }
    return (
        T.Stage("pretrain", 14, steps[0], 1e-3 * k, False, False, eval_every=100, **common),
        T.Stage("midtrain", ctx, steps[1], 3e-4 * k, True, False, eval_every=100, **common),
        T.Stage("posttrain", ctx, steps[2], 1e-4 * k, True, True, eval_every=100, **common),
    )


def make_evaluate(
    days: Mapping[date, Sequence[float]], val: tuple[date, date], seed: int = 0
) -> ar.Evaluate:
    """Validation pinball and parameter count of one configuration at the trial budget."""
    train_last = val[0] - timedelta(days=1)
    targets = dv.span(*val)

    def evaluate(cfg: ar.Config) -> tuple[float, int]:
        model, rows, _ = T.train_all(
            days,
            train_last=train_last,
            val_targets=targets,
            depth=int(cfg["depth"]),
            dropout=float(cfg["dropout"]),
            seed=seed,
            stages=stages_for(cfg, TRIAL_STEPS),
        )
        v = float(rows[-1]["val_pinball"])
        if not np.isfinite(v):
            raise ValueError("no validation day")
        return v, model.n_params()

    return evaluate


def day_pinballs(
    days: Mapping[date, Sequence[float]], preds: Mapping[date, np.ndarray]
) -> dict[date, float]:
    """Pinball loss of each predicted day."""
    return {d: pp.pinball(np.asarray(days[d]), q) for d, q in preds.items()}


def final_scores(
    days: Mapping[date, Sequence[float]],
    best: ar.Config,
    default: ar.Config,
    *,
    val: tuple[date, date],
    test: tuple[date, date],
    lightgbm_test: Mapping[date, np.ndarray],
    once: ar.Once,
    seed: int = 0,
) -> dict[str, Any]:
    """Retrain the best and the default configuration at the full budget and score the test
    period, once, on the days both transformers and LightGBM can forecast."""
    train_last = val[0] - timedelta(days=1)
    preds: dict[str, dict[date, np.ndarray]] = {}
    info: dict[str, dict[str, Any]] = {}
    models = {}
    for name, cfg in (("best", best), ("default", default)):
        model, rows, h = T.train_all(
            days,
            train_last=train_last,
            val_targets=dv.span(*val),
            depth=int(cfg["depth"]),
            dropout=float(cfg["dropout"]),
            seed=seed,
            stages=stages_for(cfg, FINAL_STEPS),
        )
        models[name] = (model, cfg)
        info[name] = {"val_pinball": float(rows[-1]["val_pinball"]), "sha": h}
    once.use()  # from here the test period has been looked at
    for name, (model, cfg) in models.items():
        preds[name] = ev.tsfm_preds(model, days, *test, n_in=int(cfg["context"]))
    shared = sorted(set(preds["best"]) & set(preds["default"]) & set(lightgbm_test))
    pb = {n: day_pinballs(days, {d: p[d] for d in shared}) for n, p in preds.items()}
    pb["lightgbm"] = day_pinballs(days, {d: lightgbm_test[d] for d in shared})
    diff = day_block_bootstrap(shared, [pb["default"][d] - pb["best"][d] for d in shared])
    return {
        "days": len(shared),
        "val": {n: info[n]["val_pinball"] for n in info},
        "weights_sha256": {n: info[n]["sha"] for n in info},
        "test": {n: float(np.mean(list(v.values()))) for n, v in pb.items()},
        "gain_default_minus_best": (diff.estimate, diff.low, diff.high),
    }
