from datetime import UTC, date, datetime, timedelta

from factories import B, forecast, question

from arena.ledger import Ledger, layout
from arena.models import Evidence, Resolution, RunManifest, Skip, canonical_json
from arena.ops.health import CallDay
from arena.scoring.core import load
from arena.site.ops_status import (
    llm_usage,
    missed_days,
    parse_failures,
    recent_days,
    source_freshness,
)


def _led(tmp_path) -> Ledger:
    led = Ledger(tmp_path)
    led.append(layout.questions_path(B), [question()])
    return led


def test_missed_days_counts_unsealed_days_before_today(tmp_path) -> None:
    led = _led(tmp_path)
    led.write_raw(layout.batch_seal_path(B), b"{}\n")
    assert missed_days(led, B) == []  # today is never "missed" yet
    assert missed_days(led, B + timedelta(days=3)) == [B + timedelta(days=1), B + timedelta(days=2)]
    assert missed_days(Ledger(tmp_path / "empty"), B) == []


def test_the_last_days_name_what_went_wrong(tmp_path) -> None:
    led = _led(tmp_path)
    t = datetime.combine(B + timedelta(days=1), datetime.min.time(), tzinfo=UTC)
    run = {"batch_date": B, "started_at": t, "ended_at": t, "code_sha": "0" * 40}
    runs = [
        RunManifest(run_id="a", job="resolve", status="failed", **run),
        RunManifest(run_id="b", job="weekly", status="failed", dry_run=True, **run),
        RunManifest(run_id="c", job="morning", status="ok", **run),
    ]
    days = recent_days(led, runs, [B], B + timedelta(days=2))
    # newest first, a dry run does not count, nothing before the first day of the ledger
    assert days == [
        (B + timedelta(days=1), "a resolve run failed"),
        (B, "no forecasts were locked in"),
    ]
    # a day without AI forecasts is not a good day, even when every job ran
    out_of_credit = CallDay(batch=B, attempts=92, failed=92, cause="credit")
    fine = CallDay(batch=B + timedelta(days=1), attempts=92, failed=1, cause=None)
    days = recent_days(led, [], [], B + timedelta(days=2), calls=[out_of_credit, fine])
    assert days[0][1] == "" and days[1] == (B, "92 of 92 AI forecasts are missing")


def test_llm_usage_sums_manifests_per_day(tmp_path) -> None:
    led = _led(tmp_path)
    t = datetime.combine(B, datetime.min.time(), tzinfo=UTC) + timedelta(hours=5)
    for n, req in ((1, 2), (2, 3)):
        m = RunManifest(
            run_id=f"m{n}",
            job="morning",
            batch_date=B,
            started_at=t,
            ended_at=t,
            code_sha="0" * 40,
            status="ok",
            dry_run=False,
            llm_usage={"requests": req, "input_tokens": 100 * req, "output_tokens": 10 * req},
        )
        led.write_raw(f"runs/{B:%Y/%m/%d}-morning-{n}.json", canonical_json(m).encode())
    today = llm_usage(led, B, days=2)
    assert today[0].day == B and today[0].requests == 5 and today[0].total == 550
    assert today[1].requests == 0


def test_parse_failures_and_freshness(tmp_path) -> None:
    led = Ledger(tmp_path)
    q1, q2 = question(), question(template="max_gt")
    led.append(layout.questions_path(B), [q1, q2])
    skip = Skip(
        question_id=q2.question_id,
        forecaster_id="llm_plain",
        created_at=q2.created_at,
        reason_code="parse_failure",
        detail="bad JSON",
    )
    led.append(
        layout.forecasts_path(B),
        [forecast(q1, "llm_plain", 0.4), skip, forecast(q1, "base_rate", 0.5)],
    )
    rows = parse_failures(load(led))
    assert [(r.forecaster_id, r.forecasts, r.parse_failures) for r in rows] == [("llm_plain", 1, 1)]
    assert rows[0].failure_rate == 0.5
    res = Resolution(
        question_id=q1.question_id,
        outcome=1,
        observed_value=1.0,
        resolved_at=q1.resolve_after,
        evidence=Evidence(source_url="https://x", snapshot_sha256="a" * 64, values_used={}),
    )
    led.append(layout.resolutions_path(B), [res])
    late = q2.resolve_after + timedelta(days=2)
    (f,) = source_freshness(load(led), late)
    assert f.domain == q1.domain and f.last_batch == B and f.last_resolved_at == q1.resolve_after
    assert f.overdue == 1 and f.stale(late)
    assert not f.stale(datetime.combine(B, datetime.min.time(), tzinfo=UTC))
    assert isinstance(f.last_batch, date)


def test_run_start_times_measure_delay_from_the_first_slot(tmp_path) -> None:
    """T192: the first real run of each job per day, relative to its first slot."""
    from datetime import UTC, datetime, timedelta

    from arena.clock import FixedClock
    from arena.ledger import Ledger
    from arena.ops.jobs import evening, morning
    from arena.site.ops_status import run_start_times

    led = Ledger(tmp_path / "l")
    from power_fixtures import fixture_domain

    day = datetime(2026, 11, 2, tzinfo=UTC).date()
    morning(led, day, FixedClock(datetime(2026, 11, 2, 5, 30, tzinfo=UTC)), [fixture_domain()], [])
    morning(led, day, FixedClock(datetime(2026, 11, 2, 7, 0, tzinfo=UTC)), [fixture_domain()], [])
    evening(
        led,
        day + timedelta(days=1),
        FixedClock(datetime(2026, 11, 2, 18, tzinfo=UTC)),
        [fixture_domain()],
    )
    rows = run_start_times(led, day, days=2)
    m = next(r for r in rows if r.job == "morning")
    assert m.started.hour == 5 and m.late_by == timedelta(hours=5, minutes=15)
    assert m.after_lock is False
    e = next(r for r in rows if r.job == "evening")
    assert e.late_by == timedelta(hours=2) and e.after_lock is None
    assert run_start_times(Ledger(tmp_path / "empty"), day) == []


def test_usage_status_matches_guard_including_cache_and_reservations(tmp_path) -> None:
    from arena.clock import FixedClock
    from arena.ledger.manifest import run_manifest
    from arena.llm.budget import usage_from_manifests

    led = Ledger(tmp_path)
    with run_manifest(
        led, "morning", B, FixedClock(datetime.combine(B, datetime.min.time(), UTC))
    ) as rec:
        rec.add_llm_usage(
            requests=2,
            input_tokens=10,
            output_tokens=5,
            cache_read_tokens=100,
            cache_write_tokens=20,
            reserved_tokens=50,
            unreported_requests=1,
        )
    row = llm_usage(led, B, days=1)[0]
    assert row.total == usage_from_manifests(led, B).total_tokens == 185
    assert row.cached_tokens == 120 and row.reserved_tokens == 50 and row.unreported_requests == 1


def test_missed_days_counts_today_once_the_lock_has_passed(tmp_path) -> None:
    led = _led(tmp_path)
    led.write_raw(layout.batch_seal_path(B), b"{}\n")
    today = B + timedelta(days=1)
    assert missed_days(led, today) == []  # before the lock the batch may still come
    assert missed_days(led, today, after_lock=True) == [today]  # after it, it never can


def test_latest_health_reports_the_newest_report_and_its_failing_checks(tmp_path) -> None:
    import json

    from arena.site.ops_status import latest_health

    led = Ledger(tmp_path / "h")
    assert latest_health(led) is None
    old = {"job": "morning", "at": "2026-11-23T07:00:00+00:00", "ok": True, "checks": []}
    new = {
        "job": "resolve",
        "at": "2026-11-24T14:03:19+00:00",
        "ok": False,
        "checks": [{"name": "batch_sealed", "ok": False}, {"name": "ledger_verify", "ok": True}],
    }
    led.write_raw("health/2026/11/23-morning-1.json", json.dumps(old).encode())
    led.write_raw("health/2026/11/24-resolve-5.json", json.dumps(new).encode())
    got = latest_health(led)
    assert got == {"at": new["at"], "job": "resolve", "ok": False, "failed": ["batch_sealed"]}
