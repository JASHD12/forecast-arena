"""How this project was built, in numbers: who wrote the commits, who merged them, what was decided.

    python scripts/authorship_stats.py --collect   # reads `git log` and the project records,
                                                   # writes docs/data/authorship.json
    python scripts/authorship_stats.py             # writes docs/HOW_THIS_WAS_BUILT.md from the JSON
    python scripts/authorship_stats.py --check     # fails if the Markdown is stale (no git needed)

T542 (plan "big tech interviews", Part A3). The page states plainly that AI coding agents wrote
almost all of the code and that the owner specified, decided, reviewed and merged it. Every figure
is counted here from git or from files in the repository (I5); nothing is typed. `--collect`
refuses a shallow clone, because a shallow history would undercount.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "docs" / "data" / "authorship.json"
OUT = ROOT / "docs" / "HOW_THIS_WAS_BUILT.md"
OWNER = "Jashdeep Singh"
#: Author names that are AI coding agents. "(agent)" marks commits an agent made under the
#: owner's name; they are counted as the agent's, never as the owner's.
AGENT_NAMES = ("Claude", "Codex")


def is_agent(author: str) -> bool:
    """True for commits written by an AI coding agent."""
    return author in AGENT_NAMES or "(agent)" in author


def _git(*args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=ROOT, check=True, capture_output=True, text=True
    ).stdout


def count_commits(lines: list[str]) -> dict[str, int]:
    """Count `author|parents|subject` lines into agent, owner and other commits and merges."""
    out = {
        "agent_commits": 0,
        "owner_commits": 0,
        "other_commits": 0,
        "owner_merges": 0,
        "agent_merges": 0,
        "pull_requests_merged": 0,
    }
    for line in lines:
        if not line.strip():
            continue
        author, parents, subject = line.split("|", 2)
        merge = len(parents.split()) > 1
        if merge:
            if subject.startswith("Merge pull request #"):
                out["pull_requests_merged"] += 1
            if author == OWNER:
                out["owner_merges"] += 1
            elif is_agent(author):
                out["agent_merges"] += 1
            continue
        if is_agent(author):
            out["agent_commits"] += 1
        elif author == OWNER:
            out["owner_commits"] += 1
        else:
            out["other_commits"] += 1
    return out


def project_counts(root: Path) -> dict[str, int]:
    """Counts from the project records the owner and the agent keep."""
    tasks = (root / "docs" / "project" / "TASKS.md").read_text(encoding="utf-8")
    decisions = (root / "docs" / "project" / "DECISIONS.md").read_text(encoding="utf-8")
    todo = (root / "docs" / "project" / "HUMAN_TODO.md").read_text(encoding="utf-8")
    agents = (root / "AGENTS.md").read_text(encoding="utf-8")
    return {
        "tasks_done": len(re.findall(r"^- \[x\]", tasks, re.M)),
        "tasks_open": len(re.findall(r"^- \[[ !]\]", tasks, re.M)),
        "decisions": len(re.findall(r"^## ", decisions, re.M)),
        "preregistrations": len(list((root / "lab" / "prereg").glob("*.md"))),
        "owner_items_done": len(re.findall(r"^- \[x\] H\d+", todo, re.M)),
        "integrity_rules": len(re.findall(r"^- \*\*I\d+\.", agents, re.M)),
        "lab_results": len(list((root / "evals" / "results").glob("lab-*.json"))),
        "test_files": len(list((root / "tests").rglob("test_*.py"))),
    }


CORE_EXERCISES = ("ledger_chain", "scoring", "asof")


def owner_exercises(root: Path) -> list[str]:
    """Core pieces the owner rebuilt by hand (T551): exercises in `exercises/core/` whose stubs no
    longer raise NotImplementedError. The tests there say whether they are right."""
    core = root / "exercises" / "core"
    return [
        name
        for name in CORE_EXERCISES
        if (core / f"{name}.py").is_file()
        and "raise NotImplementedError" not in (core / f"{name}.py").read_text(encoding="utf-8")
    ]


def collect() -> dict:
    """Read git and the records; refuse a shallow clone."""
    if _git("rev-parse", "--is-shallow-repository").strip() == "true":
        raise SystemExit("shallow clone: run `git fetch --unshallow` first, counts would be low")
    head = _git("rev-parse", "--short", "HEAD").strip()
    lines = _git("log", "HEAD", "--format=%an|%P|%s").splitlines()
    dates = _git("log", "HEAD", "--format=%cs").split()
    return {
        "as_of_commit": head,
        "first_day": min(dates),
        "last_day": max(dates),
        **count_commits(lines),
        **project_counts(ROOT),
    }


def render(d: dict, exercises: list[str]) -> str:
    """The Markdown page."""
    total = d["agent_commits"] + d["owner_commits"] + d["other_commits"]
    share = 100 * d["agent_commits"] / total if total else 0.0
    rows = [
        (
            'Commits written by AI coding agents (Claude, Codex, or marked "(agent)")',
            f"{d['agent_commits']} ({share:.0f}%)",
        ),
        ("Commits written by me by hand", d["owner_commits"]),
        ("Pull requests merged", f"{d['pull_requests_merged']} ({d['owner_merges']} merges by me)"),
        (
            "Tasks finished in the backlog (`docs/project/TASKS.md`)",
            f"{d['tasks_done']} ({d['tasks_open']} open or blocked)",
        ),
        ("Design decisions recorded with reasons (`docs/project/DECISIONS.md`)", d["decisions"]),
        ("Experiments pre-registered before they ran (`lab/prereg/`)", d["preregistrations"]),
        ("Lab results published, losers included (`evals/results/lab-*.json`)", d["lab_results"]),
        ("Owner-only steps I completed (`docs/project/HUMAN_TODO.md`)", d["owner_items_done"]),
        ("Integrity rules the agents may not break (`AGENTS.md`)", d["integrity_rules"]),
        ("Test files", d["test_files"]),
    ]
    table = "| | Count |\n|---|---|\n" + "\n".join(f"| {k} | {v} |" for k, v in rows)
    rebuilt = (
        ", ".join(f"`{e}`" for e in exercises)
        if exercises
        else "none yet (the exercises in `exercises/core/` are open)"
    )
    return f"""# How this project was built

Generated by `scripts/authorship_stats.py` from `git log` and the project records at commit
`{d["as_of_commit"]}` ({d["first_day"]} to {d["last_day"]}). Do not edit by hand.

## The short version

Forecast Arena was **specified, decided, reviewed and merged by me (Jashdeep Singh)** and
**written by AI coding agents** working from a specification and an operating
manual that I own. I say this up front because it is true and because the interesting part is how
the work was controlled, not who typed it.

{table}

## What I did

- **Wrote the specification and the rules.** `docs/SPEC.md` says what to build;
  `AGENTS.md` and `CLAUDE.md` say how an agent must work: forecast before truth, an append-only
  ledger, no leakage, no fabricated numbers, no silent substitutes, no tuning on the live record.
- **Made the decisions.** Which topics, which models go live, what a result must show before it
  counts, what to spend. An agent cannot change a scoring rule or a live model without my tick.
- **Reviewed and merged the pull requests** (the merge count is in the table).
- **Did the steps only a person may do** (accounts, budgets, repository settings), tracked in
  `docs/project/HUMAN_TODO.md`.

## What the agents did

Wrote the code, the tests, the workflows and the documentation, one task at a time, each task with
a "done when" check, `make check` green and CI green before the next.

## Why this is worth showing

- The integrity rules are **enforced by tests and CI**, not by trust: the ledger is hash-chained,
  every number on the site and in the README is computed from it by code, and a forecast written
  after its question locked is detectable by anyone (`arena ledger verify --git`).
- Negative results are published as they came out, because the rules say so.
- Running agents this way is a real engineering skill: specification, decomposition, review and
  verification. It is also a limit: I am rebuilding the core pieces by hand so that I can write and
  defend them without help (see below).

## Core pieces I have rebuilt by hand

{rebuilt}. The specs and tests are in `exercises/core/` (Part D of the plan).
"""


def main() -> int:
    if "--collect" in sys.argv:
        DATA.parent.mkdir(parents=True, exist_ok=True)
        DATA.write_text(json.dumps(collect(), indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(f"wrote {DATA.relative_to(ROOT)}")
    data = json.loads(DATA.read_text(encoding="utf-8"))
    text = render(data, owner_exercises(ROOT))
    if "--check" in sys.argv:
        ok = OUT.is_file() and OUT.read_text(encoding="utf-8") == text
        print("authorship page up to date" if ok else "authorship page is stale")
        return 0 if ok else 1
    OUT.write_text(text, encoding="utf-8")
    print(f"wrote {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
