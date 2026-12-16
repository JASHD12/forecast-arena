"""The scheduled jobs: `evening` (next day's questions), `morning` (questions not yet
published, forecasts, seal) and `resolve` (outcomes, seals).

Both are idempotent: running a job twice for the same date and time writes nothing the
second time. The morning job enforces the lock time (integrity rule I1): a run at or after
the batch lock writes no questions and no forecasts and records the miss in its manifest.
A failing forecaster never aborts the batch: its failure is recorded as an `error` skip.
"""

from __future__ import annotations

import gzip
import json
import shutil
import tempfile
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path
from typing import Any

from arena.clock import Clock
from arena.domains.base import Domain
from arena.forecasters.base import Forecaster
from arena.forecasters.catalog import EXPERIMENTAL_FORECASTERS
from arena.forecasters.players import PlayerIntake
from arena.ledger import Ledger, layout
from arena.ledger.manifest import RunRecorder, run_manifest
from arena.ledger.seal import seal_batch, seal_pending_days
from arena.llm import tracing
from arena.models import Forecast, Question, Resolution, Skip, Void

LOCK = time(9, 30)
#: The evening job publishes the next batch's questions from this UTC time on (T160).
EVENING_EARLIEST = time(16, 0)
#: How long after a first resolution the resolve job keeps checking for source revisions.
REVISION_WINDOW = timedelta(days=7)
MAX_DETAIL = 300


def batch_lock(batch: date, lock: time = LOCK) -> datetime:
    """The lock time shared by every question of a batch (SPEC 4)."""
    return datetime.combine(batch, lock, tzinfo=UTC)


@dataclass
class JobResult:
    """What a job did, for printing and tests."""

    job: str
    day: date
    written: dict[str, int] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    late: bool = False

    def line(self) -> str:
        """One printable summary line."""
        parts = ", ".join(f"{k}={v}" for k, v in sorted(self.written.items())) or "nothing new"
        late = " LATE (after lock: no questions or forecasts written)" if self.late else ""
        return f"{self.job} {self.day}: {parts}{late}; {len(self.warnings)} warnings"


@contextmanager
def _maybe_dry(ledger: Ledger, dry_run: bool) -> Iterator[Ledger]:
    """In a dry run, work on a throwaway copy so the real ledger is never touched."""
    if not dry_run:
        yield ledger
        return
    with tempfile.TemporaryDirectory(prefix="arena-dry-") as tmp:
        copy = Path(tmp) / "ledger"
        if ledger.root.exists():
            shutil.copytree(ledger.root, copy, ignore=shutil.ignore_patterns(".git"))
        else:
            copy.mkdir()
        yield Ledger(copy)


def _short(exc: BaseException) -> str:
    return f"{type(exc).__name__}: {exc}"[:MAX_DETAIL]


def _snapshot(ledger: Ledger, domain: str, batch: date, name: str, payload: Any) -> None:
    rel = f"{layout.snapshot_dir(domain, batch)}/{name}.json.gz"
    if ledger.exists(rel):
        return
    data = json.dumps(payload, sort_keys=True, default=str).encode("utf-8")
    ledger.write_raw(rel, gzip.compress(data, mtime=0))


def morning(
    ledger: Ledger,
    batch: date,
    clock: Clock,
    domains: Sequence[Domain],
    forecasters: Sequence[Forecaster],
    *,
    dry_run: bool = False,
    lock: time = LOCK,
    on_record: Callable[[RunRecorder], None] | None = None,
) -> JobResult:
    """Generate questions for `batch`, run every forecaster, snapshot inputs, seal."""
    res = JobResult("morning", batch)
    with (
        _maybe_dry(ledger, dry_run) as led,
        run_manifest(led, "morning", batch, clock, dry_run=dry_run) as rec,
    ):
        if on_record:
            on_record(rec)
        deadline = _morning_deadline(led, batch, clock, lock, rec, res)
        if deadline is None:
            return _finish(res, rec)

        existing, new_qs = _generate(led, batch, clock, domains, rec, deadline)
        if clock.now() >= deadline:
            res.late = True
            rec.warn("lock passed during question generation; nothing written")
            return _finish(res, rec)
        if new_qs:
            res.written["questions"] = led.append(layout.questions_path(batch), new_qs)
        all_qs = existing + new_qs

        _prepare_forecasters(forecasters, all_qs, rec)
        records, contexts = _forecast_batch(
            led, batch, clock, domains, forecasters, all_qs, rec, deadline
        )
        if records:
            if clock.now() >= deadline:
                res.late = True
                rec.warn("lock passed while forecasting; forecasts discarded, not backdated")
                return _finish(res, rec)
            res.written["forecasts"] = led.append(layout.forecasts_path(batch), records)
            for r in records:
                rec.count("forecasts" if isinstance(r, Forecast) else f"skips_{r.reason_code}")
        _write_traces_and_snapshots(led, batch, domains, forecasters, records, contexts)
        if all_qs and clock.now() < deadline:
            seal_batch(led, batch, clock)
            res.written["batch_seal"] = 1
        _finish(res, rec)
    return res


def _finish(res: JobResult, rec: RunRecorder) -> JobResult:
    """Copy the run's warnings into the job result and return it."""
    res.warnings = list(rec.warnings)
    return res


def _morning_deadline(
    led: Ledger, batch: date, clock: Clock, lock: time, rec: RunRecorder, res: JobResult
) -> datetime | None:
    """The batch's lock time, or None (with a warning) when the morning run must not write.

    It refuses a sealed batch, a batch that is not today's UTC date, and a run at or
    after the lock (I1: a late run records the miss instead of writing).
    """
    if led.exists(layout.batch_seal_path(batch)):
        rec.warn(f"batch {batch} already sealed; nothing to do")
        return None
    deadline = batch_lock(batch, lock)
    now = clock.now()
    if now.date() != batch:
        rec.warn(f"batch {batch} is not today's UTC date ({now.date()}); refused")
        return None
    if now >= deadline:
        res.late = True
        rec.count("late_runs")
        rec.warn(f"late run: {now.isoformat()} is at or after lock {deadline.isoformat()}")
        return None
    return deadline


def _prepare_forecasters(
    forecasters: Sequence[Forecaster], all_qs: list[Question], rec: RunRecorder
) -> None:
    """Let forecasters that need it see the whole batch first (e.g. a shared daily sample)."""
    for f in forecasters:
        prepare = getattr(f, "prepare", None)
        if callable(prepare):
            try:
                prepare(all_qs)
            except Exception as exc:  # noqa: BLE001
                rec.warn(f"{f.forecaster_id}: prepare failed: {_short(exc)}")


def _forecast_batch(
    led: Ledger,
    batch: date,
    clock: Clock,
    domains: Sequence[Domain],
    forecasters: Sequence[Forecaster],
    all_qs: list[Question],
    rec: RunRecorder,
    deadline: datetime,
) -> tuple[list[Forecast | Skip], dict[str, dict[str, Any]]]:
    """Run every forecaster on every question not yet answered; return records and contexts."""
    fpath = layout.forecasts_path(batch)
    done = {r.record_id for r in led.read(fpath)}
    by_domain = {d.name: d for d in domains}
    records: list[Forecast | Skip] = []
    contexts: dict[str, dict[str, Any]] = {}
    # Probabilities already written for each question (this batch's earlier runs), so a
    # forecaster that combines the others (the ensemble) sees only forecasts that exist.
    peer_probs: dict[str, dict[str, float]] = {}
    for r in led.read(fpath):
        if isinstance(r, Forecast):
            peer_probs.setdefault(r.question_id, {})[r.forecaster_id] = r.probability
    for q in all_qs:
        qdom = by_domain.get(q.domain)
        if qdom is None:
            continue
        asof = clock.now()
        try:
            ctx = qdom.context(q, asof)
        except Exception as exc:  # noqa: BLE001
            rec.warn(f"{q.question_id}: context failed: {_short(exc)}")
            ctx = {}
        contexts[q.question_id] = ctx
        for f in forecasters:
            fid = f"{q.question_id}::{f.forecaster_id}"
            if fid in done:
                continue
            done.add(fid)
            if f.forecaster_id in EXPERIMENTAL_FORECASTERS and (
                clock.now() >= deadline - EXPERIMENT_GUARD
            ):
                # The lock discards the whole batch if it passes while forecasting, so a long
                # run of experimental forecasters must never cost the core ones their records:
                # near the lock they stop starting and say so (I6, never a silent gap).
                records.append(_stopped(f, q, clock.now()))
                continue
            f_ctx = ctx
            if getattr(f, "needs_peers", False):  # listed last: the others have run
                f_ctx = {**ctx, "peer_forecasts": dict(peer_probs.get(q.question_id, {}))}
            result = _run_forecaster(f, q, f_ctx, clock, rec)
            records.append(result)
            if isinstance(result, Forecast):
                peer_probs.setdefault(q.question_id, {})[f.forecaster_id] = result.probability
    return records, contexts


def _write_traces_and_snapshots(
    led: Ledger,
    batch: date,
    domains: Sequence[Domain],
    forecasters: Sequence[Forecaster],
    records: list[Forecast | Skip],
    contexts: dict[str, dict[str, Any]],
) -> None:
    """Write the agent traces (once) and each domain's morning context snapshot."""
    traces = _trace_lines(forecasters, records)
    tpath = layout.agent_traces_path(batch)
    if traces and not led.exists(tpath):
        body = "".join(json.dumps(x, sort_keys=True, default=str) + "\n" for x in traces)
        led.write_raw(tpath, body.encode("utf-8"))
    for dom in domains:
        ctxs = {qid: c for qid, c in contexts.items() if qid.startswith(f"{dom.name}-")}
        if ctxs:
            _snapshot(led, dom.name, batch, "morning_context", ctxs)


def _generate(
    led: Ledger,
    batch: date,
    clock: Clock,
    domains: Sequence[Domain],
    rec: RunRecorder,
    deadline: datetime,
) -> tuple[list[Question], list[Question]]:
    """The batch's questions already in the ledger, and new ones for domains without any.

    A domain that already published questions for the batch (for example the evening
    before) is never asked again, so a batch never mixes two template versions of a domain.
    """
    existing = [q for q in led.read(layout.questions_path(batch)) if isinstance(q, Question)]
    have_domains = {q.domain for q in existing}
    new_qs: list[Question] = []
    for dom in domains:
        if dom.name in have_domains:
            continue
        try:
            qs = dom.generate_questions(batch, clock.now())
        except Exception as exc:  # noqa: BLE001
            rec.warn(f"{dom.name}: question generation failed: {_short(exc)}")
            continue
        bad = [q for q in qs if q.lock_time != deadline or q.batch_date != batch]
        if bad:
            rec.warn(f"{dom.name}: generated questions with the wrong batch or lock")
            continue
        new_qs.extend(qs)
        rec.count(f"questions_{dom.name}", len(qs))
    return existing, new_qs


def evening(
    ledger: Ledger,
    batch: date,
    clock: Clock,
    domains: Sequence[Domain],
    *,
    dry_run: bool = False,
    lock: time = LOCK,
) -> JobResult:
    """Publish the questions of `batch` on the evening before it (T160); no forecasts.

    The machine forecasters still answer in the morning job, before the same 09:30 UTC
    lock; publishing early only gives people time to answer too. The job runs on the UTC
    day before `batch`, not before EVENING_EARLIEST (the day-ahead auction for the batch
    day is published around noon), and never after the batch is sealed.
    """
    res = JobResult("evening", batch)
    with (
        _maybe_dry(ledger, dry_run) as led,
        run_manifest(led, "evening", batch, clock, dry_run=dry_run) as rec,
    ):
        now = clock.now()
        if led.exists(layout.batch_seal_path(batch)):
            rec.warn(f"batch {batch} already sealed; nothing to do")
        elif now.date() != batch - timedelta(days=1):
            rec.warn(f"batch {batch} is not tomorrow's UTC date (today is {now.date()}); refused")
        elif now.time() < EVENING_EARLIEST:
            rec.warn(
                f"too early: questions for {batch} are published from {EVENING_EARLIEST:%H:%M} UTC"
            )
        else:
            deadline = batch_lock(batch, lock)
            _, new_qs = _generate(led, batch, clock, domains, rec, deadline)
            if new_qs:
                res.written["questions"] = led.append(layout.questions_path(batch), new_qs)
        res.warnings = list(rec.warnings)
    return res


def players(
    ledger: Ledger,
    batch: date,
    clock: Clock,
    intake: PlayerIntake | None,
    *,
    dry_run: bool = False,
    lock: time = LOCK,
) -> JobResult:
    """Write the public players' forecasts for `batch` before its lock (T161).

    Runs shortly before the lock (09:00 and 09:15 UTC). Refused at or after the lock
    (integrity rule I1: nothing is ever backdated). Without a configured form CSV it
    records that and writes nothing. Forecasts already in `players/B.jsonl` stay as they
    are; a later run only adds new players and questions.
    """
    from arena.forecasters.players import select, to_forecasts

    res = JobResult("players", batch)
    with (
        _maybe_dry(ledger, dry_run) as led,
        run_manifest(led, "players", batch, clock, dry_run=dry_run) as rec,
    ):
        now = clock.now()
        deadline = batch_lock(batch, lock)
        qs = [q for q in led.read(layout.questions_path(batch)) if isinstance(q, Question)]
        if intake is None:
            rec.warn("no players CSV configured (ARENA_PLAYERS_CSV_URL); nothing to do")
        elif now.date() != batch:
            rec.warn(f"batch {batch} is not today's UTC date ({now.date()}); refused")
        elif now >= deadline:
            res.late = True
            rec.count("late_runs")
            rec.warn(f"late run: {now.isoformat()} is at or after lock {deadline.isoformat()}")
        elif not qs:
            rec.warn(f"no questions for {batch}; nothing to do")
        else:
            for reason, n in sorted(intake.rejected.items()):
                rec.count(f"rejected_{reason}", n)
            winners, dropped = select(intake, qs, now)
            for reason, n in sorted(dropped.items()):
                rec.count(f"dropped_{reason}", n)
            path = layout.players_path(batch)
            fresh = to_forecasts(winners, now, (r.record_id for r in led.read(path)))
            if fresh and clock.now() < deadline:
                res.written["player_forecasts"] = led.append(path, fresh)
                rec.count("players", len({f.forecaster_id for f in fresh}))
            elif fresh:
                res.late = True
                rec.warn("lock passed during intake; nothing written")
        res.warnings = list(rec.warnings)
    return res


def _trace_lines(
    forecasters: Sequence[Forecaster], records: Sequence[Forecast | Skip]
) -> list[dict[str, Any]]:
    """One line per (forecaster, question) that has an agent trace or LLM spans (T123):
    the agent's tool trace if any, the outcome, and the spans of its model calls."""
    lines: dict[tuple[str, str], dict[str, Any]] = {}
    for f in forecasters:
        tl = getattr(f, "trace_lines", None)
        if callable(tl):
            for x in tl():
                lines[(f.forecaster_id, x["question_id"])] = {"forecaster_id": f.forecaster_id, **x}
    outcome: dict[tuple[str, str], str] = {}
    for r in records:
        outcome[(r.forecaster_id, r.question_id)] = (
            "forecast" if isinstance(r, Forecast) else r.reason_code
        )
    tracers: dict[int, Any] = {}
    for f in forecasters:
        t = getattr(getattr(f, "client", None), "tracer", None)
        if t is not None:
            tracers[id(t)] = t
    for t in tracers.values():
        for fid, qid in t.pairs():
            new = {"forecaster_id": fid, "question_id": qid, "outcome": outcome.get((fid, qid), "")}
            lines.setdefault((fid, qid), new)["spans"] = t.for_pair(fid, qid)
    return [lines[k] for k in sorted(lines)]


#: Experimental forecasters stop starting new questions this long before the lock (T414 live).
EXPERIMENT_GUARD = timedelta(minutes=15)


def _stopped(f: Forecaster, q: Question, now: datetime) -> Skip:
    """The recorded skip of an experimental forecaster that did not start (the lock is near)."""
    try:
        version: str | None = f.version()
    except Exception:  # noqa: BLE001
        version = None
    return Skip(
        question_id=q.question_id,
        forecaster_id=f.forecaster_id,
        forecaster_version=version,
        reason_code="error",
        detail="run_time_budget: not started, the lock is less than 15 minutes away",
        created_at=now,
    )


def _run_forecaster(
    f: Forecaster, q: Question, ctx: dict[str, Any], clock: Clock, rec: RunRecorder
) -> Forecast | Skip:
    """One forecast; any exception becomes an `error` skip, never a substitute number."""
    now = clock.now()
    try:
        with tracing.scope(f.forecaster_id, q.question_id, getattr(f, "prompt_version", "")):
            out = f.forecast(q, ctx, now)
    except Exception as exc:  # noqa: BLE001
        rec.warn(f"{f.forecaster_id} failed on {q.question_id}: {_short(exc)}")
        try:
            version: str | None = f.version()
        except Exception:  # noqa: BLE001
            version = None
        return Skip(
            question_id=q.question_id,
            forecaster_id=f.forecaster_id,
            forecaster_version=version,
            reason_code="error",
            detail=_short(exc),
            created_at=now,
        )
    if out.question_id != q.question_id or out.forecaster_id != f.forecaster_id:
        return Skip(
            question_id=q.question_id,
            forecaster_id=f.forecaster_id,
            reason_code="error",
            detail="forecaster returned a record for another id",
            created_at=now,
        )
    return out


def open_questions(ledger: Ledger) -> tuple[list[Question], dict[str, Resolution]]:
    """Questions without a resolution or a (non-revision) void; first resolutions by id."""
    questions = [r for _, r in ledger.iter_family("questions") if isinstance(r, Question)]
    first: dict[str, Resolution] = {}
    closed: set[str] = set()
    for _, r in ledger.iter_family("resolutions"):
        if isinstance(r, Resolution):
            first.setdefault(r.question_id, r)
            closed.add(r.question_id)
        elif isinstance(r, Void) and r.reason_code != "source_revised":
            closed.add(r.question_id)
    return [q for q in questions if q.question_id not in closed], first


def resolve(  # noqa: C901
    ledger: Ledger,
    clock: Clock,
    domains: Sequence[Domain],
    *,
    dry_run: bool = False,
    revised: Callable[[Domain, Question, Resolution], bool] | None = None,
    after: Callable[[Ledger, RunRecorder], None] | None = None,
) -> JobResult:
    """Resolve whatever is resolvable now, record revisions, seal finished days.

    `after` runs inside the manifest (e.g. rescoring and the site build).
    """
    now = clock.now()
    res = JobResult("resolve", now.date())
    by_domain = {d.name: d for d in domains}
    with (
        _maybe_dry(ledger, dry_run) as led,
        run_manifest(led, "resolve", now.date(), clock, dry_run=dry_run) as rec,
    ):
        pending, first = open_questions(led)
        voided_ids = {r.record_id for _, r in led.iter_family("resolutions")}
        out: list[Resolution | Void] = []
        for q in pending:
            dom = by_domain.get(q.domain)
            if dom is None:
                continue
            try:
                r = dom.resolve(q, clock.now())
            except Exception as exc:  # noqa: BLE001
                rec.warn(f"{q.question_id}: resolve failed: {_short(exc)}")
                continue
            if r is not None:
                out.append(r)
                rec.count("resolutions" if isinstance(r, Resolution) else f"voids_{r.reason_code}")
        questions = {
            q.question_id: q for _, q in led.iter_family("questions") if isinstance(q, Question)
        }
        check = revised or _default_revised
        for qid, r in first.items():
            rq = questions.get(qid)
            rdom = by_domain.get(rq.domain) if rq else None
            if rq is None or rdom is None or now - r.resolved_at > REVISION_WINDOW:
                continue
            if f"void::{qid}::source_revised" in voided_ids:
                continue
            try:
                if check(rdom, rq, r):
                    out.append(
                        Void(
                            question_id=qid,
                            reason_code="source_revised",
                            detail="source values changed after the first "
                            "resolution; the first resolution is kept",
                            voided_at=clock.now(),
                        )
                    )
                    rec.count("revisions")
            except Exception as exc:  # noqa: BLE001
                rec.warn(f"{qid}: revision check failed: {_short(exc)}")
        if out:
            res.written["resolutions"] = led.append(layout.resolutions_path(now.date()), out)
        # Its manifest is written on context exit and belongs to the start day.
        sealed = seal_pending_days(led, clock, before=now.date())
        if sealed:
            res.written["day_seals"] = len(sealed)
        if after is not None:
            after(led, rec)
        res.warnings = list(rec.warnings)
    return res


def _default_revised(dom: Domain, q: Question, r: Resolution) -> bool:
    fn = getattr(dom, "revised", None)
    return bool(fn(q, r)) if callable(fn) else False
