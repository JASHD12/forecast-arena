"""The Cloud (AWS) page counts come from the Terraform files, not from typed text (T489)."""

from pathlib import Path

from arena.site.aws_page import load_page, state_machine_svg

ROOT = Path(__file__).resolve().parents[2]


def test_counts_match_a_fresh_scan() -> None:
    page = load_page(ROOT)
    assert page is not None
    texts = [f.read_text(encoding="utf-8") for f in (ROOT / "infra" / "aws").glob("*.tf")]
    total = sum(t.count('\nresource "') + t.startswith('resource "') for t in texts)
    assert page["n_main"] == total
    assert sum(n for _s, n in page["services"]) == total
    assert page["region"] == "eu-north-1"


def test_switches_default_off_and_workflows_exist() -> None:
    page = load_page(ROOT)
    assert page is not None
    assert {k: d for k, _w, d in page["switches"]}["enable_ask_api"] == "false"
    assert any(name == "aws-apply.yml" for name, _ in page["workflows"])


def test_missing_infra_gives_none(tmp_path: Path) -> None:
    assert load_page(tmp_path) is None


def test_cost_section_reads_the_newest_result_file(tmp_path: Path) -> None:
    import json
    import shutil

    shutil.copytree(ROOT / "infra", tmp_path / "infra")
    (tmp_path / ".github" / "workflows").mkdir(parents=True)
    res = tmp_path / "evals" / "results"
    res.mkdir(parents=True)
    assert load_page(tmp_path)["cost"] is None
    (res / "aws-cost-2026-12.json").write_text(json.dumps({"kind": "aws-cost", "total_usd": 0.5}))
    assert load_page(tmp_path)["cost"]["total_usd"] == 0.5
    (res / "aws-cost-2027-01.json").write_text(json.dumps({"kind": "other"}))
    assert load_page(tmp_path)["cost"] is None


def test_cards_cover_every_aws_item_and_the_diagram_is_drawn_from_the_asl() -> None:
    page = load_page()
    titles = [c["title"] for c in page["cards"]]
    assert len(titles) == len(set(titles)) == 6
    off = [c for c in page["cards"] if c["switch"]]
    assert off and all(c["default"] == "false" and c["state"] != "" for c in off)
    assert all(f for c in page["cards"] for f in c["files"])  # every linked file exists
    svg = page["diagram"]
    assert svg.startswith("<svg") and "Replay" in svg and "ReplayFailed" in svg


def test_state_machine_svg_escapes_names() -> None:
    asl = {"StartAt": "A<b>", "States": {"A<b>": {"Type": "Succeed"}}}
    svg = state_machine_svg(asl)
    assert "A&lt;b&gt;" in svg and "<b>" not in svg


def test_site_has_no_dangling_aws_link_where_infra_is_absent(tmp_path, monkeypatch) -> None:
    """The Docker image has no `infra/aws`: no page is built, so no page may link to it."""
    from datetime import UTC, datetime

    from arena.clock import FixedClock
    from arena.ledger import Ledger
    from arena.site import build as site_build
    from arena.site.linkcheck import check_site
    from arena.site.pages import context as site_context

    monkeypatch.setattr(site_context, "load_aws_page", lambda: None)
    clock = FixedClock(datetime(2026, 11, 13, tzinfo=UTC))
    res = site_build.build_site(Ledger(tmp_path / "l"), tmp_path / "site", clock)
    assert not (res.out_dir / "aws.html").exists()
    assert check_site(res.out_dir) == []
