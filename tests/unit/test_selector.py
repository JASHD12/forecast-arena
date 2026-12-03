"""T430: the selector learns from resolved questions only, with the two-day lag (I3)."""

from datetime import date, timedelta

import pytest

from arena.lab.selector import (
    LAG_DAYS,
    MIN_CELL,
    Obs,
    current_table,
    fit,
    replay,
)

D0 = date(2026, 11, 1)


def _day(i: int) -> date:
    return D0 + timedelta(days=i)


def synthetic(days: int = 30, per_day: int = 4, flip_after: int | None = None) -> list[Obs]:
    """`good` is right, `bad` is wrong, `ml` is in between; same cell throughout."""
    rows = []
    for d in range(days):
        for k in range(per_day):
            qid = f"q{d}-{k}"
            y = (d + k) % 2
            good = 0.85 if y else 0.15
            bad = 0.15 if y else 0.85
            if flip_after is not None and d >= flip_after:
                good, bad = bad, good
            for f, p in (("good", good), ("bad", bad), ("ml", 0.5 + 0.2 * (y - 0.5))):
                rows.append(Obs(qid, f, "power", "mean_gt", _day(d), p, y))
    return rows


def test_selects_the_better_forecaster() -> None:
    obs = synthetic()
    m = fit(obs, _day(29))
    pick = m.select("power", "mean_gt", {"good": 0.9, "bad": 0.1, "ml": 0.5})
    assert pick is not None and pick.forecaster == "good" and pick.level == "cell"
    assert pick.n >= MIN_CELL
    rank = m.ranking("power", "mean_gt")
    assert rank[0]["forecaster"] == "good" and rank[-1]["forecaster"] == "bad"


def test_walk_forward_beats_ml_on_a_stable_signal() -> None:
    out = replay(synthetic())
    assert out, "no replayed questions"
    sel = sum((r.arms["select"] - r.outcome) ** 2 for r in out) / len(out)
    ml = sum((r.arms["ml"] - r.outcome) ** 2 for r in out) / len(out)
    assert sel < ml
    # the earliest days have nothing to learn from and are not scored
    assert min(r.day for r in out) >= _day(LAG_DAYS)


def test_a_planted_future_outcome_changes_nothing() -> None:
    obs = synthetic(flip_after=20)
    day = _day(21)  # the flip is visible from day 20; with the lag it must not reach day 21's fit
    before = fit(obs, day).ranking("power", "mean_gt")
    tampered = [
        Obs(
            o.question_id,
            o.forecaster_id,
            o.domain,
            o.template,
            o.batch_date,
            o.probability,
            1 - o.outcome,
        )
        if o.batch_date > day - timedelta(days=LAG_DAYS)
        else o
        for o in obs
    ]
    assert fit(tampered, day).ranking("power", "mean_gt") == before
    # and the rows of the lag window itself are excluded
    assert all(r["n"] <= (21 - LAG_DAYS + 1) * 4 for r in before)


def test_unknown_cell_falls_back_to_domain_then_ml() -> None:
    obs = synthetic(days=12)
    m = fit(obs, _day(11))
    pick = m.select("power", "other_template", {"good": 0.9, "ml": 0.5})
    assert pick is not None and pick.level == "domain" and pick.forecaster == "good"
    empty = fit([], _day(11))
    fb = empty.select("power", "mean_gt", {"ml": 0.4, "x": 0.9})
    assert fb is not None and fb.forecaster == "ml" and fb.level == "fallback"
    assert empty.select("power", "mean_gt", {"x": 0.9}) is None


def test_blend_leans_on_the_better_forecaster_and_stays_in_range() -> None:
    m = fit(synthetic(), _day(29))
    p = m.blend("power", "mean_gt", {"good": 0.9, "bad": 0.1, "ml": 0.5})
    assert p is not None and p > 0.7
    assert fit([], _day(3)).blend("power", "mean_gt", {"a": 0.2, "b": 0.4}) == pytest.approx(0.3)


def test_pool_limits_the_fit_and_combiners_are_not_in_it() -> None:
    obs = synthetic()
    m = fit(obs, _day(29), pool=("ml", "bad"))
    assert set(m.domain["power"]) == {"ml", "bad"}
    tbl = current_table(obs, _day(29), pool=("ml", "good"))
    cell = tbl["cells"]["power/mean_gt"]
    assert cell["ranking"][0]["forecaster"] == "good" and cell["questions"] > 0
