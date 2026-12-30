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


def test_readme_is_one_short_page_in_the_planned_order() -> None:
    """T660 (before: T574): no <details>; at most 110 lines; banner, pitch, answer, chart, how it
    works, results, roles, site, run, limits and authorship in that order."""
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "<details" not in text
    assert text.count("\n") <= 110, text.count("\n")
    order = [
        "<!-- banner:start -->",
        "A live benchmark where an AI agent and a classical ML model forecast tomorrow",
        "<!-- answer:start -->",
        "forecast-arena/standings.svg",
        "```mermaid",
        "docs/adr/",
        "<!-- resultstable:start -->",
        "<!-- roles:start -->",
        "docs/CODE_TOUR.md",
        "docs/img/home.png",
        "make demo",
        "ledger verify --git",
        "## Limits",
        "<!-- built:start -->",
    ]
    pos = [text.index(m) for m in order]
    assert pos == sorted(pos), [m for m, a, b in zip(order, pos, pos[1:], strict=False) if a > b]
    assert "recruiters.html" in text[: text.index("<!-- answer:start -->")]
    assert "snapshot of" not in text and "Status (20" not in text  # no dated live numbers (A2)


def test_what_left_the_readme_is_in_the_docs() -> None:
    """T660: the folder table, the files to read first, the counts, the full diagram and the
    audit command moved; nothing was dropped."""
    tour = (ROOT / "docs" / "CODE_TOUR.md").read_text(encoding="utf-8")
    for f in (
        "ledger/store.py",
        "scoring/stats.py",
        "domains/base.py",
        "llm/budget.py",
        "ops/jobs.py",
    ):
        assert f"src/arena/{f}" in tour, f
    assert "verify.py" in tour and "<!-- glance:start -->" in tour
    assert "<!-- engineering:start -->" in tour
    assert "```mermaid" in (ROOT / "docs" / "DESIGN.md").read_text(encoding="utf-8")
    assert "arena hub audit-input" in (ROOT / "docs" / "USAGE.md").read_text(encoding="utf-8")


def test_banner_numbers_come_from_committed_files() -> None:
    """T660, I5: both themes show the same generated numbers, and so does the text alternative."""
    sys.path.insert(0, str(ROOT / "scripts"))
    import readme_sections as rs

    text = (ROOT / "README.md").read_text(encoding="utf-8")
    alt = text[text.index('alt="') : text.index("</picture>")]
    stats = rs.banner_stats()
    assert len(stats) == 3
    assert stats[0][0] == f"{rs._readout_r1()['common_questions']} questions"
    for theme in ("light", "dark"):
        svg = (ROOT / "docs" / "img" / f"banner-{theme}.svg").read_text(encoding="utf-8")
        assert svg == rs.banners()[f"docs/img/banner-{theme}.svg"]
        assert all(big in svg and small in svg for big, small in stats)
        assert "<title" in svg and "http" not in svg.replace("http://www.w3.org/2000/svg", "")
    assert all(f"{big} {small}" in alt for big, small in stats)


def test_role_rows_have_a_number_and_a_file() -> None:
    """T660: one row per role page, each with a computed number and an existing file."""
    import re

    sys.path.insert(0, str(ROOT / "scripts"))
    import readme_sections as rs

    rows = rs.roles().splitlines()[2:]
    assert len(rows) == 4
    for row in rows:
        number, code = row.split(" | ")[2:4]
        assert re.search(r"\d", number), row
        assert (ROOT / re.search(r"\]\(([^)]+)\)", code).group(1)).is_file(), row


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
        "docs/CODE_TOUR.md",
        "docs/DESIGN.md",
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
