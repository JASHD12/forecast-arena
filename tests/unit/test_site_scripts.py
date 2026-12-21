"""T621: the logic of the scripts that every page loads, tested in Node."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

STATIC = Path(__file__).resolve().parents[2] / "src/arena/site/static"
pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="needs Node")


def _node(script: str, expr: str) -> object:
    path = json.dumps(str(STATIC / script))
    code = f"const m=require({path});console.log(JSON.stringify({expr}))"
    out = subprocess.run(["node", "-e", code], capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


def test_table_cells_sort_as_numbers_dates_or_text() -> None:
    cells = ["0.21", " 12% ", "2026-12-20", "Base rate", ""]
    assert _node("app.js", f"{json.dumps(cells)}.map(m.sortKey)") == [
        0.21, 12, "2026-12-20", "base rate", None,
    ]  # fmt: skip


@pytest.mark.parametrize(("asc", "want"), [(True, [1, 2, 10, None]), (False, [10, 2, 1, None])])
def test_empty_cells_stay_last_in_both_directions(asc: bool, want: list) -> None:
    got = _node("app.js", f"[10,null,1,2].sort((a,b)=>m.compareKeys(a,b,{json.dumps(asc)}))")
    assert got == want


@pytest.mark.parametrize(
    ("now", "want"),
    [
        ("2026-12-21T08:00:00Z", {"past": False, "hours": 1, "minutes": 30}),
        ("2026-12-21T09:30:00Z", {"past": True, "hours": 24, "minutes": 0}),
        ("2026-12-31T22:00:00Z", {"past": True, "hours": 11, "minutes": 30}),
    ],
)
def test_time_until_the_next_lock(now: str, want: dict) -> None:
    assert _node("app.js", f"m.untilLock(new Date({json.dumps(now)}),'09:30')") == want


def test_the_page_finder_needs_every_word() -> None:
    directory = [
        ["Results", [["leaderboard.html", "Leaderboard", "scores of every forecaster"]]],
        ["Try it", [["play.html", "Play", "beat the AI forecaster"]]],
    ]
    find = f"((q)=>m.matching(m.listPages({json.dumps(directory)}),q).map((p)=>p.href))"
    assert _node("portfolio.js", f"{find}('forecaster')") == ["leaderboard.html", "play.html"]
    assert _node("portfolio.js", f"{find}(' AI  Try ')") == ["play.html"]
    assert _node("portfolio.js", f"{find}('nothing here')") == []
    assert len(_node("portfolio.js", f"{find}('')")) == 2  # type: ignore[arg-type]
