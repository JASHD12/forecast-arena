"""T583: "too early to tell" comes with the day of the 30th official batch, from the ledger."""

from datetime import date, timedelta

from arena.site.pages.results import readout_from


def test_the_day_comes_from_the_ledger_once_it_exists() -> None:
    days = [date(2026, 11, 1) + timedelta(days=i) for i in range(40)]
    assert readout_from(days, "2026-11-01", 30) == "2026-11-30"


def test_missed_days_move_the_estimate_later_and_earlier_batches_do_not_count() -> None:
    early = [date(2026, 10, 20)]  # rehearsal, before the start
    days = [date(2026, 12, 1), date(2026, 12, 2), date(2026, 12, 5)]  # two days missed
    # 3 official batches so far: 27 more at one a day after 5 December
    assert readout_from(early + days, "2026-12-01", 30) == "2027-01-01"


def test_no_start_no_day() -> None:
    assert readout_from([date(2026, 12, 1)], None) is None
    assert readout_from([], "2026-12-01", 30) == "2026-12-30"
