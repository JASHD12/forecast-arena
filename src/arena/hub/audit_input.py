"""Turn the Hub dataset's tables into the input files of `examples/forecast-audit/` (T602).

The audit tool (standard library only) asks: if alerts are sent from a forecaster's
probabilities, do decisions improve over a baseline, the missed days included? This adapter
writes its two CSV files (`examples/forecast-audit/SCHEMA.md`) from the copy of the record on
the Hub, so anyone can run the tool on the live record:

- `cases.csv`: one row per question (`case_id` = question id, `group_day` = the day the question
  is about, `lock_at` = 09:30 UTC on the batch day, as the dataset's column docs state). A
  question with a scoring-eligible resolution is `resolved`; every other one is `pending`. The
  copy omits voided questions from `resolutions`, so they also appear as `pending`: neither
  state is scored, so the tool's numbers are the same.
- `predictions.csv`: one row per forecast (`status` `forecast`, `issued_at` = `created_at`) and
  one per recorded skip (`status` `skipped`, `reason` = the skip's reason code).

Nothing is computed here beyond reformatting; the tool does all scoring. Reads Parquet with
DuckDB, from a local folder or an `hf://datasets/...` prefix.
"""

from __future__ import annotations

import csv
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path

import duckdb

#: The lock of every question: 09:30 UTC on its batch day (`analytics.sql.COLUMN_DOCS`,
#: `Settings.lock_time_utc`); a test keeps the three equal.
LOCK_UTC = time(9, 30)
CASE_COLUMNS = ("case_id", "group_day", "lock_at", "outcome_state", "outcome")
PREDICTION_COLUMNS = ("case_id", "model_id", "status", "probability", "issued_at", "reason")


@dataclass(frozen=True)
class AuditInput:
    """Rows for the two CSV files, in a stable order."""

    cases: list[dict[str, str]]
    predictions: list[dict[str, str]]


def _iso(epoch_us: int) -> str:
    return (datetime(1970, 1, 1, tzinfo=UTC) + timedelta(microseconds=epoch_us)).isoformat()


def _lock_at(batch_date: date) -> str:
    return datetime.combine(batch_date, LOCK_UTC, tzinfo=UTC).isoformat()


def audit_input(
    data: str, since: date | None = None, forecasters: Sequence[str] | None = None
) -> AuditInput:
    """Read `questions`, `resolutions`, `forecasts` and `skips` under the prefix `data`.

    `data` ends with `/` (a folder or `hf://datasets/<ns>/forecast-arena/data/`). `since` keeps
    questions asked on or after that day (the official start, for the official record);
    `forecasters` keeps only those ids (default: all)."""
    con = duckdb.connect(":memory:")
    where = "WHERE q.batch_date >= ?" if since else ""
    params: list[object] = [since] if since else []
    rows = con.execute(
        f"""SELECT q.question_id, q.batch_date, q.target_date, r.outcome
            FROM '{data}questions.parquet' q
            LEFT JOIN '{data}resolutions.parquet' r USING (question_id)
            {where}
            ORDER BY q.question_id""",  # noqa: S608
        params,
    ).fetchall()
    cases = [
        {
            "case_id": qid,
            "group_day": target.isoformat(),
            "lock_at": _lock_at(batch),
            "outcome_state": "pending" if outcome is None else "resolved",
            "outcome": "" if outcome is None else str(int(outcome)),
        }
        for qid, batch, target, outcome in rows
    ]
    keep = {c["case_id"] for c in cases}
    wanted = set(forecasters) if forecasters else None

    def take(qid: str, fid: str) -> bool:
        return qid in keep and (wanted is None or fid in wanted)

    predictions: list[dict[str, str]] = []
    for qid, fid, p, us in con.execute(
        f"""SELECT question_id, forecaster_id, probability, epoch_us(created_at)
            FROM '{data}forecasts.parquet' ORDER BY question_id, forecaster_id"""  # noqa: S608
    ).fetchall():
        if take(qid, fid):
            predictions.append(
                {
                    "case_id": qid,
                    "model_id": fid,
                    "status": "forecast",
                    "probability": repr(float(p)),
                    "issued_at": _iso(int(us)),
                    "reason": "",
                }
            )
    for qid, fid, reason in con.execute(
        f"""SELECT question_id, forecaster_id, reason_code
            FROM '{data}skips.parquet' ORDER BY question_id, forecaster_id"""  # noqa: S608
    ).fetchall():
        if take(qid, fid):
            predictions.append(
                {
                    "case_id": qid,
                    "model_id": fid,
                    "status": "skipped",
                    "probability": "",
                    "issued_at": "",
                    "reason": reason,
                }
            )
    predictions.sort(key=lambda r: (r["case_id"], r["model_id"]))
    return AuditInput(cases, predictions)


def _write(path: Path, columns: Sequence[str], rows: list[dict[str, str]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(columns), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def write_audit_input(
    data: str, out: Path, since: date | None = None, forecasters: Sequence[str] | None = None
) -> AuditInput:
    """Write `cases.csv` and `predictions.csv` into `out` and return their rows."""
    got = audit_input(data, since, forecasters)
    out.mkdir(parents=True, exist_ok=True)
    _write(out / "cases.csv", CASE_COLUMNS, got.cases)
    _write(out / "predictions.csv", PREDICTION_COLUMNS, got.predictions)
    return got
