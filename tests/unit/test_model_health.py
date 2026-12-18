"""T524: probability drift (PSI) and the warn-only model-health rows."""

from __future__ import annotations

from datetime import date, timedelta

import numpy as np
import pytest

from arena.ops.model_health import model_health, psi
from arena.scoring.core import Scored

TODAY = date(2026, 12, 7)


def _rows(fid: str, p_old: float, p_new: float, n: int = 40) -> list[Scored]:
    rng = np.random.default_rng(0)
    out = []
    for i in range(n * 2):
        recent = i >= n
        day = TODAY - timedelta(days=(3 + i % 10) if recent else (20 + i % 20))
        p = (p_new if recent else p_old) + float(rng.normal(0, 0.03))
        out.append(Scored(f"q{i}", fid, "1", "power", day, min(max(p, 0.01), 0.99), int(i % 2)))
    return out


def test_psi_is_zero_for_the_same_sample_and_large_for_a_shift() -> None:
    x = list(np.linspace(0.05, 0.95, 50))
    assert psi(x, x) == pytest.approx(0.0, abs=1e-9)
    assert psi(x, [0.9] * 50) > 0.25
    with pytest.raises(ValueError):
        psi([], x)


def test_a_shifted_forecaster_warns_and_a_stable_one_does_not() -> None:
    rows = _rows("shifted", 0.3, 0.8) + _rows("stable", 0.5, 0.5)
    out = {h.forecaster_id: h for h in model_health(rows, ["shifted", "stable", "none"], TODAY)}
    assert out["shifted"].status == "warn" and "shifted" in out["shifted"].reasons[0]
    assert out["stable"].status == "ok" and out["stable"].psi is not None
    assert out["none"].status == "too few" and out["none"].brier_recent is None
