"""T470: the shadow runner reproduces `ml` from the baked ledger copy, offline, without writing."""

import gzip
import hashlib
import json
from datetime import UTC, date, datetime
from pathlib import Path

import pytest
from test_all_domains import BATCH, domains

from arena.clock import FixedClock
from arena.config import Settings
from arena.ledger import Ledger
from arena.llm.client import FakeLLM
from arena.models import Forecast, Question
from arena.ops import shadow_run
from arena.ops.jobs import evening, morning
from arena.ops.shadow_parity import compare, parse_jsonl
from arena.ops.wiring import build_forecasters

GOOD = json.dumps({"probability": 0.5, "rationale": "Fake.", "key_factors": []})


class FakeS3:
    def __init__(self) -> None:
        self.objects: dict[tuple[str, str], bytes] = {}

    def put_object(self, *, Bucket: str, Key: str, Body: bytes, ContentType: str) -> None:
        assert ContentType == "application/x-ndjson"
        self.objects[(Bucket, Key)] = Body


def _tree_hash(root: Path) -> str:
    h = hashlib.sha256()
    for p in sorted(root.rglob("*")):
        if p.is_file():
            h.update(p.relative_to(root).as_posix().encode() + p.read_bytes())
    return h.hexdigest()


@pytest.fixture(scope="module")
def ledger(tmp_path_factory: pytest.TempPathFactory) -> Ledger:
    led = Ledger(tmp_path_factory.mktemp("shadow") / "ledger")
    doms = domains([])
    clock = FixedClock(datetime(2026, 11, 11, 18, tzinfo=UTC))
    evening(led, BATCH, clock, doms)
    clock.set(datetime(2026, 11, 12, 5, 30, tzinfo=UTC))
    fcs, _ = build_forecasters(
        led,
        doms,
        Settings.from_env({"ARENA_LLM_QUESTIONS_PER_DOMAIN": "2"}),
        BATCH,
        llm=FakeLLM(lambda s, t, tl: GOOD),
        clock=clock,
    )
    morning(led, BATCH, clock, doms, fcs)
    return led


def test_replay_matches_the_ledger_and_changes_nothing(ledger: Ledger) -> None:
    before = _tree_hash(ledger.root)
    s3 = FakeS3()
    out = shadow_run.run(ledger.root, "bucket", s3)
    assert _tree_hash(ledger.root) == before  # the ledger copy is read-only (I2)
    assert out["batch"] == BATCH.isoformat() and out["not_replayed"] == ["base_rate", "persistence"]
    body = s3.objects[("bucket", f"shadow/{BATCH.isoformat()}/forecasts.jsonl")].decode()
    rows = parse_jsonl(body)
    assert out["rows"] == len(rows) and out["with_probability"] > 0
    ledger_rows = [
        r.model_dump(mode="json")
        for _, r in ledger.iter_family("forecasts")
        if isinstance(r, Forecast) and r.forecaster_id == "ml"
    ]
    report = compare(ledger_rows, rows, {"ml"})
    assert report["compared"] == len(ledger_rows) > 0
    assert report["identical"], report


def test_a_question_without_a_snapshot_is_a_row_without_a_probability(
    ledger: Ledger, tmp_path: Path
) -> None:
    path = f"questions/2026/11/{BATCH.day:02d}.jsonl"
    qs = [q for q in ledger.read(path) if isinstance(q, Question)]
    snap = ledger.abspath(f"snapshots/power/2026/11/{BATCH.day:02d}/morning_context.json.gz")
    saved = snap.read_bytes()
    try:
        snap.write_bytes(gzip.compress(b"{}"))
        rows = shadow_run.replay(ledger, BATCH)
    finally:
        snap.write_bytes(saved)
    power = {q.question_id for q in qs if q.domain == "power"}
    gone = [r for r in rows if r["question_id"] in power]
    assert gone and all(r["probability"] is None and r["reason"] == "no_context" for r in gone)


def test_no_sealed_batch_is_an_error(tmp_path: Path) -> None:
    with pytest.raises(RuntimeError):
        shadow_run.run(tmp_path, "b", FakeS3())


def test_an_explicit_batch_is_used(ledger: Ledger) -> None:
    s3 = FakeS3()
    out = shadow_run.run(ledger.root, "b", s3, date.fromisoformat(BATCH.isoformat()))
    assert out["key"].startswith(f"shadow/{BATCH.isoformat()}/")
