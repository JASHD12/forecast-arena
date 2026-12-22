"""T627: "Try it in 90 seconds" links only to what a build has; the MCP address needs the switch."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from datetime import UTC, datetime
from pathlib import Path

import pytest
from factories import B, forecast, question

from arena.clock import FixedClock
from arena.hub.links import mcp_url
from arena.ledger import Ledger, layout
from arena.site.build import build_site
from arena.site.linkcheck import check_site
from arena.site.pages.roles import DECISIONS, ROLES, TRIES, Try, tries_of

ROOT = Path(__file__).resolve().parents[2]


def test_every_role_has_a_decision_and_three_links() -> None:
    hrefs = {r.href for r in ROLES}
    assert hrefs == set(DECISIONS) == set(TRIES)
    assert all(len(t) == 3 for t in TRIES.values())


def test_links_to_missing_pages_or_sections_are_left_out() -> None:
    role = "for-software-engineer.html"
    ready = {"guide.html", "case-study.html", "status.html", "case-study.html#cs-load"}
    assert [t.href for t in tries_of(role, ready, {})] == ["case-study.html#cs-load", "status.html"]
    threshold = {"threshold": "questions/power-x.html#what-if"}
    ml = tries_of("for-ml-engineer.html", {"play.html"}, threshold)
    assert ml == [
        Try("Move the threshold", threshold["threshold"]),
        TRIES["for-ml-engineer.html"][1],
    ]
    assert "threshold" not in {t.href for t in tries_of("for-ml-engineer.html", {"play.html"}, {})}
    ai = tries_of("for-ai-engineer.html", {"ask.html"}, {})
    assert [t.href.split("#")[0] for t in ai] == ["ask.html"]


@pytest.mark.parametrize("namespace", [None, "Some-User"])
def test_the_mcp_address_shows_only_when_the_links_are_on(
    tmp_path: Path, namespace: str | None
) -> None:
    led = Ledger(tmp_path / "l")
    q = question()
    led.append(layout.questions_path(B), [q])
    led.append(layout.forecasts_path(B), [forecast(q)])
    clock = FixedClock(datetime(2026, 11, 13, tzinfo=UTC))
    out = build_site(led, tmp_path / "s", clock, tmp_path / "none", hf_namespace=namespace).out_dir
    api, role = (out / "api.html").read_text(), (out / "for-ai-engineer.html").read_text()
    assert ("Read the data as JSON" in role) is (namespace is None)
    assert ("Connect your AI client" in api) is (namespace is not None)
    assert ('href="api.html#mcp"' in role) is (namespace is not None)
    if namespace:
        assert "https://some-user-forecast-arena.hf.space/gradio_api/mcp/" in api
    # a young record has no sealed day, no agent run and no load table: no link may point there
    pages = (
        "".join(p.read_text() for p in out.glob("for-*.html"))
        + (out / "recruiters.html").read_text()
    )
    assert not re.search(r'href="[^"]*#(cheat|l-run|cs-load|pw-title)"', pages)
    assert check_site(out) == []


def test_the_space_shows_the_same_mcp_address() -> None:
    app = (ROOT / "apps/hf_space/app.py").read_text(encoding="utf-8")
    assert mcp_url("{ns}").replace("{ns}", "{ns.lower()}") in app


@pytest.mark.skipif(shutil.which("node") is None, reason="needs Node")
def test_the_question_in_a_link_is_read_as_text_and_cut() -> None:
    chat = json.dumps(str(ROOT / "src/arena/site/static/chat.js"))
    hashes = ["#q=How+does+it+work%3F", "", "#q=", "#answer", "#q=" + "a" * 300]
    code = f"const m=require({chat}),h={json.dumps(hashes)};"
    code += "console.log(JSON.stringify(h.map(m.questionOf)))"
    out = subprocess.run(["node", "-e", code], capture_output=True, text=True, check=True)
    assert json.loads(out.stdout) == ["How does it work?", "", "", "", "a" * 200]
