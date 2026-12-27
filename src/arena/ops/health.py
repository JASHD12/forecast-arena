"""Health checks after every job, and incident issues (SPEC 12, task T033).

Checks (each pass/fail with a one-line detail):

- `batch_sealed`: after the lock (or after a morning run), today's questions exist and the
  batch seal was written before the lock.
- `next_batch_published` (evening job only): tomorrow's questions exist (T160).
- `nothing_overdue`: no question is still unresolved and unvoided more than
  `OVERDUE_AFTER` past its `resolve_after` (longer than every domain's grace period).
- `sources_fresh`: every domain that asked questions in the last week asked some within
  36 hours (96 for markets, whose source publishes on working days only).
- `parse_failures`: under 20% of today's LLM answers failed the output contract.
- `llm_available`: the calls to the AI provider worked in the latest batch (T634). It opens an
  incident after any job, but only a morning run turns red: the copies on Hugging Face and AWS
  follow successful runs, and an unpaid provider bill must not stop them.
- `ledger_verify`: `ledger verify` passes.

Alerts: a failed job or failed check opens one GitHub issue labelled `incident` (or
comments on the open one; deduplicated by title); a healthy run closes it. The issue
commands go through the `gh` CLI with the workflow token (standing approval 5); the runner
is injectable so tests never touch GitHub.
"""

from __future__ import annotations

import json
import subprocess
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass, field
from datetime import UTC, date, datetime, time, timedelta
from typing import TYPE_CHECKING, Any

from arena.config import Settings
from arena.forecasters.catalog import CORE_FORECASTERS, expected_roster
from arena.ledger import Ledger, layout
from arena.ledger.verify import verify
from arena.llm.failures import Cause, failure_cause
from arena.models import BatchSeal, Forecast, Question, Skip
from arena.ops.jobs import EVENING_EARLIEST

if TYPE_CHECKING:
    from arena.scoring.core import Record

LOCK = time(9, 30)
OVERDUE_AFTER = timedelta(days=5)
FRESH_WITHIN = timedelta(hours=36)
FRESH_OVERRIDES = {"markets": timedelta(hours=96)}
MAX_PARSE_FAILURE_RATE = 0.20
MIN_LLM_ANSWERS = 5
LLM_FORECASTERS = frozenset(
    {
        "llm_plain",
        "llm_context",
        "llm_local",
        "agent",
        "agent_graph",
        "llm_local_ft",
        "llm_router",
        "agent_hybrid",
        "agent_quant",
        "agent_analyst",
        "agent_skills",
        "agent_graph_skills",
        "agent_hybrid_skills",
        "agent_committee",
        "llm_vision",
        "agent_vision",
        "agent_memory",
        "llm_own",
    }
)
#: Models that run on the runner itself: no provider, no key, no bill.
LOCAL_FORECASTERS = frozenset({"llm_local", "llm_local_ft", "llm_own"})
API_FORECASTERS = LLM_FORECASTERS - LOCAL_FORECASTERS
MAX_CALL_FAILURE_RATE = 0.20
MIN_CALL_ATTEMPTS = 5
CAUSE_TEXT: dict[Cause, str] = {
    "credit": "the provider credit or spend limit is used up (HUMAN_TODO H115)",
    "access": "the provider refused the API key (HUMAN_TODO H04)",
    "provider": "the provider refused or failed the calls",
}
INCIDENT_LABEL = "incident"
INCIDENT_TITLE = "Forecast Arena incident: a job or health check failed"


def expected_forecasters(settings: Settings) -> frozenset[str]:
    """Declared production roster (from the catalog), independent of what the factory registered."""
    return expected_roster(settings)


@dataclass(frozen=True)
class Check:
    """One health check result."""

    name: str
    ok: bool
    detail: str
    #: False: a failure opens the incident but does not turn the workflow run red.
    fatal: bool = True


@dataclass(frozen=True)
class CallDay:
    """How the API forecasters fared on one batch day."""

    batch: date
    attempts: int  # sampled forecasts that were tried
    failed: int  # of these, `error` skips
    cause: Cause | None  # the worst cause named in the skips

    @property
    def ok(self) -> bool:
        """False when the bill or the key is the problem, or when too many attempts failed."""
        if self.cause in ("credit", "access"):
            return False
        rate = self.failed / self.attempts if self.attempts else 0.0
        return self.attempts < MIN_CALL_ATTEMPTS or rate < MAX_CALL_FAILURE_RATE


@dataclass
class HealthReport:
    """All checks of one run."""

    job: str
    at: datetime
    checks: list[Check] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        """True when every check passed."""
        return all(c.ok for c in self.checks)

    @property
    def exit_ok(self) -> bool:
        """True when no failed check should turn the workflow run red."""
        return all(c.ok or not c.fatal for c in self.checks)

    def failed(self) -> list[Check]:
        """The failed checks."""
        return [c for c in self.checks if not c.ok]

    def to_json(self) -> str:
        """Serialised report (for the workflow step and the incident text)."""
        return json.dumps(
            {
                "job": self.job,
                "at": self.at.isoformat(),
                "ok": self.ok,
                "checks": [asdict(c) for c in self.checks],
            },
            indent=1,
        )

    def markdown(self) -> str:
        """A short Markdown table of the checks."""
        rows = [f"| {'pass' if c.ok else 'FAIL'} | `{c.name}` | {c.detail} |" for c in self.checks]
        return "\n".join(["| Result | Check | Detail |", "|---|---|---|", *rows])


def run_checks(
    ledger: Ledger,
    job: str,
    now: datetime,
    *,
    force_fail: bool = False,
    roster: frozenset[str] = CORE_FORECASTERS,
) -> HealthReport:
    """Run every health check against the ledger at `now` (UTC)."""
    from arena.scoring.core import load

    rep = HealthReport(job, now)
    rec = load(ledger)
    today = now.date()
    lock = datetime.combine(today, LOCK, tzinfo=UTC)
    todays = [q for q in rec.questions.values() if q.batch_date == today]
    rep.checks.append(_check_sealed(ledger, job, now, lock, todays))
    if job == "morning" and todays:  # T276: informational data contracts on the stored contexts
        rep.checks.append(_check_contracts(ledger, rec, today))
    if job == "evening":  # T160: tomorrow's questions are published tonight
        rep.checks.append(_check_next_batch(rec, now))
    rep.checks.append(_check_overdue(rec, now))
    rep.checks.append(_check_fresh(rec, now))
    todays_ids = {q.question_id for q in todays}
    if job == "morning" or now >= lock:
        rep.checks.extend(_check_coverage(rec, todays_ids, roster, today))
    rep.checks.append(_check_parse_failures(rec, todays_ids))
    rep.checks.append(_check_llm_available(rec, job))
    v = verify(ledger)
    rep.checks.append(Check("ledger_verify", v.ok, v.summary()))
    if force_fail:
        rep.checks.append(Check("forced_failure", False, "deliberate failure (dry-run test)"))
    return rep


def _check_sealed(
    ledger: Ledger, job: str, now: datetime, lock: datetime, todays: list[Question]
) -> Check:
    """Today's batch exists and was sealed before the lock (I1)."""
    today = now.date()
    seal_rel = layout.batch_seal_path(today)
    seal = ledger.read_json(seal_rel) if ledger.exists(seal_rel) else None
    if now < lock and job != "morning":
        return Check("batch_sealed", True, "not due before the 09:30 UTC lock")
    if not todays:
        return Check("batch_sealed", False, f"no questions for {today}")
    if not isinstance(seal, BatchSeal):
        return Check("batch_sealed", False, f"no batch seal for {today}")
    if seal.sealed_at > lock:
        return Check("batch_sealed", False, f"sealed at {seal.sealed_at:%H:%M} UTC, after the lock")
    return Check(
        "batch_sealed", True, f"{len(todays)} questions sealed at {seal.sealed_at:%H:%M} UTC"
    )


def _check_contracts(ledger: Ledger, rec: Record, today: date) -> Check:
    """Data contracts on today's stored contexts; informational only."""
    from arena.ops.contracts import check_batch

    checked, bad = check_batch(ledger, rec, today)
    shown = "; ".join(bad[:3]) + (f"; and {len(bad) - 3} more" if len(bad) > 3 else "")
    return Check(
        "data_contracts",
        True,  # informational: never fails a run or a clean day (SPEC 2.9)
        f"{checked} contexts checked, {len(bad)} violations" + (f": {shown}" if bad else ""),
    )


def _check_next_batch(rec: Record, now: datetime) -> Check:
    """Tomorrow's questions are published by the evening run."""
    nxt = now.date() + timedelta(days=1)
    n = sum(q.batch_date == nxt for q in rec.questions.values())
    detail = f"{n} questions for {nxt}" if n else f"no questions for {nxt}"
    if not n and now.time() < EVENING_EARLIEST:
        # A manual or test run before the publishing window does nothing by design
        # (jobs.evening refuses it), so it must not fail the run for "not published yet".
        return Check("next_batch_published", True, f"not due before {EVENING_EARLIEST:%H:%M} UTC")
    return Check("next_batch_published", n > 0, detail)


def _check_overdue(rec: Record, now: datetime) -> Check:
    """No question waits for its resolution longer than OVERDUE_AFTER."""
    overdue = sorted(
        q.question_id
        for q in rec.questions.values()
        if q.resolve_after + OVERDUE_AFTER < now
        and q.question_id not in rec.resolutions
        and q.question_id not in rec.voids
    )
    return Check(
        "nothing_overdue",
        not overdue,
        "none" if not overdue else f"{len(overdue)} overdue, e.g. {', '.join(overdue[:3])}",
    )


def _check_fresh(rec: Record, now: datetime) -> Check:
    """Every domain active this week published questions recently enough."""
    week_ago = now.date() - timedelta(days=7)
    latest: dict[str, datetime] = {}
    for q in rec.questions.values():
        if q.batch_date >= week_ago:
            latest[q.domain] = max(latest.get(q.domain, q.created_at), q.created_at)
    stale = [
        f"{d} (last {t:%Y-%m-%d %H:%M})"
        for d, t in sorted(latest.items())
        if now - t > FRESH_OVERRIDES.get(d, FRESH_WITHIN)
    ]
    return Check(
        "sources_fresh",
        not stale,
        "stale: " + ", ".join(stale) if stale else f"{len(latest)} domain(s) fresh",
    )


def _check_coverage(
    rec: Record, todays_ids: set[str], roster: frozenset[str], today: date
) -> list[Check]:
    """Each roster forecaster wrote exactly one forecast or skip per question; ML was there."""
    records: list[Forecast | Skip] = [*rec.forecasts, *rec.skips]
    pairs = Counter(
        (r.question_id, r.forecaster_id) for r in records if r.question_id in todays_ids
    )
    bad = sorted(f"{qid}::{fid}" for qid in todays_ids for fid in roster if pairs[qid, fid] != 1)
    coverage = Check(
        "forecaster_coverage",
        bool(todays_ids) and not bad,
        f"expected {len(todays_ids) * len(roster)} forecast-or-skip pairs; "
        + (
            f"missing/duplicate: {', '.join(bad[:5])}"
            if bad
            else "complete"
            if todays_ids
            else f"no batch for {today}, so nothing could be covered (see batch_sealed)"
        ),
    )
    unavailable = [
        s
        for s in rec.skips
        if s.question_id in todays_ids
        and s.forecaster_id == "ml"
        and s.reason_code in {"model_missing", "error"}
    ]
    ml = Check("ml_available", not unavailable, f"{len(unavailable)} ML model_missing/error skips")
    return [coverage, ml]


def _check_parse_failures(rec: Record, todays_ids: set[str]) -> Check:
    """The share of unparseable LLM answers today stays under the limit."""
    answers = sum(
        1
        for f in rec.forecasts
        if f.forecaster_id in LLM_FORECASTERS and f.question_id in todays_ids
    )
    failures = sum(
        1
        for s in rec.skips
        if s.forecaster_id in LLM_FORECASTERS
        and s.question_id in todays_ids
        and s.reason_code == "parse_failure"
    )
    total = answers + failures
    rate = failures / total if total else 0.0
    ok = total < MIN_LLM_ANSWERS or rate < MAX_PARSE_FAILURE_RATE
    return Check(
        "parse_failures", ok, f"{failures} of {total} LLM answers unparseable ({rate:.0%})"
    )


def call_days(rec: Record) -> list[CallDay]:
    """Every batch day with a record of an API forecaster, oldest first."""
    attempts: Counter[date] = Counter()
    failed: Counter[date] = Counter()
    causes: dict[date, set[Cause]] = {}
    for f in rec.forecasts:
        if f.forecaster_id in API_FORECASTERS and f.question_id in rec.questions:
            day = rec.questions[f.question_id].batch_date
            causes.setdefault(day, set())
            attempts[day] += 1
    for s in rec.skips:
        if s.forecaster_id not in API_FORECASTERS or s.question_id not in rec.questions:
            continue
        day = rec.questions[s.question_id].batch_date
        found = causes.setdefault(day, set())
        if s.reason_code in ("not_sampled", "model_missing"):
            continue  # no call was due
        attempts[day] += 1
        if s.reason_code == "error":
            failed[day] += 1
            if cause := failure_cause(s.detail):
                found.add(cause)
    order: tuple[Cause, ...] = ("credit", "access", "provider")
    return [
        CallDay(d, attempts[d], failed[d], next((c for c in order if c in causes[d]), None))
        for d in sorted(causes)
    ]


def _check_llm_available(rec: Record, job: str) -> Check:
    """The calls to the AI provider worked in the latest batch.

    The latest batch, not today's: a resolve run before the morning job must not close the
    incident of an outage that still lasts.
    """
    fatal = job == "morning"
    days = call_days(rec)
    if not days or not days[-1].attempts:
        return Check("llm_available", True, "no AI provider calls were due", fatal)
    last = days[-1]
    detail = f"{last.failed} of {last.attempts} AI forecasts failed in batch {last.batch}"
    if not last.ok:
        detail += f": {CAUSE_TEXT[last.cause]}" if last.cause else ": see the recorded skips"
    return Check("llm_available", last.ok, detail, fatal)


Runner = Callable[[Sequence[str]], str]


def gh_runner(args: Sequence[str]) -> str:
    """Run `gh` and return stdout (raises on failure)."""
    return subprocess.run(["gh", *args], check=True, capture_output=True, text=True).stdout  # noqa: S603, S607


def sync_incident(
    healthy: bool, body: str, *, run: Runner = gh_runner, repo: str | None = None
) -> str:
    """Open/comment/close the single incident issue. Returns what was done."""
    scope = ["--repo", repo] if repo else []
    found = json.loads(
        run(
            [
                "issue",
                "list",
                *scope,
                "--label",
                INCIDENT_LABEL,
                "--state",
                "open",
                "--json",
                "number,title",
                "--limit",
                "50",
            ]
        )
        or "[]"
    )
    open_ids = [str(i["number"]) for i in found if i.get("title") == INCIDENT_TITLE]
    if healthy:
        for n in open_ids:
            run(["issue", "comment", n, *scope, "--body", "Healthy again.\n\n" + body])
            run(["issue", "close", n, *scope])
        return f"closed {', '.join(open_ids)}" if open_ids else "healthy, nothing open"
    if open_ids:
        run(["issue", "comment", open_ids[0], *scope, "--body", body])
        return f"commented on {open_ids[0]}"
    run(
        [
            "label",
            "create",
            INCIDENT_LABEL,
            *scope,
            "--color",
            "B60205",
            "--description",
            "A Forecast Arena job or health check failed",
            "--force",
        ]
    )
    run(
        [
            "issue",
            "create",
            *scope,
            "--title",
            INCIDENT_TITLE,
            "--label",
            INCIDENT_LABEL,
            "--body",
            body,
        ]
    )
    return "opened"


def incident_body(report: dict[str, Any] | None, job_status: str, run_url: str) -> str:
    """Issue text from a health report (may be missing when the job crashed early)."""
    lines = [f"Job status: **{job_status}**. Run: {run_url}", ""]
    if report is None:
        lines.append("No health report was produced (the job failed before the check).")
    else:
        lines += ["| Result | Check | Detail |", "|---|---|---|"]
        for c in report.get("checks", []):
            res = "pass" if c["ok"] else "FAIL"
            lines.append(f"| {res} | `{c['name']}` | {c['detail']} |")
    lines += [
        "",
        'See docs/RUNBOOK.md, "If something breaks". An open incident breaks the '
        "clean-day streak (SPEC 2.9).",
    ]
    return "\n".join(lines)
