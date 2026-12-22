"""The cloud retrain job (T491): same cut, same window, a registry entry, no promotion."""

import json
from datetime import date
from functools import partial
from pathlib import Path

import joblib
import pytest

pytest.importorskip("lightgbm")
pytest.importorskip("optuna")

from power_fixtures import fixture_domain

from arena.forecasters import ml_power
from arena.lab import aws_retrain
from arena.lab.aws_retrain import LocalStore, S3Store, holdout_loss, retrain, write_entry

END = date(2026, 10, 20)


@pytest.fixture(scope="module", autouse=True)
def small_champion():
    """20 boosting rounds instead of 150: these tests check the job, not the champion's score."""
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(aws_retrain.ml_power, "train", partial(ml_power.train, max_iter=20))
        yield


@pytest.fixture(scope="module")
def run(small_champion):
    dom = fixture_domain()
    ticks = iter(range(1000))
    cand, metrics = retrain(dom, END, holdout_days=21, n_trials=2, timer=lambda: float(next(ticks)))
    return dom, cand, metrics


def test_metrics_describe_the_window_and_promote_nothing(run) -> None:
    _dom, cand, m = run
    assert m["promoted"] is False and m["label"] == "evaluation, not a live score"
    assert m["holdout_last"] == "2026-10-20" and m["holdout_first"] == "2026-09-30"
    assert m["candidate_version"] == cand.version and m["n_holdout"] > 0
    assert m["pinball_candidate"] > 0 and m["pinball_champion"] > 0
    assert m["candidate_not_worse"] == (m["pinball_candidate"] <= m["pinball_champion"])
    assert m["train_seconds"] == 1.0  # the injected timer, not the wall clock


def test_same_seed_gives_the_same_scores(run) -> None:
    dom, _cand, m = run
    _c2, m2 = retrain(dom, END, holdout_days=21, n_trials=2)
    for k in ("pinball_candidate", "pinball_champion", "n_train", "candidate_version"):
        assert m2[k] == m[k]


def test_holdout_loss_rejects_an_empty_window(run) -> None:
    dom, cand, _m = run
    with pytest.raises(ValueError):
        holdout_loss(cand, dom.all_days(), date(2030, 1, 1), date(2030, 1, 2))


def test_write_entry_local_and_artefact_loads(run, tmp_path: Path) -> None:
    _dom, cand, m = run
    folder = write_entry(LocalStore(tmp_path), cand, m)
    assert folder == "models/ml_power/2026-10-20"
    saved = json.loads((tmp_path / folder / "metrics.json").read_text())
    assert saved["artefact_sha256"] and saved["promoted"] is False
    loaded = joblib.load(tmp_path / folder / "model.joblib")
    assert loaded.version == cand.version
    assert "Recorded only" in (tmp_path / folder / "card.md").read_text()


def test_s3_store_puts_three_objects(run) -> None:
    class Fake:
        def __init__(self) -> None:
            self.calls: list[tuple[str, str]] = []

        def put_object(self, Bucket: str, Key: str, Body: bytes) -> None:
            self.calls.append((Bucket, Key))

    fake = Fake()
    _dom, cand, m = run
    write_entry(S3Store("b", client=fake), cand, m)
    assert sorted(k.rsplit("/", 1)[1] for _b, k in fake.calls) == [
        "card.md",
        "metrics.json",
        "model.joblib",
    ]
    assert {b for b, _k in fake.calls} == {"b"}
