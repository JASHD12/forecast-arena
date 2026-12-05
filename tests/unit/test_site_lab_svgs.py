"""The Pareto charts reach the Lab page with a caption and a distinct accessible name (T505)."""

from __future__ import annotations

from pathlib import Path

from arena.site.build import lab_svgs

SVG = (
    '<svg viewBox="0 0 1 1" role="img" '
    'aria-label="Cost against Brier score, one point per variant"></svg>'
)


def test_only_the_pareto_card_gets_charts_with_their_own_names(tmp_path: Path) -> None:
    folder = tmp_path / "pareto"
    folder.mkdir()
    (folder / "power-2026-10-jsonl-n-12.svg").write_text(SVG)
    (folder / "power-2026-10-jsonl-n-186.svg").write_text(SVG)
    cards = lab_svgs([{"experiment": "pareto"}, {"experiment": "claims-r1"}], tmp_path)
    assert cards[1]["svgs"] == []
    caps = [c["caption"] for c in cards[0]["svgs"]]
    assert caps == ["power-2026-10.jsonl, n=12", "power-2026-10.jsonl, n=186"]
    names = {c["svg"].split('aria-label="')[1].split('"')[0] for c in cards[0]["svgs"]}
    assert len(names) == 2 and all("n=" in n for n in names)


def test_no_folder_means_no_charts(tmp_path: Path) -> None:
    assert lab_svgs([{"experiment": "pareto"}], tmp_path)[0]["svgs"] == []
