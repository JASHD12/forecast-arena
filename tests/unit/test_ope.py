"""T522: off-policy estimators are unbiased on a log with known truth; LinUCB learns."""

from __future__ import annotations

import numpy as np

from arena.lab import ope


def synthetic(n: int = 600, seed: int = 0) -> ope.Log:
    rng = np.random.default_rng(seed)
    dom = rng.integers(0, 3, n)
    # arm 0 is best in domain 0, arm 1 in domain 1, arm 2 in domain 2
    loss = rng.uniform(0.15, 0.35, (n, 3))
    loss[np.arange(n), dom] -= 0.12
    return ope.Log(
        ids=[f"q{i}" for i in range(n)],
        days=[f"2026-11-{1 + i * 20 // n:02d}" for i in range(n)],
        domain=dom,
        loss=loss,
        probs=np.zeros((n, 3)),
        y=np.zeros(n),
    )


def test_estimators_recover_the_true_value_of_a_policy() -> None:
    log = synthetic()
    idx = np.arange(len(log.ids))
    pol = np.array([0, 1, 2, 0, 0])
    truth = ope.true_value(log, pol, idx)
    sim = ope.simulate(log, pol, idx, n_sims=200)
    assert abs(sim["truth"]["value"] - truth) < 1e-4
    for k in ("ips", "snips", "dm", "dr"):
        assert abs(sim[k]["bias"]) < 0.01
    assert sim["dr"]["rmse"] < sim["ips"]["rmse"]


def test_doubly_robust_differs_from_the_direct_model_when_cross_fitted() -> None:
    log = synthetic()
    idx = np.arange(len(log.ids))
    chosen = np.random.default_rng(1).integers(0, 3, len(idx))
    e = ope.estimate(log, np.array([0, 1, 2, 0, 0]), idx, chosen, 1 / 3)
    assert e["dr"] != e["dm"]


def test_linucb_beats_random_choice() -> None:
    log = synthetic(900)
    chosen = ope.linucb(log)
    n = len(log.ids)
    assert float(np.mean(log.loss[np.arange(n), chosen])) < float(np.mean(log.loss))


def test_build_log_keeps_only_questions_every_arm_answered() -> None:
    from datetime import date

    from arena.scoring.core import Scored

    def s(q: str, f: str) -> Scored:
        return Scored(q, f, "1", "power", date(2026, 11, 13), 0.4, 1)

    log = ope.build_log([s("a", "base_rate"), s("a", "persistence"), s("a", "ml"), s("b", "ml")])
    assert log.ids == ["a"] and log.loss.shape == (1, 3)
    assert np.allclose(log.loss, (0.4 - 1) ** 2)


def test_summarise_and_result_file_state_the_hypotheses() -> None:
    log = synthetic(900)
    log.probs[:] = 0.4
    st = ope.summarise(log, n_sims=20)
    assert st["n_questions"] == 900 and set(st["linucb"]) >= {"linucb", "equal_mean"}
    res = ope.to_result(st, created_at="2026-12-07T00:00:00Z", prereg_sha256="a", ledger_hash="b")
    text = " ".join(res.notes)
    assert "H-OPE1" in text and "H-OPE2" in text and "H-OPE3" in text
    assert ope.as_mapping({"a": 1}) == {"a": 1}
