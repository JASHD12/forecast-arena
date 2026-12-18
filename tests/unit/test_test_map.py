"""T589: tests/README.md lists every unit test file by package (scripts/test_map.py)."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_map_is_current() -> None:
    out = subprocess.run(
        [sys.executable, "scripts/test_map.py", "--check"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert out.returncode == 0, out.stdout


def test_every_test_file_is_in_the_map() -> None:
    text = (ROOT / "tests" / "README.md").read_text(encoding="utf-8")
    for path in sorted((ROOT / "tests" / "unit").glob("test_*.py")):
        assert f"(unit/{path.name})" in text, path.name
