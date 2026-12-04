"""T480: the install-free gate answers exactly like `arena.ops.schedule.is_due`."""

import importlib.util
import itertools
import subprocess
import sys
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest

from arena.ledger import Ledger, layout
from arena.ops import jobs, schedule

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("gate_due", ROOT / "scripts" / "gate_due.py")
assert spec and spec.loader
gate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gate)


def test_constants_match_the_library() -> None:
    assert gate.LOCK == jobs.LOCK
    assert gate.EVENING_EARLIEST == jobs.EVENING_EARLIEST
    assert gate.PLAYERS_EARLIEST == schedule.PLAYERS_EARLIEST
    assert tuple(gate.JOBS) == tuple(schedule.JOBS)


@pytest.mark.parametrize("job", ["morning", "evening", "players"])
def test_same_answer_as_is_due_over_a_grid(tmp_path: Path, job: str) -> None:
    day = date(2026, 12, 4)
    for sealed, published in itertools.product([False, True], repeat=2):
        led = Ledger(tmp_path / f"l{int(sealed)}{int(published)}")
        led.root.mkdir(parents=True)
        if sealed:
            p = led.abspath(layout.batch_seal_path(day))
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text("{}")
        if published:
            p = led.abspath(layout.questions_path(day + timedelta(days=1)))
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text("")
        for minutes in range(0, 24 * 60, 7):
            now = datetime(2026, 12, 4, tzinfo=UTC) + timedelta(minutes=minutes)
            want = schedule.is_due(job, now, led)
            got = gate.decide(job, now, lambda rel, led=led: led.exists(rel))
            assert got == (want.due, want.reason), (job, now, sealed, published)


def test_unknown_job_and_usage() -> None:
    with pytest.raises(ValueError):
        gate.decide("nope", datetime.now(UTC), lambda _: False)
    r = subprocess.run(
        [sys.executable, "-I", str(ROOT / "scripts" / "gate_due.py")], capture_output=True
    )
    assert r.returncode == 2


def test_an_unreadable_ledger_means_due(tmp_path: Path) -> None:
    out = tmp_path / "out"
    env = {
        "ARENA_LEDGER_REMOTE": str(tmp_path / "missing"),
        "GITHUB_OUTPUT": str(out),
        "PATH": "/usr/bin:/bin",
    }
    r = subprocess.run(
        [sys.executable, "-I", str(ROOT / "scripts" / "gate_due.py"), "morning"],
        capture_output=True,
        text=True,
        env=env,
    )
    assert r.returncode == 0 and "treating as due" in r.stdout
    assert out.read_text() == "due=true\n"


def test_a_real_git_ledger_is_read_without_a_checkout(tmp_path: Path) -> None:
    src = tmp_path / "src"
    day = date(2026, 12, 4)
    seal = src / layout.batch_seal_path(day)
    seal.parent.mkdir(parents=True)
    seal.write_text("{}")
    git = lambda *a: subprocess.run(["git", *a], cwd=src, check=True, capture_output=True)  # noqa: E731
    git("init", "-q", "-b", "ledger")
    git("add", "-A")
    git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "x")
    exists = gate._git_exists(str(src), "ledger")
    assert exists(layout.batch_seal_path(day)) is True
    assert exists(layout.batch_seal_path(day + timedelta(days=1))) is False
