"""T616: the site is correct in the hours between the next questions and their forecasts.

The evening run publishes tomorrow's questions; their forecasts follow after midnight UTC. In
between, the home page and Ask show the newest batch that has been answered."""

from __future__ import annotations

import json
import re
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

from factories import B, forecast, question, resolution

from arena.clock import FixedClock
from arena.ledger import Ledger, layout
from arena.site.build import build_site

DIST = {
    "kind": "quantiles",
    "stat": "mean",
    "levels": [0.1, 0.5, 0.9],
    "values": [60.0, 80.0, 100.0],
    "platt": None,
    "unit": "EUR/MWh",
}
EVENING = datetime(B.year, B.month, B.day, 21, tzinfo=UTC)


def _text(page: Path) -> str:
    """The visible text of a page (dates are wrapped in tags against line breaks)."""
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", page.read_text()))


def _build(tmp_path: Path, now: datetime, answered: bool = True) -> Path:
    led = Ledger(tmp_path / "l")
    before, today, tomorrow = (question(batch=B + timedelta(days=d)) for d in (-1, 0, 1))
    start = {"official_start": before.batch_date.isoformat()}
    led.write_raw(layout.OFFICIAL_START_PATH, json.dumps(start).encode())
    for q in (before, today, tomorrow):
        led.append(layout.questions_path(q.batch_date), [q])
    if answered:
        ml = forecast(today, "ml", 0.62).model_copy(update={"meta": {"dist": DIST}})
        led.append(layout.forecasts_path(before.batch_date), [forecast(before)])
        led.append(layout.forecasts_path(B), [forecast(today, "base_rate", 0.41), ml])
        led.append(layout.resolutions_path(B), [resolution(before)])
    return build_site(led, tmp_path / "site", FixedClock(now), tmp_path / "content").out_dir


def test_evening_shows_the_answered_batch_and_announces_the_next_one(tmp_path: Path) -> None:
    out = _build(tmp_path, EVENING)
    home = _text(out / "index.html")
    assert f"Questions for {B:%a} {B.day} {B:%b}" in home and "62.0%" in home and "41.0%" in home
    assert "1 question for Fri 13 Nov is already published" in home
    assert "No forecaster has answered yet" not in home and "were locked for today" not in home
    archive = _text(out / "questions" / "index.html")  # yesterday's results (T659)
    assert "Wednesday 11 November 2026 · 1 of 1 answered" in archive


def test_evening_estimates_come_from_the_answered_batch(tmp_path: Path) -> None:
    pack = json.loads((_build(tmp_path, EVENING) / "chat" / "pack.json").read_text())
    (est,) = pack["estimates"]
    assert est["batch"] == B.isoformat() and est["domain"] == "power" and est["dist"] == DIST


def test_the_current_record_is_never_called_a_rehearsal(tmp_path: Path) -> None:
    out = _build(tmp_path, EVENING)
    status = json.loads((out / "chat" / "pack.json").read_text())["status"]
    assert status.startswith(f"Official record since {B - timedelta(days=1)}")
    assert "clean days" not in status
    for page in out.glob("*.html"):
        assert "clean days in a row so far" not in page.read_text(), page.name


def test_a_missed_batch_is_said_once_its_lock_has_passed(tmp_path: Path) -> None:
    tomorrow = B + timedelta(days=1)
    after_lock = datetime(tomorrow.year, tomorrow.month, tomorrow.day, 10, tzinfo=UTC)
    home = _text(_build(tmp_path, after_lock) / "index.html")
    assert "No forecasts were locked for today" in home and "already published" not in home
    assert f"Questions for {B:%a} {B.day} {B:%b}" in home


def test_a_new_record_without_any_forecast_shows_its_questions(tmp_path: Path) -> None:
    home = _text(_build(tmp_path, EVENING, answered=False) / "index.html")
    assert "No forecaster has answered yet" in home and "already published" not in home


def test_phase_line_states_a_fixed_start() -> None:
    from types import SimpleNamespace as NS

    from arena.site.shaping import phase_line

    line = phase_line(NS(existing="2026-11-23", streak=0, rule=None), 5, date(2026, 11, 23), "x")
    assert line.startswith("Official record since 2026-11-23") and "0 of 5" not in line
