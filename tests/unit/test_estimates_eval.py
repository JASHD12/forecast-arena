"""T433: the estimate replay draws thresholds at the model's own quantiles and scores them."""

import math

import numpy as np
import pytest

from arena.lab.estimates import prob_above
from arena.lab.estimates_eval import (
    LEVELS,
    Case,
    _estimate,
    quantile,
    summarise,
)

NORMAL = {"kind": "normal", "variable": "tmax", "mean": 10.0, "sd": 2.0, "unit": "C"}
STUDENT = {"kind": "student_t_return", "spot": 100.0, "scale": 0.02, "dof": 5.0, "unit": "USD"}
QUANT = {
    "kind": "quantiles",
    "stat": "mean",
    "levels": [0.02, 0.1, 0.5, 0.9, 0.98],
    "values": [10.0, 20.0, 50.0, 80.0, 90.0],
    "platt": None,
}


@pytest.mark.parametrize("dist", [NORMAL, STUDENT, QUANT])
def test_estimate_at_a_model_quantile_is_one_minus_the_level(dist) -> None:
    for alpha in (0.1, 0.5, 0.9):
        _, p = _estimate(dist, alpha)
        assert p == pytest.approx(1 - alpha, abs=1e-9)


def test_quantile_of_each_kind() -> None:
    assert quantile(NORMAL, 0.5) == pytest.approx(10.0)
    assert quantile(STUDENT, 0.5) == pytest.approx(0.0)
    assert quantile(QUANT, 0.1) == pytest.approx(20.0)
    assert prob_above(STUDENT, 100.0) == pytest.approx(0.5)
    with pytest.raises(ValueError):
        quantile({"kind": "other"}, 0.5)


def test_a_calibrated_simulation_has_low_ece_and_a_biased_one_does_not() -> None:
    rng = np.random.default_rng(0)
    rows_ok, rows_bad = [], []
    for i in range(300):
        x = float(rng.normal(NORMAL["mean"], NORMAL["sd"]))
        for alpha in LEVELS:
            thr = quantile(NORMAL, alpha)
            rows_ok.append(Case(f"q{i}", "weather", "tmax", None, alpha, 1 - alpha, int(x > thr)))  # type: ignore[arg-type]
            rows_bad.append(
                Case(f"q{i}", "weather", "tmax", None, alpha, 1 - alpha, int(x + 3 > thr))  # type: ignore[arg-type]
            )
    ok, bad = summarise(rows_ok)["weather"], summarise(rows_bad)["weather"]
    assert ok["h_est1"] == "met" and ok["ece"] < 0.05
    assert bad["h_est1"] == "not met" and bad["ece"] > 0.15
    assert math.isclose(ok["brier_half"], ok["brier_half"])


def test_few_cases_are_not_judged() -> None:
    rows = [Case("q", "power", "mean", None, 0.5, 0.5, 1)] * 10  # type: ignore[arg-type]
    assert summarise(rows)["power"]["h_est1"] == "not yet measured"
