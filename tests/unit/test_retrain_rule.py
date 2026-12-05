"""T281b: the monthly retrain rule of lab/prereg/qlora-retrain.md, as pure functions."""

from datetime import date

from arena.lab import retrain as rt


def test_due_only_28_days_after_the_live_cut() -> None:
    cut = date(2026, 10, 31)
    assert not rt.is_due(cut, date(2026, 11, 27))
    assert rt.is_due(cut, date(2026, 11, 28))


def test_windows_follow_rule_two() -> None:
    w = rt.windows(date(2026, 11, 30))
    assert w.train_end == date(2026, 10, 1)
    assert w.validation == (date(2026, 10, 2), date(2026, 10, 31))
    assert w.held_out == (date(2026, 11, 1), date(2026, 11, 30))
    assert w.validation[1] < w.held_out[0]  # no overlap between fitting and judging


def _days(n: int) -> list[date]:
    return [date(2026, 11, 1 + i % 28) for i in range(n)]


def test_better_candidate_is_promoted_and_worse_is_kept() -> None:
    days, y = _days(56), [i % 2 for i in range(56)]
    live = [0.5] * 56
    sharp = [0.8 if v else 0.2 for v in y]
    blunt = [0.2 if v else 0.8 for v in y]
    up = rt.decide(days, live, sharp, y)
    down = rt.decide(days, live, blunt, y)
    assert up.promote and up.difference is not None and up.difference.estimate < 0
    assert not down.promote and "keep" in down.reason
    assert not rt.decide([], [], [], []).promote
