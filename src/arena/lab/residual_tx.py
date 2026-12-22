"""A residual transformer over the LightGBM profile model (residual-tx-r1, T527).

The idea (a learned correction on top of a production estimate) follows the public write-up of
Uber's DeepETA; the code is new. One token per hour of the target day; the output is the
LightGBM quantiles plus a learned correction, sorted so quantiles never cross. The correction
head starts at zero, so an untrained model equals LightGBM exactly.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date, timedelta
from typing import Any

import numpy as np
import torch
from torch import nn

from arena.backtest import power_profile as pp
from arena.decision.value import LEVELS
from arena.scoring.stats import day_block_bootstrap

N_LEVELS = len(LEVELS)
FEATURES = N_LEVELS + 3  # 13 quantiles, persistence, last week, hour-of-day median
WIDTH = 64


def day_scale(days: Mapping[date, Sequence[float]], target: date) -> float:
    """The scale of a day: the standard deviation of yesterday's profile, at least 10."""
    prev = days.get(target - timedelta(days=1))
    return max(float(np.std(prev)), 10.0) if prev else 10.0


def features(
    days: Mapping[date, Sequence[float]], target: date, q: np.ndarray
) -> tuple[np.ndarray, float] | None:
    """(24, FEATURES) tokens and the day scale, or None without the baselines."""
    base = pp.baselines(dict(days), target)
    if base is None:
        return None
    s = day_scale(days, target)
    p = np.asarray(base["persistence"])[:, None]
    w = np.asarray(base["last_week"])[:, None]
    med = q[:, 6:7]
    x = np.concatenate([(q - med) / s, (p - med) / s, (w - med) / s, med / 100.0], axis=1)
    return x.astype("float32"), s


class ResidualTx(nn.Module):
    """Two encoder layers over 24 hour tokens; zero-initialised correction head."""

    def __init__(self) -> None:
        super().__init__()
        self.inp = nn.Linear(FEATURES, WIDTH)
        self.hour = nn.Embedding(24, WIDTH)
        layer = nn.TransformerEncoderLayer(
            WIDTH, 4, 2 * WIDTH, dropout=0.1, batch_first=True, norm_first=True
        )
        self.enc = nn.TransformerEncoder(layer, 2, enable_nested_tensor=False)
        self.ln = nn.LayerNorm(WIDTH)
        self.head = nn.Linear(WIDTH, N_LEVELS)
        nn.init.zeros_(self.head.weight)
        nn.init.zeros_(self.head.bias)

    def n_params(self) -> int:
        return sum(p.numel() for p in self.parameters())

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        """x (b, 24, FEATURES) -> corrections (b, 24, 13) in units of the day scale."""
        h = self.inp(x) + self.hour(torch.arange(24, device=x.device))
        out: torch.Tensor = self.head(self.ln(self.enc(h)))
        return out


def _pinball(q: torch.Tensor, y: torch.Tensor) -> torch.Tensor:
    tau = torch.tensor(LEVELS, dtype=q.dtype)
    d = y[..., None] - q
    return torch.maximum(tau * d, (tau - 1) * d).mean()


def corrected(model: ResidualTx, x: np.ndarray, s: float, q: np.ndarray) -> np.ndarray:
    """LightGBM quantiles plus the learned correction, sorted per hour."""
    model.eval()
    with torch.no_grad():
        corr = model(torch.from_numpy(x)[None])[0].numpy()
    return np.sort(q + corr * s, axis=1)


def fit(
    days: Mapping[date, Sequence[float]],
    preds: Mapping[date, np.ndarray],
    train_days: Sequence[date],
    holdout_days: Sequence[date],
    *,
    epochs: int = 120,
    lr: float = 1e-3,
    seed: int = 0,
) -> tuple[ResidualTx, list[float]]:
    """Train on `train_days`, keep the epoch with the lowest pinball on `holdout_days`."""
    torch.manual_seed(seed)

    def pack(ds: Sequence[date]) -> tuple[torch.Tensor, torch.Tensor, torch.Tensor, torch.Tensor]:
        xs, ss, qs, ys = [], [], [], []
        for d in ds:
            f = features(days, d, preds[d])
            if f is not None and d in days:
                xs.append(f[0])
                ss.append(f[1])
                qs.append(preds[d])
                ys.append(np.asarray(days[d]))

        def tensor(rows: Sequence[Any]) -> torch.Tensor:
            return torch.from_numpy(np.stack(rows).astype("float32"))

        return tensor(xs), tensor(ss), tensor(qs), tensor(ys)

    xt, st, qt, yt = pack(train_days)
    xh, sh, qh, yh = pack(holdout_days)
    model = ResidualTx()
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=0.05)
    best, state, curve = float("inf"), None, []
    for _ in range(epochs):
        model.train()
        order = torch.randperm(len(xt))
        for k in range(0, len(order), 16):
            i = order[k : k + 16]
            q = qt[i] + model(xt[i]) * st[i, None, None]
            loss = _pinball(q, yt[i])
            opt.zero_grad()
            torch.autograd.backward(loss)
            opt.step()
        model.eval()
        with torch.no_grad():
            h = float(_pinball(qh + model(xh) * sh[:, None, None], yh))
        curve.append(round(h, 4))
        if h < best:
            best, state = h, {k: v.clone() for k, v in model.state_dict().items()}
    if state is not None:
        model.load_state_dict(state)
    return model, curve


def apply(
    model: ResidualTx, days: Mapping[date, Sequence[float]], preds: Mapping[date, np.ndarray]
) -> dict[date, np.ndarray]:
    """Corrected quantiles for every day that has the baselines; the others are left out."""
    out = {}
    for d, q in preds.items():
        f = features(days, d, q)
        if f is not None:
            out[d] = corrected(model, f[0], f[1], q)
    return out


def study(
    days: Mapping[date, Sequence[float]],
    lg_val: Mapping[date, np.ndarray],
    lg_test: Mapping[date, np.ndarray],
    *,
    holdout: int = 25,
    epochs: int = 120,
    seed: int = 0,
) -> dict[str, Any]:
    """Fit on the validation days, then compare with LightGBM on the test days (scored once)."""
    from arena.lab.tsfm import evaluate as ev

    vd = sorted(lg_val)
    model, curve = fit(days, lg_val, vd[:-holdout], vd[-holdout:], epochs=epochs, seed=seed)
    rx_val, rx_test = apply(model, days, lg_val), apply(model, days, lg_test)
    cmp = ev.compare(days, lg_val, lg_test, rx_val, rx_test)
    shared = sorted(set(rx_test) & set(lg_test))
    d = [
        pp.pinball(np.asarray(days[x]), lg_test[x]) - pp.pinball(np.asarray(days[x]), rx_test[x])
        for x in shared
    ]
    b = day_block_bootstrap(shared, d)
    metrics = {k.replace("tsfm_own", "residual_tx"): v for k, v in cmp["metrics"].items()}
    return {
        "metrics": metrics,
        "params": model.n_params(),
        "curve": curve,
        "test_days": cmp["test_days"],
        "gain": (b.estimate, b.low, b.high),  # LightGBM minus residual pinball: positive = better
    }


def to_result(
    st: Mapping[str, Any], *, created_at: str, prereg_sha256: str, data_sha256: str
) -> Any:
    """The result file of residual-tx-r1."""
    from arena.lab.results import LabResult

    g, lo, hi = st["gain"]
    m = dict(st["metrics"])
    m["residual_tx / size"] = {"params": st["params"], "n": st["test_days"]}
    m["pinball gain (lightgbm minus residual_tx)"] = {
        "n": st["test_days"],
        "profile_pinball": f"{g:.3f} [{lo:.3f}, {hi:.3f}]",
    }
    notes = [
        "EVALUATION, not the live record (I4). Same splits as decision-value-r1; the test year "
        "was scored once. The correction was trained on the first 128 validation days; the last "
        "25 were the early-stopping holdout.",
        f"H-RX1 (residual beats LightGBM, interval above 0): gain {g:.3f} [{lo:.3f}, {hi:.3f}], "
        + ("met." if lo > 0 else "not met."),
        "The euro rows use a risk weight chosen on validation days where the correction was "
        "trained, so they are optimistic for the residual arm.",
    ]
    return LabResult(
        experiment="residual-tx-r1",
        title="A residual transformer over LightGBM for day-ahead prices (evaluation)",
        created_at=created_at,
        why="a learned correction on a production estimate is a common pattern; measured here",
        prereg_sha256=prereg_sha256,
        dataset_sha256={"smard_4169_days": data_sha256},
        metrics=m,
        notes=notes,
        limits=[
            "One seed, about 150 training days, one market.",
            "Says nothing about residual models trained on a longer history.",
        ],
        card="docs/lab/residual-tx-r1.md",
    )
