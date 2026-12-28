"""T547: the technical report is current and every number in it comes from its JSON (I5)."""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

#: Numbers that belong to the method, not to the data (SPEC 10 and the pre-registration).
METHOD = {"0.01", "0.99", "2000", "09", "30", "256", "0.05", "60", "50", "0.25", "0.5", "1.5"}


def test_report_is_current() -> None:
    r = subprocess.run(
        [sys.executable, "scripts/tech_report.py", "--check"],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    assert r.returncode == 0, r.stdout + r.stderr


def test_every_number_in_the_report_is_in_its_json() -> None:
    text = (ROOT / "docs" / "report" / "forecast-arena-report.md").read_text(encoding="utf-8")
    data = (ROOT / "docs" / "report" / "readout.json").read_text(encoding="utf-8")
    text = re.sub(r"\(\.\./[^)]*\)|https://\S+|`[^`]*`", "", text)  # paths, links and code
    numbers = set(re.findall(r"(?<![\w.])\d+(?:\.\d+)?", text))
    # the read-out table rounds: differences to 4 decimals, p-values to 3
    rounded = {
        f"{abs(c[key]):.{digits}f}"
        for r in json.loads(data)["readout"].values()
        for c in [*r.get("overall", []), *r.get("topics", [])]
        for key, digits in (("diff", 4), ("low", 4), ("high", 4), ("p_holm", 3))
        if c[key] is not None
    }
    stray = sorted(n for n in numbers if n not in data and n not in METHOD | rounded)
    assert not stray, f"numbers typed into the report text: {stray}"


def test_pending_windows_show_no_score_and_complete_ones_render_a_table() -> None:
    import tech_report as tr

    data = json.loads((ROOT / "docs" / "report" / "readout.json").read_text(encoding="utf-8"))
    pending = {"window": "r1", "status": "pending", "official_days": 21, "needed": 30}
    assert "pending" in tr._readout_section(pending) and "Brier" not in tr._readout_section(pending)
    row = {
        "a": "agent",
        "b": "ml",
        "slice": "overall",
        "n": 400,
        "days": 30,
        "brier_a": 0.2,
        "brier_b": 0.19,
        "diff": 0.01,
        "low": -0.002,
        "high": 0.021,
        "p_value": 0.1,
        "p_holm": 0.2,
        "label": "no difference shown",
    }
    done = {
        "window": "r1",
        "status": "complete",
        "first_day": "2026-11-23",
        "last_day": "2026-12-22",
        "common_questions": 400,
        "overall": [row],
        "topics": [],
    }
    section = tr._readout_section(done)
    assert "| `agent` vs `ml` | overall | 400 | +0.0100 [-0.0020, +0.0210] | 0.200 |" in section
    html = tr.to_html(tr.render(data))
    assert "<table" not in html or "<th>" in html
    assert "**" not in html and "<strong>" in html
