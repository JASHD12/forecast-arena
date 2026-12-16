#!/usr/bin/env python3
"""Install-free "is the job due?" gate for the scheduled workflows (T480).

Run as `python3 -I scripts/gate_due.py <job>` (standard library and `git` only), so the gate jobs
need no virtual environment and no `make setup`. It answers exactly like `arena.ops.schedule.is_due`
(`tests/unit/test_gate_due.py` compares the two over a grid of times and ledger states). The gate
never decides what a job writes; the job still enforces the lock, the window and idempotency.

It reads the ledger branch without a checkout: `git fetch --depth=1 --filter=blob:none` brings only
the tree, and `git cat-file -e` asks whether the seal or questions file exists. Writes
`due=true|false` to $GITHUB_OUTPUT. If the ledger cannot be read the answer is `due` (a wrong "due"
only costs a run that writes nothing; a wrong "not due" could lose a batch).
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from collections.abc import Callable
from datetime import UTC, datetime, time, timedelta

# Mirrors of arena.ops.jobs.LOCK / EVENING_EARLIEST and arena.ops.schedule.PLAYERS_EARLIEST;
# tests/unit/test_gate_due.py fails if they drift.
LOCK = time(9, 30)
EVENING_EARLIEST = time(16, 0)
PLAYERS_EARLIEST = time(8, 30)
JOBS = ("evening", "morning", "players")


def _ymd(d: datetime | object) -> str:
    return f"{d.year:04d}/{d.month:02d}/{d.day:02d}"  # type: ignore[attr-defined]


def decide(job: str, now: datetime, exists: Callable[[str], bool]) -> tuple[bool, str]:
    """(due, reason) for `job` at `now`; `exists(path)` tells whether a ledger file exists."""
    now = now.astimezone(UTC)
    today = now.date()
    lock = datetime.combine(today, LOCK, tzinfo=UTC)
    if job == "morning":
        if exists(f"chain/batch/{today.isoformat()}.json"):
            return False, f"batch {today} already sealed"
        if now >= lock:
            return False, f"after the {LOCK:%H:%M} UTC lock; nothing can be written"
        return True, f"batch {today} not sealed and the lock is ahead"
    if job == "evening":
        batch = today + timedelta(days=1)
        if now.time() < EVENING_EARLIEST:
            return False, f"before {EVENING_EARLIEST:%H:%M} UTC"
        if exists(f"questions/{_ymd(batch)}.jsonl"):
            return False, f"questions for {batch} already published"
        return True, f"no questions for {batch} yet"
    if job == "players":
        if now.time() < PLAYERS_EARLIEST:
            return False, f"before {PLAYERS_EARLIEST:%H:%M} UTC"
        if now >= lock:
            return False, f"after the {LOCK:%H:%M} UTC lock"
        return True, "inside the players' window before the lock"
    raise ValueError(f"unknown job {job!r}; expected one of {', '.join(JOBS)}")


def _git_exists(remote: str, branch: str) -> Callable[[str], bool]:
    tmp = tempfile.mkdtemp(prefix="gate-")
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}

    def run(*args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["git", *args], cwd=tmp, env=env, capture_output=True, text=True, check=False
        )

    run("init", "-q")
    fetched = run("fetch", "-q", "--depth=1", "--filter=blob:none", remote, branch)
    if fetched.returncode != 0:
        raise RuntimeError(fetched.stderr.strip()[:200] or "git fetch failed")
    return lambda path: run("cat-file", "-e", f"FETCH_HEAD:{path}").returncode == 0


def main(argv: list[str]) -> int:
    """CLI entry: `gate_due.py <job>`; prints the answer and writes `due=` for Actions."""
    if len(argv) != 2 or argv[1] not in JOBS:
        print(f"usage: gate_due.py {{{'|'.join(JOBS)}}}", file=sys.stderr)
        return 2
    job, now = argv[1], datetime.now(UTC)
    try:
        remote = os.environ["ARENA_LEDGER_REMOTE"]
        due, reason = decide(
            job, now, _git_exists(remote, os.environ.get("LEDGER_BRANCH", "ledger"))
        )
    except (KeyError, RuntimeError, OSError) as exc:
        due, reason = True, f"ledger unreadable ({type(exc).__name__}); treating as due"
    print(f"{job}: {'due' if due else 'not due'} ({reason})")
    out = os.environ.get("GITHUB_OUTPUT")
    if out:
        with open(out, "a", encoding="utf-8") as fh:  # noqa: PTH123
            fh.write(f"due={'true' if due else 'false'}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
