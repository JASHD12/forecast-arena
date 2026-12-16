"""T442: the `llm_own` library (prompt, rewards, splits, locked teacher, promote-or-keep)."""

from __future__ import annotations

import inspect
from datetime import UTC, date, datetime

import pytest
from test_vision_render import CASES

from arena.forecasters.own import own_features as feat
from arena.forecasters.own import own_reward as rw
from arena.lab import own_dataset as ds
from arena.lab import own_promote as pr
from arena.lab import own_teacher as tc
from arena.scoring.core import Record

ASOF = datetime(2026, 11, 12, 6, tzinfo=UTC)
Q, CTX = CASES["power"]
EST = {
    "probability": 0.41,
    "inputs": {
        "distance_in_sd": 1.25,
        "latest_day_value": 130.0,
        "day_to_day_sd": 20.0,
        "latest_day_weekday": "Wednesday",
        "target_weekday": "Thursday",
    },
}


def _prompt(**kw):
    return feat.build_prompt(Q, CTX, ASOF, p_ml=0.37, base_rate=0.5, estimate=EST, **kw)


def test_the_prompt_carries_the_digested_numbers_and_is_deterministic():
    p = _prompt(peers={"agent": 0.4, "base_rate": 0.5})
    assert "ML model probability of YES: 0.370" in p
    assert "standard deviations: 1.250" in p and "Wednesday" in p and "agent 0.40" in p
    assert p == _prompt(peers={"base_rate": 0.5, "agent": 0.4})  # sorted, so order-free


def test_each_block_can_be_switched_off_for_the_ablations():
    off = feat.Features(ml=False, peers=False, digested=False, memory=False)
    p = feat.build_prompt(
        Q, CTX, ASOF, p_ml=0.37, base_rate=0.5, estimate=EST, peers={"agent": 0.4}, features=off
    )
    assert "0.370" not in p and "standard deviations" not in p and "agent 0.40" not in p


def test_the_prompt_builder_has_no_outcome_input():
    names = set(inspect.signature(feat.build_prompt).parameters)
    assert not {"outcome", "resolution", "answer", "label"} & names


def test_reward_is_minus_brier_with_a_format_bonus_and_a_worst_case_for_bad_replies():
    good = rw.reward(0.9, 1, valid=True)
    assert good == pytest.approx(-0.01 + 0.05)
    assert rw.reward(0.9, 0, valid=True) < good
    assert rw.reward(None, 1, valid=False) <= -1.0
    assert rw.reward(0.9, 1, valid=True, tokens=256) < good  # length penalty


def test_soft_target_mixes_outcome_and_ml_and_ignores_a_locked_teacher():
    assert rw.soft_target(1, 0.4, None, w_out=0.5) == pytest.approx(0.7)
    assert rw.soft_target(1, 0.4, 0.9, w_out=0.5, w_teacher=0.3) == pytest.approx(0.5 + 0.08 + 0.27)
    assert rw.soft_target(1, 0.4, None, w_out=0.5, w_teacher=0.3) == pytest.approx(0.7)
    with pytest.raises(ValueError):
        rw.soft_target(1, 0.4, 0.9, w_out=0.8, w_teacher=0.5)


def test_stack_layer_falls_back_to_ml_without_data_and_fits_on_validation():
    assert rw.fit_stack_layer([0.5] * 5, [0.6] * 5, [0, 1, 0, 1, 0]) == (0.0, 1.0, 0.0)
    assert rw.stack_layer(0.9, 0.3, (0.0, 1.0, 0.0)) == pytest.approx(0.3, abs=1e-6)
    pm = [0.8, 0.2] * 30
    out = [1, 0] * 30
    a, b, c = rw.fit_stack_layer(pm, [0.5] * 60, out)
    assert a > 0 and rw.stack_layer(0.8, 0.5, (a, b, c)) > 0.5


def _rows(days, p_ml=0.6):
    return [
        ds.Example(f"q{i}-{d}", "power", "mean_gt", d, i % 2, p_ml) for d in days for i in range(2)
    ]


def test_splits_are_by_whole_days_in_chronological_order():
    days = [date(2026, 11, d) for d in range(1, 21)]
    s = ds.split_by_days(_rows(days), val_start=date(2026, 11, 11), test_start=date(2026, 11, 16))
    assert max(r.batch_date for r in s.train) < min(r.batch_date for r in s.val)
    assert max(r.batch_date for r in s.val) < min(r.batch_date for r in s.test)
    assert len(s.train) + len(s.val) + len(s.test) == len(_rows(days))


def test_external_test_days_never_enter_train_or_validation():
    days = [date(2026, 11, d) for d in range(1, 21)]
    banned = frozenset({date(2026, 11, 3), date(2026, 11, 12)})
    s = ds.split_by_days(
        _rows(days),
        val_start=date(2026, 11, 11),
        test_start=date(2026, 11, 16),
        test_days_excluded=banned,
    )
    assert not {r.batch_date for r in (*s.train, *s.val)} & banned


def test_a_planted_future_row_is_caught():
    rows = _rows([date(2026, 11, 1), date(2026, 11, 20)])
    with pytest.raises(ValueError, match="on or after the cut"):
        ds.assert_before(rows, date(2026, 11, 10))
    bad = ds.Splits(tuple(_rows([date(2026, 11, 12)])), tuple(_rows([date(2026, 11, 12)])), ())
    with pytest.raises(ValueError, match="two splits"):
        ds.assert_no_leak(bad)


def test_hard_cases_get_more_weight_and_thresholds_come_from_the_models_quantiles():
    assert ds.hard_case_weight(0.9, 0) == 2.0  # ml wrong
    assert ds.hard_case_weight(0.55, 1) == 2.0  # near 50%
    assert ds.hard_case_weight(0.9, 1) == 1.0
    qs = [float(x) for x in range(100, 200, 10)]
    a, b = ds.threshold_levels(qs, 1), ds.threshold_levels(qs, 1)
    assert a == b and len(a) == 5 and set(a) <= set(qs)


def test_the_claude_teacher_is_locked_without_an_owner_decision():
    rec = Record({}, {}, {}, [], [])
    with pytest.raises(tc.ClaudeTeacherLocked):
        tc.extract_teacher_rows(rec, cut=date(2026, 12, 1))
    with pytest.raises(tc.ClaudeTeacherLocked):
        tc.extract_teacher_rows(rec, cut=date(2026, 12, 1), allow_claude_teacher=True)
    assert (
        tc.extract_teacher_rows(
            rec, cut=date(2026, 12, 1), allow_claude_teacher=True, decision_id="H62"
        )
        == []
    )
    assert (
        tc.code_rationale([("latest", "130"), ("target", "Thursday")])
        == "latest: 130. target: Thursday."
    )


def test_promote_or_keep_and_the_drift_alarm():
    assert pr.decide(0.20, 0.201).promote and not pr.decide(0.20, 0.205).promote
    assert pr.decide(None, 0.2).promote and not pr.decide(0.2, None).promote
    assert pr.version_name(date(2026, 12, 4)) == "llm_own-r1-d20261204"
    assert pr.drift_alarm([0.3] * 7, [0.2] * 7) and not pr.drift_alarm([0.3] * 6 + [0.1], [0.2] * 7)
    assert not pr.drift_alarm([0.3] * 3, [0.2] * 3)


# ---- T443: the forecaster, its artefact pin and its registration -------------------------------


def test_llm_own_skips_with_a_reason_when_the_model_is_missing():
    from arena.forecasters.llm_own import LLMOwn

    out = LLMOwn(None, None).forecast(Q, CTX, ASOF)
    assert out.reason_code == "model_missing" and "not published" in out.detail


class FakeScorer:
    model = "fake-own"

    def __init__(self, margin: float = 1.0, fail: bool = False):
        self._m, self.fail, self.seen = margin, fail, []

    def margin(self, system: str, user: str) -> float:
        from arena.llm.client import LLMError

        self.seen.append(user)
        if self.fail:
            raise LLMError("boom")
        return self._m


def _artefact(**kw):
    from arena.forecasters.own.own_artefact import OwnArtefact

    base = {
        "name": "qwen3.5-4b-own-r1",
        "url": "https://example.invalid/own.gguf",
        "sha256": "ab" * 32,
        "filename": "own.gguf",
        "yes_id": 1,
        "no_id": 2,
        "base_model": "Qwen/Qwen3.5-4B",
        "base_revision": "851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a",
        "licence": "Apache-2.0",
        "adapter_sha256": "cd" * 32,
        "run_id": "run1",
        "prereg_sha256": "ef" * 32,
        "stack": {"default": (0.5, 0.5, 0.0), "power": (1.0, 0.0, 0.0)},
    }
    base.update(kw)
    return OwnArtefact(**base)


def test_llm_own_ships_the_stacked_probability_and_records_its_inputs():
    from arena.forecasters.llm_own import LLMOwn
    from arena.models import Forecast

    ctx = {**CTX, "peer_forecasts": {"ml": 0.30, "base_rate": 0.5, "agent": 0.4}}
    sc = FakeScorer(margin=0.0)  # p_model = 0.5
    out = LLMOwn(sc, _artefact()).forecast(Q, ctx, ASOF)
    assert isinstance(out, Forecast) and out.forecaster_id == "llm_own"
    # power uses (1.0, 0.0, 0.0): the layer is the model's own probability
    assert out.probability == pytest.approx(0.5)
    assert out.meta["p_ml"] == pytest.approx(0.30) and out.meta["stack"] == [1.0, 0.0, 0.0]
    assert "ML model probability of YES: 0.300" in sc.seen[0] and "agent 0.40" in sc.seen[0]
    assert out.forecast_id.endswith("::llm_own") and "gguf-abababab" in out.forecaster_version


def test_llm_own_needs_an_ml_forecast_and_records_a_failed_call_as_a_skip():
    from arena.forecasters.llm_own import LLMOwn

    assert LLMOwn(FakeScorer(), _artefact()).forecast(Q, CTX, ASOF).reason_code == "not_sampled"
    ctx = {**CTX, "peer_forecasts": {"ml": 0.3}}
    out = LLMOwn(FakeScorer(fail=True), _artefact()).forecast(Q, ctx, ASOF)
    assert out.reason_code == "error" and "boom" in out.detail


def test_the_artefact_pin_refuses_a_licence_off_the_allow_list(tmp_path):
    import json
    from dataclasses import asdict

    from arena.forecasters.own.own_artefact import check_licence, load_own_artefact

    check_licence(_artefact())
    check_licence(_artefact(licence="MIT"))
    with pytest.raises(ValueError, match="not in"):
        check_licence(_artefact(licence="Gemma"))
    check_licence(_artefact(licence="Gemma", licence_decision_id="H63"))
    pin = tmp_path / "llm_own.json"
    pin.write_text(json.dumps({**asdict(_artefact(licence="Other"))}))
    with pytest.raises(ValueError):
        load_own_artefact(pin)
    assert load_own_artefact(tmp_path / "missing.json") is None


def test_the_committed_pin_if_any_has_an_allowed_licence():
    from arena.forecasters.own.own_artefact import DEFAULT_PATH, load_own_artefact

    art = load_own_artefact(DEFAULT_PATH)  # None until the owner has run the notebooks
    assert art is None or art.base_model.startswith("Qwen/")


def test_the_nothink_template_ends_with_an_empty_think_block():
    t = feat.TEMPLATES["chatml-nothink"]("sys", "usr")
    assert t.endswith("<|im_start|>assistant\n<think>\n\n</think>\n\n") and "usr" in t


# ---- T444/T445: corpus and the daily update ------------------------------------------------------


def test_the_corpus_refuses_items_on_or_after_the_cut():
    from pathlib import Path

    from arena.evals.golden import load
    from arena.lab import own_corpus as oc

    items, _ = load(Path("evals/golden/power-2026-10.jsonl"))
    cut = max(i.question.batch_date for i in items)
    texts = oc.build_corpus([i for i in items if i.question.batch_date < cut], cut)
    assert texts and all("Question:" in t for t in texts)
    with pytest.raises(ValueError, match="on or after the cut"):
        oc.build_corpus(items, cut)


def test_the_daily_update_reads_scores_and_decides():
    from arena.lab import own_update as ou
    from arena.scoring.core import Scored

    def s(fid, day, p, y):
        return Scored(f"q-{fid}-{day}", fid, "v", "power", day, p, y)

    days = [date(2026, 12, d) for d in range(1, 10)]
    rec = Record({}, {}, {}, [], [])
    rec.scored = [s("llm_own", d, 0.9, 0) for d in days] + [s("ml", d, 0.1, 0) for d in days]
    r = ou.report(rec, date(2026, 12, 10), candidate_brier=0.02)
    assert r.drift_alarm and r.own_window_brier == pytest.approx(0.81)
    assert r.decision.promote  # the candidate (0.02) is better than the current window (0.81)
    keep = ou.report(rec, date(2026, 12, 10), candidate_brier=0.95)
    assert not keep.decision.promote
    assert ou.report(Record({}, {}, {}, [], []), date(2026, 12, 10)).own_window_brier is None
