"""T540-T545: the hiring front (plan "big tech interviews", Part A)."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))


def test_every_lab_result_belongs_to_exactly_one_area() -> None:
    """T541: the lab index has five areas; a new result file must be placed in one of them."""
    from arena.lab.results import LAB_GROUPS, grouped, lab_group, load_lab_results

    results = load_lab_results(ROOT / "evals" / "results")
    assert len(LAB_GROUPS) == 5
    members = [m for _, ms in LAB_GROUPS for m in ms]
    assert len(members) == len(set(members)), "an experiment is in two areas"
    missing = [r.experiment for r in results if lab_group(r.experiment) is None]
    assert not missing, f"put these in an area of LAB_GROUPS: {missing}"
    assert sum(len(rs) for _, rs in grouped(results)) == len(results)


def test_authorship_page_is_current_and_counts_agents_honestly() -> None:
    """T542: the page is regenerated from the JSON; agent commits under the owner's name with
    "(agent)" count as the agent's, never as the owner's."""
    import authorship_stats as a

    r = subprocess.run(
        [sys.executable, "scripts/authorship_stats.py", "--check"],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    assert r.returncode == 0, r.stdout + r.stderr
    counts = a.count_commits(
        [
            "Claude|a|T1: x",
            "Jashdeep Singh (agent)|b|T2: y",
            "Jashdeep Singh|c|by hand",
            "Codex|d|T3: z",
            "Jashdeep Singh|e f|Merge pull request #9 from x",
            "Claude|g h|Merge main into branch",
        ]
    )
    assert counts["agent_commits"] == 3 and counts["owner_commits"] == 1
    assert counts["pull_requests_merged"] == 1 and counts["owner_merges"] == 1
    assert counts["agent_merges"] == 1
    data = json.loads((ROOT / "docs" / "data" / "authorship.json").read_text())
    page = (ROOT / "docs" / "HOW_THIS_WAS_BUILT.md").read_text()
    assert f"| {data['agent_commits']} (" in page and "written by AI coding agents" in page


def test_cv_drafts_lead_with_experience_and_copy_numbers_from_results() -> None:
    """T544: both CV drafts put work experience before the project; the project numbers come from
    the result files, and the owner's own text is copied, not rewritten."""
    import cv_bullets as cv

    bat = cv._res("lab-decision-value-r1.json")["metrics"]["battery / model_risk"]
    source = (ROOT / "site_content" / "profile_cv.md").read_text(encoding="utf-8")
    for country, path in cv.CV_OUT.items():
        text = path.read_text(encoding="utf-8")
        assert text == cv.render_cv(country)
        assert text.index("## Work experience") < text.index("## Project: Forecast Arena")
        assert f"saves {bat['saving_eur_year']:.0f} EUR a year" in text
        assert "Paytm Money" in text and "Paytm Money" in source
        assert "@" not in text  # contact details are added by the owner, not generated
    assert "## Languages" in cv.CV_OUT["germany"].read_text()
    assert "## Languages" not in cv.CV_OUT["india"].read_text()
