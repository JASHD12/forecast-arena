"""T471: the shadow-parity comparison (pure functions and the CLI)."""

import json

from click.testing import CliRunner

from arena.cli import main
from arena.ops.shadow_parity import compare

L = [
    {"question_id": "q1", "forecaster_id": "ml", "probability": 0.30},
    {"question_id": "q1", "forecaster_id": "base_rate", "probability": 0.50},
    {"question_id": "q2", "forecaster_id": "ml", "probability": None, "skip": "x"},
]


def test_identical_batches_match():
    r = compare(L, list(L))
    assert r["identical"] and r["compared"] == 2 and r["matching"] == 2


def test_difference_and_one_sided_rows_are_reported():
    s = [
        {"question_id": "q1", "forecaster_id": "ml", "probability": 0.31},
        {"question_id": "q9", "forecaster_id": "ml", "probability": 0.1},
    ]
    r = compare(L, s)
    assert not r["identical"] and r["differing"][0]["shadow"] == 0.31
    assert r["only_in_ledger"] == [["q1", "base_rate"]] and r["only_in_shadow"] == [["q9", "ml"]]


def test_forecaster_filter_and_tolerance():
    s = [{"question_id": "q1", "forecaster_id": "ml", "probability": 0.3000001}]
    assert compare(L, s, {"ml"}, tolerance=1e-3)["identical"]
    assert not compare(L, s, {"ml"})["identical"]


def test_cli_exit_code(tmp_path):
    a, b = tmp_path / "a.jsonl", tmp_path / "b.jsonl"
    a.write_text("\n".join(json.dumps(x) for x in L), encoding="utf-8")
    b.write_text("\n".join(json.dumps(x) for x in L), encoding="utf-8")
    ok = CliRunner().invoke(main, ["health", "shadow-parity", str(a), str(b)])
    assert ok.exit_code == 0 and '"identical": true' in ok.output
    b.write_text(json.dumps({**L[0], "probability": 0.9}), encoding="utf-8")
    bad = CliRunner().invoke(main, ["health", "shadow-parity", str(a), str(b)])
    assert bad.exit_code == 1
