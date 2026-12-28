"""T638: the registered live comparison (`lab/prereg/live-agents-comparison.md`)."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from arena.analytics import live_agents as la
from arena.forecasters.catalog import CORE_FORECASTERS, EXPERIMENTAL_FORECASTERS
from arena.models import Forecast, Question, Resolution, Skip
from arena.scoring.core import Record, scored_forecasts

START = date(2026, 11, 23)
CHEAP = {"input_tokens": 1000, "output_tokens": 100}
PAID = {"provider": "anthropic", "model": "claude-haiku-5-5"}
PER_DAY = 10


def _forecast(qid: str, fid: str, p: float, version: str = "v1", **meta: Any) -> Forecast:
    return Forecast.model_construct(
        question_id=qid,
        forecaster_id=fid,
        forecaster_version=version,
        probability=p,
        meta=meta,
    )


def _record(
    days: int,
    *,
    silent: tuple[int, ...] = (),
    unanswered: tuple[int, ...] = (),
    new_version_on: int | None = None,
    tokens: dict[str, int] | None = None,
) -> Record:
    """`good` is sharp; `twin` answers exactly like `agent`; both and `agent` are paid models."""
    rng = np.random.default_rng(3)
    rec = Record({}, {}, {}, [], [])
    for d in range(days):
        day = START + timedelta(days=d)
        for k in range(PER_DAY):
            topic = ("power", "weather")[k % 2]
            qid = f"{topic}-{day}-{k}"
            rec.questions[qid] = Question.model_construct(
                question_id=qid, domain=topic, batch_date=day
            )
            y = int(rng.random() < 0.5)
            if d not in unanswered:
                rec.resolutions[qid] = Resolution.model_construct(question_id=qid, outcome=y)
            rec.forecasts += [_forecast(qid, "ml", 0.8 if y else 0.2)]
            rec.forecasts += [_forecast(qid, "base_rate", 0.5)]
            if d in silent:
                continue
            noise = float(rng.uniform(0.2, 0.8))
            version = "v2" if new_version_on is not None and d >= new_version_on else "v1"
            rec.forecasts += [
                _forecast(qid, "agent", noise, **PAID, usage=CHEAP),
                _forecast(qid, "twin", noise, version, **PAID, usage=tokens or CHEAP),
                _forecast(qid, "good", 0.9 if y else 0.1, **PAID, usage=tokens or CHEAP),
            ]
    rec.scored = scored_forecasts(rec)
    return rec


def _judge(rec: Record, fid: str) -> dict[str, Any]:
    return la.judge(rec, fid, la.own_window(rec, START, fid))


def test_no_score_before_every_window_is_complete() -> None:
    out = la.comparison(_record(29), START, ("good", "twin"))
    assert out["status"] == "pending" and "results" not in out
    assert out["windows"]["good"]["official_days"] == 29
    # one forecaster that is ready does not show its result while another is not
    late = la.comparison(_record(35, new_version_on=10), START, ("good", "twin"))
    assert late["windows"]["good"]["complete"] and not late["windows"]["twin"]["complete"]
    assert late["status"] == "pending" and "results" not in late


def test_an_incomplete_window_cannot_be_judged() -> None:
    rec = _record(29)
    with pytest.raises(ValueError, match="not complete"):
        _judge(rec, "good")


def test_outage_days_do_not_count() -> None:
    w = la.own_window(_record(32, silent=(5, 6)), START, "good")
    assert w.complete and w.days[-1] == START + timedelta(days=31)
    assert START + timedelta(days=5) not in w.days
    assert len(la.own_window(_record(31, silent=(5, 6)), START, "good").days) == 29


def test_a_new_version_restarts_the_window() -> None:
    w = la.own_window(_record(33, new_version_on=4), START, "twin")
    assert (w.version, len(w.days)) == ("v2", 29)
    assert w.days[0] == START + timedelta(days=4)


def test_later_days_and_later_versions_do_not_move_a_complete_window() -> None:
    first = la.own_window(_record(30), START, "twin")
    assert first == la.own_window(_record(45), START, "twin")
    assert first == la.own_window(_record(45, new_version_on=30), START, "twin")


def test_a_day_that_waits_for_answers_keeps_the_window_open() -> None:
    # day 12 has no answer yet: 30 other days are answered, but day 12 may still count
    w = la.own_window(_record(31, unanswered=(12,)), START, "good")
    assert len(w.days) == 30 and w.waiting == PER_DAY and not w.complete


def test_a_better_and_an_equal_forecaster_get_the_right_verdict() -> None:
    out = la.comparison(_record(30), START, ("good", "twin"))
    good, twin = out["results"]
    assert good["H-L1"] and good["H-L2"] and good["H-L4"] and good["meets_exception"]
    assert not twin["H-L1"] and not twin["H-L2"] and not twin["meets_exception"]
    overall = {c["reference"]: c for c in twin["comparisons"] if c["slice"] == "overall"}
    assert overall["agent"]["diff"] == 0 and overall["agent"]["label"] == "no difference shown"
    assert overall["ml"]["label"] == "worse" and overall["agent"]["n"] == 30 * PER_DAY
    topics = {c["slice"] for c in twin["comparisons"]}
    assert topics == {"overall", "power", "weather"}


def test_cost_above_one_and_a_half_times_the_agent_fails() -> None:
    limit = {"input_tokens": 1500, "output_tokens": 150}
    assert _judge(_record(30, tokens=limit), "good")["H-L4"]
    over = _judge(_record(30, tokens={"input_tokens": 1600, "output_tokens": 150}), "good")
    assert over["H-L1"] and not over["H-L4"] and not over["meets_exception"]


def test_a_core_forecaster_stopped_by_the_budget_fails_the_cost_rule() -> None:
    rec = _record(30)
    qid = next(iter(rec.questions))
    rec.skips.append(
        Skip.model_construct(
            question_id=qid, forecaster_id="llm_context", reason_code="budget_exhausted"
        )
    )
    out = _judge(rec, "good")
    assert out["core_budget_skips"] == 1 and not out["H-L4"]


def test_a_missing_price_or_token_count_is_an_error_not_a_zero() -> None:
    with pytest.raises(ValueError, match="no price or no token count"):
        la.forecast_cost(_forecast("q", "x", 0.5, provider="anthropic", model="unknown", usage={}))
    with pytest.raises(ValueError, match="no price or no token count"):
        la.forecast_cost(_forecast("q", "x", 0.5, **PAID))
    assert la.forecast_cost(_forecast("q", "x", 0.5, provider="llama_cpp", model="m")) == 0
    assert la.forecast_cost(_forecast("q", "bandit_hedge", 0.5)) == 0


def test_the_fixed_lists_match_the_catalog() -> None:
    assert set(la.CORE) == CORE_FORECASTERS
    assert set(la.COMPARED) <= EXPERIMENTAL_FORECASTERS
    assert len(la.RETIRING) == 6


def test_the_card_shows_every_verdict_from_the_result(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2] / "scripts"))
    import live_agents as script

    out = la.comparison(_record(30), START, ("good", "twin"))
    text = script.render({"ledger_commit": "abc1234", **out})
    good = next(line for line in text.splitlines() if line.startswith("| `good` | 2026"))
    twin = next(line for line in text.splitlines() if line.startswith("| `twin` | 2026"))
    assert good.endswith("| 1.00 | met | met | met |")
    assert twin.endswith("| 1.00 | not met | not met | met |")
    assert "| `twin` | `ml` | power | 150 |" in text and "`good`: none" in text
