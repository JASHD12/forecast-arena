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
