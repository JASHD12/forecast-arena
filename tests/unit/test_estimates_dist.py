"""T431: the published distribution (`meta["dist"]`) reproduces each model's own probability, and
publishing it never changes the forecast."""

import gzip
import math
from datetime import UTC, date, datetime, time
from pathlib import Path

import pytest
from power_fixtures import fixture_domain
from weather_fixtures import fixture_weather

from arena.domains.markets import markets_domain_from_rates
from arena.forecasters.ml import MLForecaster
from arena.forecasters.ml_crypto import CryptoModel
from arena.forecasters.ml_markets import MarketsModel
from arena.forecasters.ml_power import train
from arena.forecasters.ml_weather import WeatherRules
from arena.lab.estimates import prob_above, prob_abs_move, prob_below
from arena.models import Forecast
from arena.sources.ecb import parse_csv

FIX = Path(__file__).parents[1] / "fixtures" / "ecb" / "exr_usd_jpy_2019-01-01.csv.gz"
RATES = parse_csv(gzip.decompress(FIX.read_bytes()).decode())
LATE = datetime(2026, 11, 12, 11, 30, tzinfo=UTC)


def test_markets_dist_reproduces_probability() -> None:
    dom = markets_domain_from_rates(RATES, "fixture://ecb", "e" * 64)
    b = date(2026, 11, 6)
    asof = datetime.combine(b, time(5, 30), tzinfo=UTC)
    model = MarketsModel()
    n = 0
    for q in dom.generate_questions(b, asof):
        if q.template != "absmove_gt":
            continue
        ctx = dom.context(q, asof)
        d = model.dist(q, ctx)
        assert d is not None and d["kind"] == "student_t_return" and d["horizon_days"] >= 1
        assert q.threshold is not None
        assert prob_abs_move(d, q.threshold) == pytest.approx(model.probability(q, ctx), abs=1e-9)
        n += 1
    assert n > 0


def test_crypto_dist_reproduces_probability() -> None:
    rows = [
        {"day": f"2026-11-{d:02d}", "price": 90000 * math.exp(0.02 * math.sin(d))}
        for d in range(1, 21)
    ]
    ctx = {"daily_usd_00utc": rows}
    model = CryptoModel()

    class Q:
        template = "bigmove"
        threshold = 0.03
        unit = "USD"

    d = model.dist(Q(), ctx)  # type: ignore[arg-type]
    assert d is not None and d["spot"] == pytest.approx(rows[-1]["price"], abs=1e-5)
    p = model.probability(Q(), ctx)  # type: ignore[arg-type]
    assert prob_abs_move(d, 0.03) == pytest.approx(p, abs=1e-9)
    # a level question: P(S1 > K) is centred at 0 drift
    assert prob_above(d, d["spot"]) == pytest.approx(0.5, abs=1e-9)
    assert prob_above(d, d["spot"] * 1.05) < 0.5 < prob_above(d, d["spot"] * 0.95)
    assert prob_below(d, d["spot"] * 1.05) == pytest.approx(1 - prob_above(d, d["spot"] * 1.05))


def test_weather_dist_reproduces_probability() -> None:
    dom = fixture_weather()
    qs = dom.generate_questions(date(2026, 11, 12), datetime(2026, 11, 12, 5, 30, tzinfo=UTC))
    rules = WeatherRules()
    seen = set()
    for q in qs:
        ctx = dom.context(q, LATE)
        d = rules.dist(q, ctx)
        if d is None:
            assert q.template in ("wet_day", "wetter_than")
            continue
        p = rules.probability(q, ctx)
        if q.template in ("tmax_gt", "gust_gt"):
            assert q.threshold is not None
            est = prob_above(d, q.threshold)
        elif q.template == "frost_day":
            est = prob_below(d, 0.0)
        else:  # warmer_than: the difference exceeds 0
            est = prob_above(d, 0.0)
        assert est == pytest.approx(p, abs=1e-9)
        seen.add(q.template)
    assert {"tmax_gt", "frost_day", "gust_gt", "warmer_than"} <= seen


@pytest.fixture(scope="module")
def trained():
    dom = fixture_domain()
    return dom, train(dom, date(2026, 8, 31), folds=1, fold_days=40, max_iter=15)


def test_power_dist_reproduces_probability(trained) -> None:
    dom, model = trained
    b = date(2026, 10, 20)
    asof = datetime.combine(b, time(5, 30), tzinfo=UTC)
    n = 0
    for q in dom.generate_questions(b, asof):
        ctx = dom.context(q, asof)
        d = model.dist(q, ctx)
        if d is None:
            continue
        thr = float(q.params["reference_mean"]) if q.template == "up_vs_today" else q.threshold
        assert thr is not None
        est = prob_below(d, thr) if q.comparator == "lt" else prob_above(d, thr)
        # quantile values are published to 4 decimals, so parity holds to rounding, not 1e-9
        assert est == pytest.approx(model.probability(q, ctx), abs=2e-3)
        n += 1
    assert n > 0


def test_meta_dist_does_not_change_the_forecast(trained) -> None:
    dom, model = trained
    b = date(2026, 10, 20)
    asof = datetime.combine(b, time(5, 30), tzinfo=UTC)
    f = MLForecaster({"power": model})
    q = dom.generate_questions(b, asof)[0]
    ctx = dom.context(q, asof)
    out = f.forecast(q, ctx, asof)
    assert isinstance(out, Forecast)
    assert out.probability == model.probability(q, ctx)  # byte-identical, no rounding
    assert "dist" in out.meta

    class NoDist:
        """The same model with its `dist` removed."""

        def __init__(self, inner):
            self._inner = inner
            self.version = inner.version

        def probability(self, q, ctx):
            return self._inner.probability(q, ctx)

        def model_hash(self):
            return self._inner.model_hash()

    bare = MLForecaster({"power": NoDist(model)}).forecast(q, ctx, asof)
    assert isinstance(bare, Forecast) and "dist" not in bare.meta
    assert bare.probability == out.probability


def test_a_failing_dist_never_breaks_the_forecast(trained) -> None:
    dom, model = trained
    b = date(2026, 10, 20)
    asof = datetime.combine(b, time(5, 30), tzinfo=UTC)
    q = dom.generate_questions(b, asof)[0]
    ctx = dom.context(q, asof)
    expected = model.probability(q, ctx)

    class Broken:
        version = model.version

        def probability(self, q, ctx):
            return model.probability(q, ctx)

        def dist(self, q, ctx):
            raise RuntimeError("boom")

        def model_hash(self):
            return model.model_hash()

    out = MLForecaster({"power": Broken()}).forecast(q, ctx, asof)
    assert isinstance(out, Forecast) and out.probability == expected and "dist" not in out.meta
