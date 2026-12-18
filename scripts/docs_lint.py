"""Lint the agent's own memory files (warn-only unless --strict).

Checks (deterministic, no model): a repository path written in backticks in docs/owner,
docs/explainers, docs/project/PROGRESS.md or README.md must exist; a task id must not start two
TASKS lines. Prints one line per finding. Exit code 0 unless --strict and something was found.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TARGETS = ["README.md", "docs/project/PROGRESS.md"]
TARGETS += sorted(str(p.relative_to(ROOT)) for p in (ROOT / "docs").glob("owner/*.md"))
TARGETS += sorted(str(p.relative_to(ROOT)) for p in (ROOT / "docs").glob("explainers/*.md"))
PATH = re.compile(
    r"`((?:src|tests|scripts|docs|lab/prereg|infra|evals|site_ts|\.github)"
    r"/[A-Za-z0-9_./\-]+\.[a-z]{1,5})`"
)


def dead_paths() -> list[str]:
    """Backticked file paths that do not exist."""
    out = []
    for rel in TARGETS:
        f = ROOT / rel
        if not f.is_file():
            continue
        for n, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            for m in PATH.finditer(line):
                if not (ROOT / m.group(1)).exists():
                    out.append(f"{rel}:{n}: path does not exist: {m.group(1)}")
    return out


def duplicate_tasks() -> list[str]:
    """Task ids that start more than one line of TASKS.md."""
    seen: dict[str, int] = {}
    out = []
    tasks = ROOT / "docs/project/TASKS.md"
    if not tasks.is_file():
        return out
    for n, line in enumerate(tasks.read_text(encoding="utf-8").splitlines(), 1):
        m = re.match(r"- \[[ x!]\] (T\d+[a-z]?)\b", line)
        if m:
            if m.group(1) in seen:
                out.append(
                    f"docs/project/TASKS.md:{n}: {m.group(1)} also on line {seen[m.group(1)]}"
                )
            seen[m.group(1)] = n
    return out


def main() -> int:
    """Print findings; fail only with --strict."""
    found = dead_paths() + duplicate_tasks()
    for f in found:
        print("warning:", f)
    print(f"docs lint: {len(found)} finding(s)")
    return 1 if found and "--strict" in sys.argv else 0


if __name__ == "__main__":
    raise SystemExit(main())
