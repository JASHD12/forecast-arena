"""T527: the residual transformer starts as LightGBM, can learn a constant bias, never crosses."""

from __future__ import annotations

from datetime import date, timedelta

import numpy as np

from arena.decision.value import LEVELS
from arena.lab import residual_tx as rx


def _world(
    n: int = 90, bias: float = 15.0
) -> tuple[dict[date, list[float]], dict[date, np.ndarray]]:
    rng = np.random.default_rng(0)
    first = date(2025, 1, 1)
    days = {
        first + timedelta(days=i): list(
            60 + 20 * np.sin(np.arange(24) / 24 * 6.28) + rng.normal(0, 3, 24)
        )
        for i in range(n)
    }
    z = np.asarray(
        [-2.05, -1.64, -1.28, -0.84, -0.52, -0.25, 0, 0.25, 0.52, 0.84, 1.28, 1.64, 2.05]
    )
    preds = {d: np.asarray(v)[:, None] - bias + 4 * z[None, :] for d, v in days.items()}
    return days, preds


def test_untrained_model_equals_lightgbm_and_quantiles_stay_sorted() -> None:
    days, preds = _world()
    d = sorted(preds)[40]
    f = rx.features(days, d, preds[d])
    assert f is not None
    m = rx.ResidualTx()
    assert np.allclose(rx.corrected(m, f[0], f[1], preds[d]), np.sort(preds[d], axis=1), atol=1e-5)
    assert len(LEVELS) == rx.N_LEVELS


def test_it_learns_a_constant_bias_and_the_study_builds_a_result() -> None:
    days, preds = _world()
    ds = sorted(preds)[10:]
    model, curve = rx.fit(days, preds, ds[:50], ds[50:70], epochs=40)
    assert curve[-1] < curve[0] or min(curve) < curve[0]
    out = rx.apply(model, days, preds)
    d = ds[-1]
    y = np.asarray(days[d])
    from arena.backtest.power_profile import pinball

    assert pinball(y, out[d]) < pinball(y, preds[d])
    assert np.all(np.diff(out[d], axis=1) >= -1e-9)
    st = rx.study(
        days, {k: preds[k] for k in ds[:70]}, {k: preds[k] for k in ds[70:]}, holdout=10, epochs=5
    )
    res = rx.to_result(st, created_at="t", prereg_sha256="p", data_sha256="d")
    assert any("H-RX1" in n for n in res.notes)
