"""The Cloud (AWS) page counts come from the Terraform files, not from typed text (T489)."""

from pathlib import Path

from arena.site.aws_page import load_page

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
