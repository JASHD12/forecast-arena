import json
from datetime import UTC, datetime, timedelta

from factories import B, forecast, question

from arena.clock import FixedClock
from arena.ledger import Ledger, layout
from arena.ledger.seal import seal_batch
from arena.models import Skip
from arena.ops.health import (
    API_FORECASTERS,
    CORE_FORECASTERS,
    INCIDENT_LABEL,
    INCIDENT_TITLE,
    call_days,
    run_checks,
    sync_incident,
)

AFTER_LOCK = datetime(2026, 11, 12, 12, 30, tzinfo=UTC)


def _ledger(tmp_path, seal_at=datetime(2026, 11, 12, 5, 35, tzinfo=UTC), skips=()):
    led = Ledger(tmp_path / "l")
    q = question()
    led.append(layout.questions_path(B), [q])
    led.append(
        layout.forecasts_path(B), [*[forecast(q, fid) for fid in sorted(CORE_FORECASTERS)], *skips]
    )
    seal_batch(led, B, FixedClock(seal_at))
    return led, q


def by_name(rep):
    return {c.name: c for c in rep.checks}


def test_healthy_ledger_passes(tmp_path) -> None:
    led, _ = _ledger(tmp_path)
    rep = run_checks(led, "resolve", AFTER_LOCK)
    assert rep.ok, rep.markdown()
    assert "sealed at 05:35" in by_name(rep)["batch_sealed"].detail


def test_each_failure_is_detected(tmp_path) -> None:
    led, _ = _ledger(tmp_path / "late", seal_at=datetime(2026, 11, 12, 10, tzinfo=UTC))
    assert not by_name(run_checks(led, "resolve", AFTER_LOCK))["batch_sealed"].ok

    empty = Ledger(tmp_path / "empty")
    assert (
        "no questions" in by_name(run_checks(empty, "morning", AFTER_LOCK))["batch_sealed"].detail
    )
    before = datetime(2026, 11, 12, 3, 30, tzinfo=UTC)
    assert by_name(run_checks(empty, "resolve", before))["batch_sealed"].ok  # not due yet

    led2, q2 = _ledger(tmp_path / "old")
    later = q2.resolve_after + timedelta(days=6)
    rep = run_checks(led2, "resolve", later)
    assert not by_name(rep)["nothing_overdue"].ok and q2.question_id in rep.markdown()
    assert not by_name(rep)["sources_fresh"].ok  # nothing asked for 6+ days

    led3 = Ledger(tmp_path / "parse")
    qs = [question(entity=f"E{i}") for i in range(6)]
    t = datetime(2026, 11, 12, 5, 33, tzinfo=UTC)
    skips = [
        Skip(
            question_id=x.question_id,
            forecaster_id="llm_plain",
            reason_code="parse_failure",
            detail="not JSON",
            created_at=t,
        )
        for x in qs[1:]
    ]
    led3.append(layout.questions_path(B), qs)
    led3.append(layout.forecasts_path(B), [forecast(qs[0], "llm_plain", 0.4), *skips])
    seal_batch(led3, B, FixedClock(t))
    pf = by_name(run_checks(led3, "resolve", AFTER_LOCK))["parse_failures"]
    assert not pf.ok and "5 of 6" in pf.detail
    few = Ledger(tmp_path / "few")
    few.append(layout.questions_path(B), qs[:2])
    few.append(layout.forecasts_path(B), skips[:1])
    seal_batch(few, B, FixedClock(t))
    assert by_name(run_checks(few, "resolve", AFTER_LOCK))["parse_failures"].ok  # tiny sample
    forced = run_checks(few, "resolve", AFTER_LOCK, force_fail=True)
    assert not forced.ok and forced.failed()[-1].name == "forced_failure"


class FakeGh:
    def __init__(self, issues=()):
        self.issues = list(issues)
        self.calls = []

    def __call__(self, args):
        self.calls.append(list(args))
        if args[:2] == ["issue", "list"]:
            return json.dumps(self.issues)
        if args[:2] == ["issue", "create"]:
            self.issues.append({"number": 7, "title": args[args.index("--title") + 1]})
        if args[:2] == ["issue", "close"]:
            self.issues = [i for i in self.issues if str(i["number"]) != args[2]]
        return ""


def test_incident_opens_once_comments_then_closes() -> None:
    gh = FakeGh()
    assert sync_incident(False, "broken", run=gh) == "opened"
    create = next(c for c in gh.calls if c[:2] == ["issue", "create"])
    assert INCIDENT_TITLE in create and INCIDENT_LABEL in create
    assert sync_incident(False, "still broken", run=gh) == "commented on 7"
    assert sum(c[:2] == ["issue", "create"] for c in gh.calls) == 1  # deduplicated
    assert sync_incident(True, "fine", run=gh) == "closed 7"
    assert sync_incident(True, "fine", run=gh) == "healthy, nothing open"
    other = FakeGh([{"number": 3, "title": "something else"}])
    assert sync_incident(True, "fine", run=other) == "healthy, nothing open"


NO_CREDIT = (
    "LLMError: anthropic HTTP 400: Error code: 400 - {'type': 'error', 'error': {'type': "
    "'invalid_request_error', 'message': 'Your credit balance is too low to access the API.'}}"
)
PARSE = "skeptic failed: ValueError: no JSON object in the reply"


def _calls(tmp_path, answered: int, skips: list[tuple[str, str]], batch=B):
    """A sealed batch with `answered` agent forecasts and one agent skip per (code, detail)."""
    led = Ledger(tmp_path)
    qs = [question(entity=f"E{i}", batch=batch) for i in range(answered + len(skips))]
    t = datetime.combine(batch, datetime.min.time(), tzinfo=UTC) + timedelta(hours=5)
    out = [
        Skip(
            question_id=q.question_id,
            forecaster_id="agent",
            reason_code=code,
            detail=detail,
            created_at=t,
        )
        for q, (code, detail) in zip(qs[answered:], skips, strict=True)
    ]
    led.append(layout.questions_path(batch), qs)
    led.append(layout.forecasts_path(batch), [*[forecast(q, "agent") for q in qs[:answered]], *out])
    seal_batch(led, batch, FixedClock(t))
    return led


def _llm_check(led, job="morning", now=AFTER_LOCK):
    return by_name(run_checks(led, job, now))["llm_available"]


def test_a_provider_outage_fails_the_check_and_names_the_cause(tmp_path) -> None:
    c = _llm_check(_calls(tmp_path / "all", 0, [("error", NO_CREDIT)] * 12))
    assert not c.ok and "12 of 12" in c.detail and "H115" in c.detail
    # 2026-12-24: the credit ran out in the middle of the run
    assert not _llm_check(_calls(tmp_path / "part", 6, [("error", NO_CREDIT)] * 9)).ok
    # one call refused for the bill or the key is enough: the next batch would fail too
    assert not _llm_check(_calls(tmp_path / "one", 20, [("error", NO_CREDIT)])).ok
    key = [("error", "LLMError: anthropic HTTP 401: invalid x-api-key")]
    assert not _llm_check(_calls(tmp_path / "key", 20, key)).ok
    # an unknown error counts by its share
    c = _llm_check(_calls(tmp_path / "other", 4, [("error", PARSE)]))
    assert not c.ok and "see the recorded skips" in c.detail


def test_normal_days_pass_the_provider_check(tmp_path) -> None:
    stray = [("error", "LLMError: anthropic HTTP 503: credential validation failed")]
    assert _llm_check(_calls(tmp_path / "stray", 15, stray)).ok
    assert _llm_check(_calls(tmp_path / "parse", 14, [("error", PARSE)])).ok
    assert _llm_check(_calls(tmp_path / "few", 0, [("error", PARSE)] * 4)).ok  # under 5 attempts
    idle = [("not_sampled", ""), ("model_missing", "no LLM configured")]
    c = _llm_check(_calls(tmp_path / "idle", 0, idle * 3))
    assert c.ok and "no AI provider calls were due" in c.detail
    assert _llm_check(Ledger(tmp_path / "empty")).ok
    assert "llm_local" not in API_FORECASTERS and "agent" in API_FORECASTERS


def test_an_outage_stays_open_until_a_batch_works_again(tmp_path) -> None:
    led = _calls(tmp_path, 0, [("error", NO_CREDIT)] * 6)
    next_day = B + timedelta(days=1)
    early = datetime.combine(next_day, datetime.min.time(), tzinfo=UTC) + timedelta(hours=1)
    assert not _llm_check(led, "resolve", early).ok  # before the next morning run
    qs = [question(entity=f"N{i}", batch=next_day) for i in range(6)]
    led.append(layout.questions_path(next_day), qs)
    assert not _llm_check(led, "resolve", early).ok  # questions are out, nothing answered yet
    led.append(layout.forecasts_path(next_day), [forecast(q, "agent") for q in qs])
    assert _llm_check(led, "resolve", early).ok
    from arena.scoring.core import load

    assert [(d.failed, d.attempts, d.ok) for d in call_days(load(led))] == [
        (6, 6, False),
        (0, 6, True),
    ]


def test_only_the_morning_run_turns_red(tmp_path) -> None:
    led = _calls(tmp_path, 0, [("error", NO_CREDIT)] * 6)
    morning = run_checks(led, "morning", AFTER_LOCK)
    assert by_name(morning)["llm_available"].fatal and not morning.exit_ok
    for job in ("resolve", "evening", "weekly"):
        rep = run_checks(led, job, AFTER_LOCK)
        failed = {c.name for c in rep.failed()}
        assert "llm_available" in failed and not rep.ok  # so the incident opens
        assert rep.exit_ok is (failed == {"llm_available"})
