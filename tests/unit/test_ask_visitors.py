"""T617: Ask the Arena and the guide answer what visitors ask, from one list."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from arena.site import faq
from arena.site.chatpack import plain

ROOT = Path(__file__).resolve().parents[2]
CHAT = ROOT / "src/arena/site/static/chat.js"
SITE = ROOT / "_site_e2e"
needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="needs Node")

#: Golden questions that need more data than the offline demo has: a price for model calls, a
#: thousand forecasts, the missed day of the real record, weather and crypto questions.
NEEDS_REAL_RECORD = {8, 19, 22, 26, 27, 28, 29, 30}


@pytest.fixture(scope="module")
def pack() -> dict:
    """The chat pack of the demo build (`make site-e2e`)."""
    path = SITE / "chat" / "pack.json"
    if not path.exists():
        pytest.skip("run `make site-e2e` first")
    data = json.loads(path.read_text(encoding="utf-8"))
    if "faq" not in data:
        pytest.skip("the demo build is older than T617: run `make site-e2e`")
    return data


def _node(script: str, pack: dict, tmp_path: Path) -> object:
    file = tmp_path / "pack.json"
    file.write_text(json.dumps(pack), encoding="utf-8")
    code = (
        "const c=require(process.argv[1]);"
        "const p=JSON.parse(require('fs').readFileSync(process.argv[2],'utf8'));"
        f"console.log(JSON.stringify({script}))"
    )
    run = subprocess.run(
        ["node", "-e", code, str(CHAT), str(file)], capture_output=True, text=True, check=True
    )
    return json.loads(run.stdout)


def _question(
    domain: str, entity: str, target: str, batch: str, title: str, **over: object
) -> dict:
    return {
        "id": f"{domain}-x-{entity}-{target}-v2", "domain": domain, "template": "x",
        "entity": entity, "title": title, "text": title, "target": target, "batch": batch,
        "lock": f"{batch} 09:30 UTC", "threshold": None, "unit": "", "state": "open",
        "outcome": None, "f": {}, **over,
    }  # fmt: skip


@pytest.fixture
def small() -> dict:
    """Two topics, three days, one forecaster that answers only some questions."""
    both = {"agent": [0.8, None], "ml": [0.6, None], "base_rate": [0.5, None]}
    done = {"agent": [0.9, 0.81], "ml": [0.2, 0.04], "base_rate": [0.5, 0.25]}
    fine = {"agent": [0.1, 0.01], "ml": [0.3, 0.09], "base_rate": [0.5, 0.25]}
    names = {"agent": "AI agent with tools", "ml": "ML model", "base_rate": "Base rate"}
    return {
        "version": 2, "built": "2026-12-21", "status": "s", "disclaimer": "d", "boards": [],
        "docs": [], "forecasters": names, "domains": {"weather": "Weather", "crypto": "Crypto"},
        "faq": [], "estimates": [],
        "entities": [
            {"domain": "weather", "entity": "berlin", "unit": "", "aliases": ["berlin"]},
            {"domain": "weather", "entity": "munich", "unit": "", "aliases": ["munich"]},
            {"domain": "crypto", "entity": "bitcoin", "unit": "", "aliases": ["bitcoin"]},
        ],
        "questions": [
            _question("weather", "berlin", "2026-12-22", "2026-12-21", "Frost in Berlin?", f=both),
            _question("weather", "berlin_vs_munich", "2026-12-22", "2026-12-21",
                      "Is Berlin warmer than Munich?", f={"ml": [0.4, None]}),
            _question("weather", "munich", "2026-12-23", "2026-12-22", "Frost in Munich?"),
            _question("weather", "berlin", "2026-12-20", "2026-12-19", "Snow in Berlin?",
                      state="resolved", outcome=0, f=done),
            _question("crypto", "bitcoin", "2026-12-20", "2026-12-19", "Will Bitcoin rise?",
                      state="resolved", outcome=0, f=fine),
        ],
    }  # fmt: skip


def test_the_answers_are_neutral_and_every_value_is_named() -> None:
    known = {
        "owner", "repo", "lock", "missed", "skipped", "voided", "forecasts", "questions", "days",
        "forecasters", "official_days", "r1", "r2", "h1", "h2", "started", "llm_cost", "llm_calls",
        "agent_model", "pull_requests", "tests", "fine_tuning", "tool_calls", "late", "weekly_runs",
    }  # fmt: skip
    questions = [e.question for e in faq.ENTRIES]
    assert len(set(questions)) == len(questions) >= 25
    for e in faq.ENTRIES:
        assert e.group in faq.GROUPS and e.needs <= known, e.question
        assert not re.search(r"\b(I|I'm|my|me|we|our)\b", e.answer), e.question
    bare = [re.sub(r"\{\w+\}", "", e.answer) for e in faq.ENTRIES]
    typed = {n for text in bare for n in re.findall(r"\d[\d,.]*\d|\d", text)}
    # only fixed facts are typed: the score of a coin flip, its 50%, the interval, a model size
    # the bins of the calibration page and the name A2A; everything that can change is a named value
    assert typed <= {"50", "0.25", "95", "1.5", "10", "20", "2"}


def test_an_entry_without_its_number_or_page_is_left_out(pack: dict) -> None:
    asked = {e["q"] for e in pack["faq"]}
    assert "Who built this?" in asked and "When is the first read-out?" in asked
    assert "What does it cost to run?" not in asked  # the demo build has no priced model call
    assert not re.search(r"\{\w+\}", json.dumps([e["a"] for e in pack["faq"]]))


def test_the_guide_shows_the_same_answers(pack: dict) -> None:
    import html

    guide = html.unescape((SITE / "guide.html").read_text(encoding="utf-8"))
    guide = re.sub(r'<span class="nw">([^<]+)</span>', r"\1", guide)
    for e in pack["faq"]:
        assert f"<summary>{e['q']}</summary>" in guide and e["a"] in guide, e["q"]


@needs_node
def test_the_visitor_questions_are_answered_from_the_right_place(pack: dict) -> None:
    def run(golden: str) -> dict:
        out = subprocess.run(
            ["node", str(ROOT / "tools/chat-eval/run.js"), str(CHAT),
             str(SITE / "chat/pack.json"), str(ROOT / "evals/golden" / golden)],
            capture_output=True, text=True, check=True,
        )  # fmt: skip
        return json.loads(out.stdout)

    got = run("ask-visitor-v1.jsonl")
    missed = {int(f["id"][-2:]) for f in got["failures"] if str(f.get("id")).startswith("visitor")}
    assert missed <= NEEDS_REAL_RECORD and got["invented_number_answers"] == 0
    assert run("ask-visitor-unseen-v1.jsonl")["invented_number_answers"] == 0


@needs_node
def test_a_place_and_a_day_are_enough(small: dict, tmp_path: Path) -> None:
    r = _node("c.answer('What did the agent predict for Berlin tomorrow?', p)", small, tmp_path)
    assert r["kind"] == "lookup" and "for Berlin, about 2026-12-22" in r["text"]
    assert r["head"] == ["Question", "AI agent with tools", "ML model", "Base rate", "Answer"]
    # the comparison with Munich names Berlin too; a missing forecast is said, never filled in
    assert r["rows"] == [
        ["Frost in Berlin?", "80%", "60%", "50%", "open"],
        ["Is Berlin warmer than Munich?", "none", "40%", "none", "open"],
    ]
    done = _node("c.answer('How did the bitcoin forecasts do yesterday?', p)", small, tmp_path)
    assert done["rows"] == [["Will Bitcoin rise?", "10%", "30%", "50%", "NO"]]


@needs_node
def test_questions_without_forecasts_say_when_these_follow(small: dict, tmp_path: Path) -> None:
    r = _node("c.answer('weather questions 2026-12-23', p)", small, tmp_path)
    assert r["rows"] == [["Frost in Munich?", "none", "none", "none", "open"]]
    assert "follow after the morning run" in r["text"]


@needs_node
@pytest.mark.parametrize(
    "text", ["Weather in Paris tomorrow", "What about Tokyo tomorrow?", "Why is the sky blue?"]
)
def test_what_the_site_does_not_cover_is_declined(text: str, small: dict, tmp_path: Path) -> None:
    small["docs"] = [{"id": "docs/a.md#1", "path": "docs/a.md", "heading": "Sources",
                      "text": "Weather comes from Bright Sky for four stations."}]  # fmt: skip
    r = _node(f"c.answer({json.dumps(text)}, p)", small, tmp_path)
    assert r["tier"] == -1 and r["kind"] == "decline"


@needs_node
def test_the_largest_miss_is_found_by_a_rule(small: dict, tmp_path: Path) -> None:
    ai = _node("c.answer('Show a question the AI got wrong', p)", small, tmp_path)
    assert "Snow in Berlin?" in ai["text"] and "90% for YES, and the answer was NO" in ai["text"]
    ml = _node("c.answer('What was the biggest miss of the ML model?', p)", small, tmp_path)
    assert "Will Bitcoin rise?" in ml["text"] and "ML model" in ml["text"]


@needs_node
def test_an_uncertain_answer_offers_close_questions(small: dict, tmp_path: Path) -> None:
    small["faq"] = [
        {"q": "Where is the source code?", "also": ["GitHub repository"], "a": "On GitHub.",
         "href": "https://example.org", "label": "Code"},
        {"q": "What does it cost to run?", "also": [], "a": "Little.", "href": "llm.html",
         "label": "Cost"},
    ]  # fmt: skip
    r = _node("c.answer('Which GitHub Actions runner is used?', p)", small, tmp_path)
    assert r["tier"] == -1 and r["ask"] == ["Where is the source code?"]
    hit = _node("c.answer('How much money do you spend to run it?', p)", small, tmp_path)
    assert hit["text"] == "Little." and hit["links"] == [["Cost", "llm.html"]] and "ask" not in hit


@needs_node
def test_sources_lead_to_pages(small: dict, tmp_path: Path) -> None:
    small["repo"] = "https://github.com/o/r"
    got = _node(
        "['question a-%26-v2','docs/lab/x.md#3','guide.html#faq','forecast meta.dist of 2026',"
        "'javascript:alert(1)'].map((s) => c.sourceHref(s, p))",
        small, tmp_path,
    )  # fmt: skip
    assert got == [
        "questions/a-%2526-v2.html", "https://github.com/o/r/blob/main/docs/lab/x.md",
        "guide.html#faq", None, None,
    ]  # fmt: skip


def test_document_passages_lose_their_markup() -> None:
    text = (
        "## Cost\n<!-- cost:start -->\nSee [the card](docs/x.md) and <b>more</b>.\n"
        "```bash\nmake x\n```\n| a | b |\n|---|---|\n| 1 | 2 |\nIf a < b, stop.\n<!-- open"
    )
    assert (
        plain(text)
        == "## Cost\n\nSee the card and more.\n\n| a | b |\n\n| 1 | 2 |\nIf a < b, stop."
    )
