"""T577: `scripts/status.py` reads owner ids with two or three digits."""

from __future__ import annotations

import importlib.util
import subprocess
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("status_script", ROOT / "scripts" / "status.py")
assert spec and spec.loader
status = importlib.util.module_from_spec(spec)
sys.modules["status_script"] = status
spec.loader.exec_module(status)

TASKS = """
- [x] T001 · done first
- [ ] T002 · needs a three-digit owner item (deps: T001; needs: H100). Done when: x
- [ ] T003 · needs a two-digit owner item (deps: -; needs: H99). Done when: x
- [ ] T004 · after T002 (deps: T002). Done when: x
"""


def _summary(human: str) -> dict[str, str]:
    tasks = status.parse_tasks(TASKS)
    return status.summarise(tasks, status.parse_human_done(human), date(2026, 12, 16))


def test_ticked_three_digit_item_unblocks_its_task() -> None:
    before = _summary("- [ ] H100 · open\n- [ ] H99 · open\n")
    assert before["READY"] == "0"
    assert before["NEEDS_HUMAN"] == "H100,H99"
    after = _summary("- [x] H100 · ticked\n- [ ] H99 · open\n")
    assert after["READY"] == "1"
    assert after["NEXT_TASK"].startswith("T002 ·")
    assert after["NEEDS_HUMAN"] == "H99"
    # T002 and T004 are now reachable by the agent; T003 still waits on H99
    assert after["OPEN_AGENT_TASKS"] == "2"


def test_two_digit_items_still_parse() -> None:
    text = "- [x] H99 · a\n- [X] H07 · b\n- [ ] H08 · c\n"
    assert status.parse_human_done(text) == {"H99", "H07"}


def test_four_digit_ids_are_not_owner_items() -> None:
    assert status.parse_human_done("- [x] H1000 · not an id\n") == set()


def test_report_on_the_real_files_runs() -> None:
    out = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "status.py")],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    keys = [line.split("=", 1)[0] for line in out.splitlines()]
    assert keys == [
        "DONE",
        "OPEN",
        "READY",
        "BLOCKED",
        "WAITING_ON_HUMAN",
        "OPEN_AGENT_TASKS",
        "NEXT_TASK",
        "NEEDS_HUMAN",
        "WAIT_EXPIRED",
    ]
