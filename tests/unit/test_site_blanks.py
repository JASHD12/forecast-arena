"""T651: a value missing from a template must fail here, never reach a page as a blank."""

from __future__ import annotations

import itertools
import re
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest
from jinja2 import Undefined

from arena.clock import FixedClock
from arena.domains.chart_data import ChartData
from arena.ledger.store import Ledger
from arena.naming import FORECASTER_NAMES
from arena.site import build
from arena.site.charts import DAY_CHAR, RACE_NARROW, RACE_WIDE, race_svg
from arena.site.qchart import series_svg

ROOT = Path(__file__).resolve().parents[2]


class Loud(Undefined):
    """May be tested ("is defined", "if x"), but not printed."""

    def __str__(self) -> str:
        self._fail_with_undefined_error()
        return ""


def test_no_page_prints_a_missing_value(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    plain = build._env

    def loud(today: date | None = None):
        env = plain(today)
        env.undefined = Loud
        return env

    monkeypatch.setattr(build, "_env", loud)
    res = build.build_site(
        Ledger(tmp_path / "l"),
        tmp_path / "site",
        FixedClock(datetime(2026, 11, 13, tzinfo=UTC)),
        ROOT / "site_content",
        evals_dir=ROOT / "evals" / "results",
        models_dir=ROOT / "docs" / "models",
    )
    de = (res.out_dir / "de.html").read_text(encoding="utf-8")
    assert de.count("<h3>Data Science</h3>") == 1
    for page in (res.out_dir / "lab").glob("*.html"):
        assert ".items()" not in page.read_text(encoding="utf-8"), page.name


def test_day_labels_of_forty_days_do_not_touch() -> None:
    days = [(date(2026, 11, 20) + timedelta(days=i)).isoformat() for i in range(40)]
    out = race_svg({"ml": [(d, 0.2) for d in days]}, FORECASTER_NAMES, days)
    for svg, layout in zip(out.split("<svg")[1:], (RACE_WIDE, RACE_NARROW), strict=True):
        found = re.findall(r'x="([\d.]+)" y="\d+" text-anchor="middle">(\d+ \w{3})<', svg)
        ends = [(float(x), DAY_CHAR * len(t) / 2) for x, t in found]
        assert len(ends) >= 4 and found[0][1] == "20 Nov" and found[-1][1] == "29 Dec"
        assert all(a + ha < b - hb for (a, ha), (b, hb) in itertools.pairwise(ends))
        assert ends[0][0] - ends[0][1] >= 0 and ends[-1][0] + ends[-1][1] <= layout[0]


def test_large_numbers_fit_left_of_the_chart() -> None:
    days = [(date(2026, 11, 20) + timedelta(days=i)).isoformat() for i in range(40)]
    cd = ChartData(
        "Views", "views", [("views", [(d, 1_500_000.0 + i) for i, d in enumerate(days)])]
    )
    cd.series[0][1][0] = (days[0], 10_000.0)
    ticks = re.findall(
        r'class="tick" x="([\d.]+)" y="[\d.]+" text-anchor="end">([\d,]+)<', series_svg(cd)
    )
    assert any(len(t) > 8 for _, t in ticks)
    assert all(float(x) >= 6.4 * len(t) for x, t in ticks)
