"""T444b: the `llm_own` training files are leak-free, deterministic and carry the live prompt."""

from __future__ import annotations

import itertools
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest
from test_vision_render import CASES

from arena.evals.golden import GoldenItem
from arena.forecasters.own.own_features import TRAIN_FEATURES, Features
from arena.lab import own_export as ex
from arena.lab import own_replay as rp

Q0, CTX = CASES["power"]


def _item(day: date, n: int, outcome: int = 1) -> GoldenItem:
    q = Q0.model_copy(
        update={"question_id": f"power-q{n}-{day}", "batch_date": day, "target_date": day}
    )
    asof = datetime(day.year, day.month, day.day, 5, 30, tzinfo=UTC)
    return GoldenItem(asof, q, CTX, outcome, 0.5)


def _history() -> list[GoldenItem]:
    return [_item(date(2026, 5, 1) + timedelta(days=i), i, i % 2) for i in range(160)]


def _export(history: list[GoldenItem], frozen: list[GoldenItem]) -> ex.Export:
    ml = {
        i.question.question_id: 0.3 + 0.4 * ((n // 2) % 2) for n, i in enumerate(history + frozen)
    }
    return ex.build_export(
        history,
        frozen,
        ml,
        val_start=date(2026, 7, 1),
        test_start=date(2026, 10, 1),
    )


def test_splits_are_by_day_and_the_frozen_test_days_never_train() -> None:
    hist = _history()
    frozen = [_item(date(2026, 6, 10), 900), _item(date(2026, 10, 20), 901)]
    exp = _export(hist, frozen)
    days = {k: {r["batch_date"] for r in exp.rows[k]} for k in ("sft", "val", "test")}
    assert max(days["sft"]) < "2026-07-01" <= min(days["val"]) and max(days["val"]) < "2026-10-01"
    assert not days["sft"] & days["val"]
    assert "2026-06-10" not in days["sft"]  # a frozen test day is removed from training
    assert {r["id"] for r in exp.rows["test"]} == {i.question.question_id for i in frozen}
    assert not {r["id"] for r in exp.rows["sft"]} & {r["id"] for r in exp.rows["test"]}


def test_history_after_the_test_start_is_not_used() -> None:
    exp = _export(_history(), [])
    seen = {r["batch_date"] for k in ("sft", "val") for r in exp.rows[k]}
    assert max(seen) < "2026-10-01"


def test_the_corpus_stops_before_the_validation_start_and_holds_no_outcome_text() -> None:
    exp = _export(_history(), [])
    assert exp.rows["corpus"] and len(exp.rows["corpus"]) == len(exp.rows["sft"])
    assert all("outcome" not in r["text"].lower() for r in exp.rows["corpus"])


def test_rows_carry_the_live_prompt_with_ml_and_without_peers_or_memory() -> None:
    row = _export(_history(), []).rows["sft"][0]
    assert "ML model probability of YES: " in row["prompt"]
    assert "Other forecasters" not in row["prompt"] and "Track record" not in row["prompt"]
    assert TRAIN_FEATURES == Features(True, False, True, False)


def test_rl_holds_only_the_hard_cases() -> None:
    exp = _export(_history(), [])
    assert exp.rows["rl"] and all(r["weight"] > 1.0 for r in exp.rows["rl"])
    assert len(exp.rows["rl"]) < len(exp.rows["sft"])


def test_an_item_without_an_ml_probability_is_dropped_and_counted_not_filled() -> None:
    hist = _history()
    ml = {i.question.question_id: 0.4 for i in hist[1:]}
    exp = ex.build_export(hist, [], ml, val_start=date(2026, 7, 1), test_start=date(2026, 10, 1))
    assert exp.dropped["history_without_ml"] == 1
    assert hist[0].question.question_id not in {r["id"] for r in exp.rows["sft"]}


def test_two_exports_are_byte_identical_and_read_back(tmp_path: Path) -> None:
    exp = _export(_history(), [_item(date(2026, 10, 20), 901)])
    a = ex.write_all(exp, tmp_path / "a")
    b = ex.write_all(exp, tmp_path / "b")
    assert a == b and set(a["files"]) == set(ex.FILES)
    assert (tmp_path / "a" / "sft.jsonl.gz").read_bytes() == (
        tmp_path / "b" / "sft.jsonl.gz"
    ).read_bytes()
    back = ex.read_rows(tmp_path / "a" / "val.jsonl.gz")
    assert len(back) == a["files"]["val"]["rows"] > 0
    assert a["features_revision"] and a["dropped"] == {
        "history_without_ml": 0,
        "test_without_ml": 0,
    }


def test_a_corpus_row_on_or_after_the_cut_is_refused() -> None:
    from arena.lab import own_corpus

    with pytest.raises(ValueError):
        own_corpus.build_corpus([_item(date(2026, 7, 1), 5)], date(2026, 7, 1))


def test_the_walk_forward_model_is_fitted_only_on_earlier_days() -> None:
    fitted: list[date] = []

    class M:
        def __init__(self, end: date) -> None:
            self.train_end = end

        def probability(self, q, ctx) -> float:  # type: ignore[no-untyped-def]
            return 0.5

    def fit(end: date) -> M:
        fitted.append(end)
        return M(end)

    items = _history()
    out = rp.walk_forward(items, fit, retrain_days=30)
    assert len(out) == len(items) and fitted == sorted(fitted)
    first_day = {i.question.question_id: i.question.batch_date for i in items}
    for end in fitted:
        assert end < max(first_day.values())
    assert fitted[0] == items[0].question.batch_date - timedelta(days=1)
    assert all(b - a >= timedelta(days=30) for a, b in itertools.pairwise(fitted))


def test_days_of_the_unsampled_rest_of_a_frozen_file_stay_out_of_training() -> None:
    hist = _history()
    ml = {i.question.question_id: 0.4 for i in hist}
    exp = ex.build_export(
        hist,
        [],
        ml,
        val_start=date(2026, 7, 1),
        test_start=date(2026, 10, 1),
        excluded_days=frozenset({date(2026, 5, 3)}),
    )
    assert "2026-05-03" not in {r["batch_date"] for r in exp.rows["sft"]}
