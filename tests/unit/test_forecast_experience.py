"""The homepage and verification trail only surface recorded information."""

from datetime import UTC, datetime, timedelta

from factories import B, forecast, question, resolution

from arena.clock import FixedClock
from arena.ledger import Ledger, layout
from arena.models import Void
from arena.site.build import build_site

CLOCK = FixedClock(datetime(2026, 11, 16, tzinfo=UTC))


def _build(tmp_path, ledger):
    return build_site(ledger, tmp_path / "site", CLOCK, tmp_path / "content").out_dir


def test_disagreement_is_latest_eligible_and_replay_uses_real_outcome(tmp_path) -> None:
    led = Ledger(tmp_path / "l")
    past = question()
    today = B + timedelta(days=1)
    first, widest = question("first", today), question("widest", today)
    later = question(batch=today + timedelta(days=1))
    led.append(layout.questions_path(B), [past])
    led.append(layout.forecasts_path(B), [forecast(past, "ml", 0), forecast(past, "agent", 1)])
    led.append(layout.resolutions_path(today), [resolution(past)])
    led.append(layout.questions_path(today), [first, widest])
    led.append(
        layout.forecasts_path(today),
        [
            forecast(first, "ml", 0.3),
            forecast(first, "agent", 0.5),
            forecast(widest, "ml", 0.2),
            forecast(widest, "agent", 0.9),
        ],
    )
    led.append(layout.questions_path(later.batch_date), [later])
    out = _build(tmp_path, led)
    home = (out / "index.html").read_text()
    pending, replay = home.split('id="example-1"')
    assert f"{widest.question_id}.html#verify-forecast" in pending
    assert 'data-y=""' in pending and "70.0 percentage points" in pending
    assert "No score yet" in pending
    assert f"{past.question_id}.html#verify-forecast" in replay
    assert 'data-y="1"' in replay and "Observed · YES" in replay
    assert "0.980" in replay  # p = 0 clipped to .01 for scoring
    assert str(B) in replay and "Historical replay" in replay
    proof = (out / "questions" / f"{past.question_id}.html").read_text()
    assert 'id="verify-forecast"' in proof and 'id="forecast-scores"' in proof
    for path in (
        layout.questions_path(B),
        layout.forecasts_path(B),
        layout.resolutions_path(today),
    ):
        assert f"/blob/ledger/{path}" in proof
    assert f"/blob/ledger/{layout.resolutions_path(B)}" not in proof
    assert "2026-11-12T07:30:00" in proof and "2026-11-12T09:30:00" in proof
    assert "a" * 64 in proof and "No batch seal recorded" in proof
    assert "No score available" in (out / "questions" / f"{widest.question_id}.html").read_text()


def test_voids_and_forecasts_on_the_cutoff_are_ineligible(tmp_path) -> None:
    led = Ledger(tmp_path / "l")
    missing, late = question("missing"), question("late")
    led.append(layout.questions_path(B), [missing, late])
    led.append(
        layout.forecasts_path(B),
        [
            forecast(missing),
            forecast(missing, "agent", 0.8),
            forecast(late),
            forecast(late, "agent", 0.2, early=0),
        ],
    )
    led.append(
        layout.resolutions_path(B),
        [
            Void(
                question_id=missing.question_id,
                reason_code="source_missing",
                voided_at=missing.resolve_after,
            )
        ],
    )
    out = _build(tmp_path, led)
    home = (out / "index.html").read_text()
    assert "Waiting for competing forecasts" in home and 'class="fa-demo"' not in home
    assert (
        "Excluded from scoring" in (out / "questions" / f"{missing.question_id}.html").read_text()
    )
    assert "Outside the lock" in (out / "questions" / f"{late.question_id}.html").read_text()


def test_archive_keeps_even_the_last_page_available_without_javascript(tmp_path) -> None:
    led = Ledger(tmp_path / "l")
    questions = [question(f"region{i}") for i in range(52)]
    led.append(layout.questions_path(B), questions)
    led.append(layout.resolutions_path(B), [resolution(questions[0], outcome=0)])
    out = _build(tmp_path, led)
    for name in ("index.html", "topic-power.html"):
        archive = (out / "questions" / name).read_text()
        assert 'id="qsearch"' in archive and 'aria-label="Go to page"' in archive
        assert archive.count('<li data-state="open">') == 51
        assert archive.count('<li data-state="answered">') == 1
        assert all(f'href="{q.question_id}.html"' in archive for q in questions)


def test_standings_compare_shared_official_questions_only(tmp_path) -> None:
    led = Ledger(tmp_path / "l")
    led.write_raw(layout.OFFICIAL_START_PATH, b'{"official_start":"2026-11-13"}')
    earlier = question()
    today = question(batch=B + timedelta(days=1))
    for q in (earlier, today):
        led.append(layout.questions_path(q.batch_date), [q])
        led.append(
            layout.forecasts_path(q.batch_date),
            [
                forecast(q, fid, 0.9 if q is earlier else 0.2)
                for fid in ("ml", "agent", "base_rate", "llm_context")
            ],
        )
        led.append(layout.resolutions_path(q.batch_date), [resolution(q)])
    home = (_build(tmp_path, led) / "index.html").read_text()
    standings = home.split('<aside class="fa-standings"', 1)[1].split("</aside>", 1)[0]
    assert 'class="st-scope">official' in standings
    assert "too early to tell" in standings and "95% day-block intervals" in standings
    assert standings.count("<strong>0.640</strong>") == 4  # only the second day counts
    assert "0.010" not in standings
