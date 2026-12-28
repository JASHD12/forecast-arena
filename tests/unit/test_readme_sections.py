"""T142: the generated README blocks must match the model cards and the skills list."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


def test_readme_generated_sections_are_current() -> None:
    r = subprocess.run(
        [sys.executable, "scripts/readme_sections.py", "--check"],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    assert r.returncode == 0, r.stdout + r.stderr


def test_readme_screenshot_exists_and_is_labelled() -> None:
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "docs/img/home.png" in text
    assert (ROOT / "docs" / "img" / "home.png").stat().st_size > 1000
    assert "Screenshot of the site built from the public ledger on 20" in text  # T213
    more = (ROOT / "docs" / "lab" / "README.md").read_text(encoding="utf-8")
    for name in ("play", "leaderboard"):  # the other screenshots moved with the detail (T574)
        assert f"docs/img/{name}.png" in more
    assert "**backtests**" in more


def test_readme_is_open_short_and_in_the_planned_order() -> None:
    """T574: no long <details>; at most 200 lines; pitch, chart, answer, problem, design,
    results, run, code map, limits and authorship in that order."""
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "<details" not in text
    assert text.count("\n") <= 200, text.count("\n")
    order = [
        "A live benchmark where an AI agent and a classical ML model forecast tomorrow",
        "forecast-arena/standings.svg",
        "<!-- answer:start -->",
        "## The problem",
        "```mermaid",
        "docs/adr/",
        "<!-- resultstable:start -->",
        "make demo",
        "ledger verify --git",
        "**Read these five files first:**",
        "<!-- glance:start -->",
        "## Limits and what I would do next",
        "<!-- built:start -->",
        "recruiters.html",
    ]
    pos = [text.index(m) for m in order]
    assert pos == sorted(pos), [m for m, a, b in zip(order, pos, pos[1:], strict=False) if a > b]
    for f in (
        "ledger/store.py",
        "ledger/verify.py",
        "scoring/stats.py",
        "domains/base.py",
        "llm/budget.py",
    ):
        assert f"src/arena/{f}" in text, f
    assert "snapshot of" not in text and "Status (20" not in text  # no dated live numbers (A2)


def test_readme_commands_exist_in_the_makefile() -> None:
    """Every `make <target>` the README names is a Makefile target."""
    import re

    text = (ROOT / "README.md").read_text(encoding="utf-8")
    targets = set(re.findall(r"^([a-z0-9-]+):", (ROOT / "Makefile").read_text(), re.M))
    named = set(re.findall(r"`make ([a-z0-9-]+)`|^make ([a-z0-9-]+)$", text, re.M))
    named = {a or b for a, b in named}
    assert {"setup", "check", "demo"} <= named
    assert named <= targets, named - targets


def test_every_relative_link_in_the_moved_docs_resolves() -> None:
    """T574: the README detail moved to docs/; its links were rewritten for the new folder."""
    import re

    for rel in (
        "README.md",
        "docs/lab/README.md",
        "docs/USAGE.md",
        "docs/DATA.md",
        "docs/README.de.md",
    ):
        md = ROOT / rel
        for t in re.findall(r"\]\(([^)#\s]+)(?:#[^)]*)?\)", md.read_text(encoding="utf-8")):
            if not t.startswith(("http://", "https://", "mailto:")):
                assert (md.parent / t).resolve().exists(), (rel, t)


def test_screenshot_caption_update() -> None:
    """T213: the caption under the screenshot is rewritten with the date; no caption raises."""
    import sys

    sys.path.insert(0, str(ROOT / "scripts"))
    import pytest
    from screenshots import update_readme

    text = "a\n*Screenshot of x. y*\nb\n"
    out = update_readme(text, "2026-11-19")
    assert "built from the public ledger on 2026-11-19" in out and out.startswith("a\n")
    with pytest.raises(SystemExit):
        update_readme("no caption here", "2026-11-19")


def test_detail_page_has_role_guide_lab_table_and_live_status() -> None:
    """T283, moved by T574: the role guide, the lab table and the live status are on
    docs/lab/README.md; the lab table links its cards."""
    text = (ROOT / "docs" / "lab" / "README.md").read_text(encoding="utf-8")
    assert "## Where to look, by role" in text and "## Experiments lab" in text
    block = text[text.index("<!-- lab:start -->") : text.index("<!-- lab:end -->")]
    assert "docs/lab/retrieval-hybrid.md" in block and "docs/lab/qlora-r1.md" in block
    assert "days before 2026-11-23 are rehearsal" in text
    assert "official record has run since" in text
    hl = text[text.index("<!-- highlights:start -->") : text.index("<!-- highlights:end -->")]
    assert "LLM fine-tuning, measured honestly" in hl and "conformal price bands" in hl
    assert text.index("Result so far") < text.index("**Stack:**")


def test_readme_answer_and_results_are_generated() -> None:
    """I5: the answer sentence and the four results come from committed files."""
    import sys

    sys.path.insert(0, str(ROOT / "scripts"))
    import readme_sections as rs

    text = (ROOT / "README.md").read_text(encoding="utf-8")
    assert rs.answer() in text and rs.results_table() in text
    assert rs.live_verdict() in rs.answer()
    assert rs.results_table().count("\n") == 5  # header, rule, four rows
    assert "<!-- built:start -->" in text and "docs/HOW_THIS_WAS_BUILT.md" in text


def test_top_bullets_are_generated_from_committed_data() -> None:
    """I5: the bullets come from docs/data/standings.json and the lab results, not from typing."""
    import json
    import sys

    sys.path.insert(0, str(ROOT / "scripts"))
    import readme_sections as rs

    snap = json.loads((ROOT / "docs" / "data" / "standings.json").read_text(encoding="utf-8"))
    weather = {r["id"]: r for r in snap["topics_all_days"]["weather"]["rows"]}
    text = rs.top()
    assert f"{weather['ml']['brier']:.3f}" in text and f"{weather['agent']['brier']:.3f}" in text
    assert snap["official_start"] in rs.top_caption()


def test_lab_table_never_links_to_none() -> None:
    """A result without a card path gets the card named after its experiment, or a dash."""
    import sys

    sys.path.insert(0, str(ROOT / "scripts"))
    import readme_sections as rs

    rows = rs.lab()
    assert "](None)" not in rows
    assert "(docs/lab/agent-committee-r3.md)" in rows


@pytest.mark.parametrize(
    ("label", "words"),
    [
        ("no difference shown", "the data cannot tell the LLM agent and the classical model apart"),
        ("supported: ml is better", "the classical model beat the LLM agent"),
        ("supported: agent is better", "the LLM agent beat the classical model"),
    ],
)
def test_the_answer_uses_the_words_registered_for_each_outcome(
    monkeypatch: pytest.MonkeyPatch, label: str, words: str
) -> None:
    """`lab/prereg/live-readout-r1.md` fixed the sentence for each result before it was known."""
    sys.path.insert(0, str(ROOT / "scripts"))
    import readme_sections as rs

    pair = {"diff": 0.01, "low": -0.02, "high": 0.03, "label": label}
    r1 = {
        "status": "complete",
        "official_days": 30,
        "last_day": "2026-12-23",
        "common_questions": 420,
        "overall": [
            {**pair, "a": "agent", "b": "ml"},
            {**pair, "a": "ml", "b": "base_rate", "label": "no difference shown"},
        ],
    }
    monkeypatch.setattr(rs, "_readout_r1", lambda: r1)
    assert words in rs.answer() and "+0.0100 [-0.0200, +0.0300] on 420 questions" in rs.answer()
    assert "does not clearly beat the base rate" in rs.answer()
    assert "2027-01-22" in rs.answer()
    monkeypatch.setattr(rs, "_readout_r1", lambda: {"status": "pending"})
    assert rs.live_verdict() == "" and "too early to tell" in rs.answer()
