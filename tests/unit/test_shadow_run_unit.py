"""T470 (unit side): the runner's plumbing with the replay and the ledger stubbed out."""

import sys
import types
from datetime import date
from pathlib import Path
from typing import Any

import pytest

from arena.ops import shadow_run

ROWS = [
    {"question_id": "q1", "forecaster_id": "ml", "probability": 0.4},
    {"question_id": "q2", "forecaster_id": "ml", "probability": None, "reason": "no_context"},
]


class Bucket:
    def __init__(self) -> None:
        self.put: dict[str, Any] = {}

    def put_object(self, **kw: Any) -> None:
        self.put = kw


def test_run_writes_one_canonical_line_per_row(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(
        shadow_run, "sealed_batches", lambda _l: [date(2026, 11, 1), date(2026, 11, 2)]
    )
    monkeypatch.setattr(shadow_run, "replay", lambda _l, _b: ROWS)
    b = Bucket()
    out = shadow_run.run(tmp_path, "bk", b)
    assert out["batch"] == "2026-11-02" and out["rows"] == 2 and out["with_probability"] == 1
    assert b.put["Key"] == "shadow/2026-11-02/forecasts.jsonl"
    assert b.put["Body"].decode() == shadow_run.to_jsonl(ROWS)
    assert shadow_run.to_jsonl(ROWS).count("\n") == 2


def test_handler_uses_the_environment_and_an_optional_batch(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    b = Bucket()
    fake = types.SimpleNamespace(client=lambda name: b)
    monkeypatch.setitem(sys.modules, "boto3", fake)
    monkeypatch.setenv("SHADOW_LEDGER_DIR", str(tmp_path))
    monkeypatch.setenv("SHADOW_BUCKET", "bk")
    monkeypatch.setattr(shadow_run, "replay", lambda _l, _b: ROWS)
    out = shadow_run.handler({"batch": "2026-11-05"})
    assert out["batch"] == "2026-11-05" and b.put["Bucket"] == "bk"


def test_names_carry_only_the_domain_name() -> None:
    assert [d.name for d in shadow_run._Names(["power", "crypto"])] == ["power", "crypto"]
