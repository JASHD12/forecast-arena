"""The shadow runner (T470): replay the `ml` forecaster of a sealed batch on another cloud.

It reads the ledger copy baked into the image (never the network, never a write to that ledger),
rebuilds each question's as-of context from the stored `morning_context` snapshot, and runs the
live `ml` forecaster with the clock fixed at the time of the original forecast. The rows go to an
object store; `arena health shadow-parity` compares them with the ledger (T471). A difference is a
finding about reproducibility, never a reason to touch a ledger record (I1, I2).

Only `ml` is replayed: `base_rate` and `persistence` read price and load histories from the network
(`ReplayHistory`), which a no-network job must not do, so they are left out and the output says so.
Nothing here is a forecast of record (I1, I4).
"""

from __future__ import annotations

import gzip
import json
import os
from collections.abc import Sequence
from datetime import UTC, date, datetime, time
from pathlib import Path
from typing import Any

from arena.ledger import layout
from arena.ledger.store import Ledger
from arena.models import Forecast, Question, Skip
from arena.ops.wiring import live_ml

FORECASTER = "ml"
EXCLUDED = ("base_rate", "persistence")  # network-bound histories: not replayed offline
DEFAULT_MORNING = time(9, 0)  # used only when the ledger has no `ml` forecast for the question


def sealed_batches(ledger: Ledger) -> list[date]:
    """Batch days that are sealed and have at least one morning snapshot, oldest first."""
    out: list[date] = []
    for rel in ledger.list_files("chain/batch"):
        d = layout.batch_seal_date(rel)
        if d is not None and ledger.exists(layout.questions_path(d)):
            out.append(d)
    return sorted(set(out))


def _snapshot(ledger: Ledger, domain: str, batch: date) -> dict[str, Any]:
    rel = f"{layout.snapshot_dir(domain, batch)}/morning_context.json.gz"
    if not ledger.exists(rel):
        return {}
    data = json.loads(gzip.decompress(ledger.read_bytes(rel)))
    return data if isinstance(data, dict) else {}


def replay(ledger: Ledger, batch: date) -> list[dict[str, Any]]:
    """Rows `{question_id, forecaster_id, probability | None, reason}` for the batch's questions.

    The time handed to the model is the `created_at` of the ledger's own `ml` record for the
    question (so registry champions are selected as they were), else 09:00 UTC of the batch day.
    A question without a stored context, or a skip, is a row without a probability (I6).
    """
    questions = [q for q in ledger.read(layout.questions_path(batch)) if isinstance(q, Question)]
    recorded: dict[str, datetime] = {}
    for r in ledger.read(layout.forecasts_path(batch)):
        if isinstance(r, (Forecast, Skip)) and r.forecaster_id == FORECASTER:
            recorded[r.question_id] = r.created_at
    default = datetime.combine(batch, DEFAULT_MORNING, tzinfo=UTC)
    domains = sorted({q.domain for q in questions})
    snaps = {d: _snapshot(ledger, d, batch) for d in domains}
    first = min(recorded.values(), default=default)
    ml = live_ml(ledger, _Names(domains), first)
    rows: list[dict[str, Any]] = []
    for q in sorted(questions, key=lambda x: x.question_id):
        ctx = snaps.get(q.domain, {}).get(q.question_id)
        base = {"question_id": q.question_id, "forecaster_id": FORECASTER}
        if ctx is None:
            rows.append({**base, "probability": None, "reason": "no_context"})
            continue
        res = ml.forecast(q, ctx, recorded.get(q.question_id, default))
        if isinstance(res, Forecast):
            rows.append({**base, "probability": res.probability, "version": res.forecaster_version})
        else:
            rows.append({**base, "probability": None, "reason": res.reason_code})
    return rows


class _Names(list[Any]):
    """The part of a Domain `live_ml` reads: its name."""

    def __init__(self, names: Sequence[str]) -> None:
        super().__init__(type("D", (), {"name": n})() for n in names)


def to_jsonl(rows: Sequence[dict[str, Any]]) -> str:
    """One canonical JSON object per line."""
    return "".join(json.dumps(r, sort_keys=True) + "\n" for r in rows)


def run(
    ledger_dir: Path | str,
    bucket: str,
    client: Any,
    batch: date | None = None,
) -> dict[str, Any]:
    """Replay one batch (default: the newest sealed one) and put the rows in the bucket."""
    ledger = Ledger(ledger_dir)
    if batch is None:
        days = sealed_batches(ledger)
        if not days:
            raise RuntimeError("the image holds no sealed batch to replay")
        batch = days[-1]
    rows = replay(ledger, batch)
    key = f"shadow/{batch.isoformat()}/forecasts.jsonl"
    client.put_object(
        Bucket=bucket, Key=key, Body=to_jsonl(rows).encode(), ContentType="application/x-ndjson"
    )
    return {
        "batch": batch.isoformat(),
        "key": key,
        "rows": len(rows),
        "with_probability": sum(r["probability"] is not None for r in rows),
        "forecasters": [FORECASTER],
        "not_replayed": list(EXCLUDED),
    }


def handler(event: dict[str, Any], context: Any = None) -> dict[str, Any]:
    """AWS Lambda entry point. `event["batch"]` (YYYY-MM-DD) is optional."""
    import boto3

    day = event.get("batch") if isinstance(event, dict) else None
    return run(
        os.environ.get("SHADOW_LEDGER_DIR", "/var/task/ledger"),
        os.environ["SHADOW_BUCKET"],
        boto3.client("s3"),
        date.fromisoformat(day) if day else None,
    )
