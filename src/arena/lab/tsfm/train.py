"""Three training stages and prediction for the day-patch transformer (T514).

Stage names follow nanochat: pretrain (self-supervised next-day prediction), mid-train (adds the
calendar of the day being predicted and a longer context), post-train (the lock-time task only:
the last position). Each stage keeps the checkpoint with the lowest validation pinball; the
test period is never read here.
"""

from __future__ import annotations

import copy
import random
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from typing import Any

import numpy as np
import torch

from arena.lab.tsfm import data as D
from arena.lab.tsfm.model import MIN_POS, Config, TSModel, pinball, state_hash
from arena.lab.tsfm.muon import Hybrid


@dataclass(frozen=True)
class Stage:
    """Settings of one training stage."""

    name: str
    n_in: int
    steps: int
    lr: float
    calendar: bool
    last_only: bool
    batch_size: int = 32
    eval_every: int = 100
    weight_decay: float = 1e-2
    optimizer: str = "adamw"  # or "muon" (matrices in the blocks; AdamW for the rest)


STAGES = (
    Stage("pretrain", n_in=14, steps=3000, lr=1e-3, calendar=False, last_only=False),
    Stage("midtrain", n_in=21, steps=1500, lr=3e-4, calendar=True, last_only=False),
    Stage("posttrain", n_in=21, steps=1500, lr=1e-4, calendar=True, last_only=True),
)


def seed_all(seed: int) -> None:
    """Deterministic CPU training."""
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.use_deterministic_algorithms(True)
    torch.set_num_threads(1)


def predict(model: TSModel, x: np.ndarray, cal: np.ndarray) -> np.ndarray:
    """(24, 13) quantiles of the day after the last context day."""
    model.eval()
    with torch.no_grad():
        out = model(torch.from_numpy(x)[None], torch.from_numpy(cal)[None])
    last: np.ndarray = out[0, -1].numpy().astype(float)
    return last


def val_pinball(
    model: TSModel, days: Mapping[date, Sequence[float]], targets: Sequence[date], n_in: int
) -> float:
    """Mean pinball of the lock-time prediction over the usable target days."""
    vals = []
    for t in targets:
        ctx = D.context_for(days, t, n_in)
        if ctx is None or t not in days:
            continue
        q = predict(model, *ctx)
        y = np.asarray(days[t], dtype=float)
        tau = np.asarray([0.02, 0.05, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 0.95, 0.98])[
            None, :
        ]
        d = y[:, None] - q
        vals.append(float(np.mean(np.maximum(tau * d, (tau - 1) * d))))
    return float(np.mean(vals)) if vals else float("inf")


def run_stage(
    model: TSModel,
    stage: Stage,
    days: Mapping[date, Sequence[float]],
    *,
    train_last: date,
    val_targets: Sequence[date],
    seed: int,
) -> dict[str, float | int | str]:
    """Train `model` in place for one stage; leave the best-validation weights loaded."""
    model.use_calendar = stage.calendar
    starts = D.window_starts(days, stage.n_in + 1, train_last)
    if not starts:
        raise ValueError("no training windows")
    rng = random.Random(seed * 1000 + len(stage.name))
    opt: Any
    if stage.optimizer == "muon":
        opt = Hybrid(model, stage.lr, stage.weight_decay)
    else:
        opt = torch.optim.AdamW(model.parameters(), lr=stage.lr, weight_decay=stage.weight_decay)
    best = val_pinball(model, days, val_targets, stage.n_in)
    best_state = copy.deepcopy(model.state_dict())
    t0 = time.monotonic()
    last_loss = float("nan")
    for step in range(1, stage.steps + 1):
        model.train()
        x, y, cal = D.batch(days, rng.choices(starts, k=stage.batch_size), stage.n_in)
        pred = model(torch.from_numpy(x), torch.from_numpy(cal))
        loss_all = pinball(pred, torch.from_numpy(y))  # (b, t, 24)
        loss = loss_all[:, -1].mean() if stage.last_only else loss_all[:, MIN_POS:].mean()
        opt.zero_grad()
        torch.autograd.backward(loss)
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        opt.step()
        last_loss = float(loss.detach())
        if step % stage.eval_every == 0 or step == stage.steps:
            v = val_pinball(model, days, val_targets, stage.n_in)
            if v < best:
                best, best_state = v, copy.deepcopy(model.state_dict())
    model.load_state_dict(best_state)
    return {
        "stage": stage.name,
        "steps": stage.steps,
        "train_windows": len(starts),
        "last_train_loss": round(last_loss, 4),
        "val_pinball": round(best, 4),
        "seconds": round(time.monotonic() - t0, 1),
    }


def train_all(
    days: Mapping[date, Sequence[float]],
    *,
    train_last: date,
    val_targets: Sequence[date],
    depth: int = 2,
    dropout: float = 0.0,
    seed: int = 0,
    stages: Sequence[Stage] = STAGES,
) -> tuple[TSModel, list[dict[str, float | int | str]], str]:
    """All stages in order; returns the model, a row per stage and the weights hash."""
    seed_all(seed)
    model = TSModel(Config(depth=depth, dropout=dropout))
    rows = [
        run_stage(model, s, days, train_last=train_last, val_targets=val_targets, seed=seed)
        for s in stages
    ]
    return model, rows, state_hash(model)
