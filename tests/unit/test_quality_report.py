"""T586: docs/data/quality.json describes the code, and its check catches a stale file."""

from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("quality_report", ROOT / "scripts/quality_report.py")
assert _spec and _spec.loader
qr = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(qr)


def test_committed_report_is_current() -> None:
    out = subprocess.run(
        [sys.executable, "scripts/quality_report.py", "--check"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert out.returncode == 0, out.stdout


def test_small_drift_passes_large_drift_and_list_changes_fail() -> None:
    new = {"source_lines": 1000, "ruff_families": ["E", "F"], "longest_function": {"lines": 9}}
    assert qr.stale({**new, "source_lines": 1040}, new) == []
    assert qr.stale({**new, "source_lines": 1100}, new)
    assert qr.stale({**new, "ruff_families": ["E"]}, new)
    assert qr.stale({**new, "longest_function": {"lines": 8}}, new)


def test_rule_families() -> None:
    got = qr._families(["E", "PLR0913", "C901", "RUF", "C4", "T20"])
    assert got == ["C4", "C90", "E", "PLR", "RUF", "T20"]
