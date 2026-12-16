"""T514: the day-patch transformer is causal, deterministic, leak-free and trains."""

from __future__ import annotations

import math
from datetime import date, timedelta

import numpy as np
import torch

from arena.lab.tsfm import data as D
from arena.lab.tsfm import evaluate as ev
from arena.lab.tsfm import train as T
from arena.lab.tsfm.model import Config, TSModel, state_hash


def synthetic(n: int = 120, start: date = date(2024, 1, 1)) -> dict[date, list[float]]:
    out = {}
    for i in range(n):
        d = start + timedelta(days=i)
        base = 60 + 10 * math.sin(i / 7 * 2 * math.pi)
        out[d] = [base + 20 * math.sin(h / 24 * 2 * math.pi) for h in range(24)]
    return out


def test_shapes_and_sorted_quantiles() -> None:
    m = TSModel(Config(depth=1))
    x = torch.rand(2, 5, 24) * 100
    out = m(x)
    assert out.shape == (2, 5, 24, 13)
    assert bool((out[..., 1:] >= out[..., :-1]).all())


def test_a_future_day_cannot_change_an_earlier_output() -> None:
    torch.manual_seed(0)
    m = TSModel(Config(depth=2)).eval()
    x = torch.rand(1, 8, 24) * 100
    y = x.clone()
    y[0, 6:] += 50.0  # change the last two days
    a, b = m(x), m(y)
    assert torch.allclose(a[:, :6], b[:, :6], atol=1e-5)
    assert not torch.allclose(a[:, 7], b[:, 7])


def test_context_uses_only_days_before_the_target() -> None:
    days = synthetic()
    t = date(2024, 3, 1)
    x, cal = D.context_for(days, t, 14) or (None, None)
    assert x is not None and cal is not None
    assert np.allclose(x[-1], days[t - timedelta(days=1)])
    assert D.context_for(days, date(2024, 1, 5), 14) is None  # not enough history


def test_training_is_deterministic_and_improves() -> None:
    days = synthetic()
    val = [date(2024, 4, 20) + timedelta(days=i) for i in range(8)]
    st = (
        T.Stage("pretrain", 7, 40, 2e-3, False, False, batch_size=8, eval_every=20),
        T.Stage("posttrain", 7, 10, 1e-4, True, True, batch_size=8, eval_every=10),
    )
    kw = {"train_last": date(2024, 4, 18), "val_targets": val, "depth": 1, "stages": st}
    m1, _rows1, h1 = T.train_all(days, seed=0, **kw)  # type: ignore[arg-type]
    _, _, h2 = T.train_all(days, seed=0, **kw)  # type: ignore[arg-type]
    _, _, h3 = T.train_all(days, seed=1, **kw)  # type: ignore[arg-type]
    assert h1 == h2 != h3
    untrained = TSModel(Config(depth=1))
    assert T.val_pinball(m1, days, val, 7) < T.val_pinball(untrained, days, val, 7)
    assert state_hash(m1) == h1


def test_training_windows_never_reach_past_the_train_split() -> None:
    days = synthetic()
    last = date(2024, 3, 1)
    starts = D.window_starts(days, 15, last)
    assert starts and all(s + timedelta(days=14) <= last for s in starts)


def test_compare_uses_only_days_both_arms_forecast() -> None:
    days = synthetic()
    q = np.tile(np.linspace(40, 80, 13), (24, 1))
    lg = {date(2024, 4, 1) + timedelta(days=i): q for i in range(5)}
    ts = {date(2024, 4, 3) + timedelta(days=i): q for i in range(5)}
    out = ev.compare(days, lg, lg, ts, ts, scenarios=())
    assert out["test_days"] == 3
