"""T515: the tuning loop is deterministic, capped, logs crashes and scores the test once."""

from __future__ import annotations

import pytest

from arena.lab import autoresearch as ar

SPACE = {"depth": (1, 2, 3), "lr": (0.5, 1.0, 2.0), "wd": (0.0, 0.1)}
DEFAULT = {"depth": 2, "lr": 1.0, "wd": 0.0}


def fake(cfg: ar.Config) -> tuple[float, int]:
    if cfg["depth"] == 3 and cfg["lr"] == 2.0:
        raise RuntimeError("diverged")
    return 10 - cfg["depth"] + abs(cfg["lr"] - 1.0) + cfg["wd"], 1000 * cfg["depth"]


def test_the_proposer_is_deterministic_distinct_and_starts_at_the_default() -> None:
    a = ar.propose(SPACE, DEFAULT, seed=3, n=8)
    assert a == ar.propose(SPACE, DEFAULT, seed=3, n=8)
    assert a != ar.propose(SPACE, DEFAULT, seed=4, n=8)
    assert a[0] == DEFAULT and len({ar.config_hash(c) for c in a}) == 8


def test_trial_cap_crash_rows_and_keep_rule() -> None:
    trials = ar.run_search(SPACE, DEFAULT, fake, seed=0, max_trials=18)
    assert len(trials) == 18  # the whole grid, and never more than the cap
    assert any(t.status == "crash" and t.val_pinball is None for t in trials)
    kept = [t for t in trials if t.status == "keep"]
    assert kept[0].run_id == 0
    vals = [t.val_pinball for t in kept]
    assert vals == sorted(vals, reverse=True)  # every keep beats the best before it
    assert ar.best_trial(trials).config == {"depth": 3, "lr": 1.0, "wd": 0.0}
    assert len(ar.run_search(SPACE, DEFAULT, fake, seed=0, max_trials=5)) == 5


def test_the_test_period_can_be_used_only_once() -> None:
    once = ar.Once()
    once.use()
    with pytest.raises(ar.TestUsedTwice):
        once.use()


def test_log_and_chart() -> None:
    trials = ar.run_search(SPACE, DEFAULT, fake, seed=0, max_trials=6)
    tsv = ar.results_tsv(trials).splitlines()
    assert tsv[0].split("\t") == [
        "run_id",
        "config_hash",
        "val_pinball",
        "params",
        "seconds",
        "status",
        "description",
    ]
    assert len(tsv) == 7
    svg = ar.progress_svg(trials)
    assert svg.startswith("<svg") and "polyline" in svg and "<script" not in svg
