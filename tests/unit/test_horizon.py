"""T435: lead-scaled estimates replay (lab/prereg/horizon-r1.md); a backtest, not live."""

from __future__ import annotations

import gzip
import json
import math
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pytest

from arena.domains.crypto import COINS
from arena.forecasters.ml_crypto import CryptoModel
from arena.forecasters.ml_markets import MarketsModel
from arena.lab import horizon as hz
from arena.sources.coingecko import parse_daily
from arena.sources.ecb import parse_csv

ROOT = Path(__file__).resolve().parents[1] / "fixtures"


@pytest.fixture(scope="module")
def prices() -> dict[str, dict[date, float]]:
    return {
        c: parse_daily(
            json.loads(gzip.decompress((ROOT / "coingecko" / f"{c}_365d.json.gz").read_bytes()))
        )
        for c in COINS
    }


@pytest.fixture(scope="module")
def rates() -> dict[str, dict[date, float]]:
    text = gzip.decompress((ROOT / "ecb" / "exr_usd_jpy_2019-01-01.csv.gz").read_bytes()).decode()
    return {c: dict(sorted(v.items())[-700:]) for c, v in parse_csv(text).items()}


def test_scaling_multiplies_the_scale_by_sqrt_of_the_lead() -> None:
    d = {"kind": "student_t_return", "spot": 100.0, "scale": 0.02, "dof": 5.0, "horizon_days": 1}
    s = hz.scaled(d, 4)
    assert s["scale"] == pytest.approx(0.04) and s["dof"] == 5.0 and s["horizon_days"] == 4
    assert hz.scaled({**d, "horizon_days": 2}, 8)["scale"] == pytest.approx(0.04)
    assert d["scale"] == 0.02  # the input is not changed
    with pytest.raises(ValueError):
        hz.scaled({"kind": "normal", "mean": 0, "sd": 1}, 3)
    with pytest.raises(ValueError):
        hz.scaled(d, 0)


def test_one_step_distributions_equal_the_live_models(
    prices: dict[str, dict[date, float]], rates: dict[str, dict[date, float]]
) -> None:
    from factories import question

    rows = sorted(prices["bitcoin"].items())[-60:]
    live = CryptoModel().dist(
        question(), {"daily_usd_00utc": [{"day": d.isoformat(), "price": p} for d, p in rows]}
    )
    mine = hz.crypto_dist(rows)
    assert mine is not None and live is not None
    assert (mine["scale"], mine["spot"], mine["dof"]) == (live["scale"], live["spot"], live["dof"])
    fx = sorted(rates["JPY"].items())[-60:]
    q = question().model_copy(
        update={
            "params": {"f0_day": fx[-1][0].isoformat()},
            "target_date": fx[-1][0] + timedelta(days=1)
            if fx[-1][0].weekday() < 4
            else fx[-1][0] + timedelta(days=3),
        }
    )
    live_fx = MarketsModel().dist(
        q, {"fixings": [{"day": d.isoformat(), "rate": r} for d, r in fx]}
    )
    mine_fx = hz.markets_dist(fx)
    assert live_fx is not None and mine_fx is not None
    assert mine_fx["scale"] == live_fx["scale"] and mine_fx["horizon_days"] == 1


def test_add_weekdays_skips_weekends() -> None:
    assert hz.add_weekdays(date(2026, 12, 4), 1) == date(2026, 12, 7)  # Friday to Monday
    assert hz.add_weekdays(date(2026, 12, 3), 3) == date(2026, 12, 8)
    assert hz.add_weekdays(date(2026, 12, 7), 5) == date(2026, 12, 14)


def test_verdict_rule_is_the_preregistered_one() -> None:
    assert hz.verdict(99, 80, 0.01) == "not yet measured"
    assert hz.verdict(500, 59, 0.01) == "not yet measured"
    assert hz.verdict(500, 100, 0.05) == "met" and hz.verdict(500, 100, 0.0501) == "not met"


def test_a_constant_volatility_walk_is_calibrated_at_every_lead() -> None:
    """The scaling rule is exact for independent increments of the assumed family."""
    rng = np.random.default_rng(7)
    sigma = 0.02
    r = rng.standard_t(5.0, 1800) * sigma * math.sqrt(3 / 5)
    px = 100 * np.exp(np.cumsum(r))
    series = {date(2020, 1, 1) + timedelta(days=i): float(p) for i, p in enumerate(px)}
    s = hz.summarise(hz.crypto_cases({"x": series}))["crypto"]
    assert set(s) == set(hz.LEADS)
    assert all(v["h_hor1"] == "met" and v["ece"] <= 0.05 for v in s.values())


def test_a_volatility_shift_after_the_origin_is_not_calibrated() -> None:
    rng = np.random.default_rng(3)
    base = rng.standard_normal(1800) * 0.01
    base[900:] *= 4.0  # the EWMA lags the jump: the estimates are over-confident for a while
    px = 100 * np.exp(np.cumsum(base))
    series = {date(2020, 1, 1) + timedelta(days=i): float(p) for i, p in enumerate(px)}
    s = hz.summarise(hz.crypto_cases({"x": series}))["crypto"]
    assert max(v["ece"] for v in s.values()) > 0.0 and all(v["n"] > 1000 for v in s.values())


def test_no_estimate_uses_prices_after_its_origin(prices: dict[str, dict[date, float]]) -> None:
    base = prices["bitcoin"]
    cut = sorted(base)[200]
    changed = {d: (p * 3 if d > cut + timedelta(days=7) else p) for d, p in base.items()}
    a = hz.crypto_cases({"bitcoin": base})
    b = hz.crypto_cases({"bitcoin": changed})
    early = lambda cs: [(c.origin, c.lead, c.level, c.p) for c in cs if c.origin <= cut]  # noqa: E731
    assert early(a) == early(b) and early(a)


def test_replay_on_the_pinned_histories_covers_every_lead(
    prices: dict[str, dict[date, float]], rates: dict[str, dict[date, float]]
) -> None:
    s = hz.summarise(hz.crypto_cases(prices) + hz.markets_cases(rates))
    assert set(s) == {"crypto", "markets"}
    for topic in s:
        assert set(s[topic]) == set(hz.LEADS)
        for v in s[topic].values():
            assert v["h_hor1"] in {"met", "not met", "not yet measured"}
            assert 0.0 <= v["ece"] <= 1.0 and v["n"] % len(hz.LEVELS) == 0
    g = hz.gate(s)
    assert set(g["crypto"]) == {str(k) for k in hz.LEADS}
