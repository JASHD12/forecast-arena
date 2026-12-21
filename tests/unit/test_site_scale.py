"""T620: the archive keeps its size as the record grows, and no question gets lost."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from datetime import date, timedelta
from html import unescape
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import unquote

import pytest
from factories import question, resolution

from arena.models import Question
from arena.scoring.core import Record
from arena.site import archive
from arena.site.build import _env
from arena.site.pages import questions as question_pages

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "src/arena/site/static/archive.js"
TOPICS = ("attention", "crypto", "markets", "power", "weather")
DAYS, PER_DAY = 365, 50
NEWEST = date(2027, 11, 22)
#: What the page loads next to its own HTML: styles, scripts, font and icon (about 170 KB).
PAGE_KB = 230


def _year() -> list[Question]:
    base = question()
    out = []
    for d in range(DAYS):
        day = NEWEST - timedelta(days=d)
        for i in range(PER_DAY):
            topic = TOPICS[i % len(TOPICS)]
            # as long as a real Wikipedia title, with the characters that need quoting
            entity = f"dewiki.Ein_Beispiel_%28{d}%26{i}%29_mit_langem_Titel"
            qid = f"{topic}-views_ge-{entity}-{day}-v2"
            out.append(
                base.model_copy(
                    update={"question_id": qid, "domain": topic, "batch_date": day,
                            "target_date": day + timedelta(days=1)}
                )
            )  # fmt: skip
    return out


@pytest.fixture(scope="module")
def year(tmp_path_factory) -> tuple[Path, list[Question]]:
    """The archive pages of one year with 50 questions a day, without the rest of the site."""
    out = tmp_path_factory.mktemp("year")
    (out / "questions").mkdir()
    (out / "data").mkdir()
    qs = _year()
    answers = {q.question_id: resolution(q, i % 2) for i, q in enumerate(qs) if i % 3}
    rec = Record({q.question_id: q for q in qs}, answers, {}, [], [])
    memo: dict = {}
    ctx = SimpleNamespace(
        rec=rec,
        domains=list(TOPICS),
        memo=lambda key, compute: memo.setdefault(key, compute()),
        head=lambda name, group=None: {"root": "../", "page": name, "group": group or name},
    )
    env = _env()
    question_pages._archive_parts(ctx, env, out)
    values = question_pages._archive_values(ctx)
    page = env.get_template("questions_index.html").render(
        **ctx.head("questions/index.html"), title="Questions", **values
    )
    (out / "questions" / "index.html").write_text(page, encoding="utf-8")
    return out, qs


def _questions_on(page: Path) -> set[str]:
    names = re.findall(r'<a href="([^"]+)-v2\.html"', page.read_text(encoding="utf-8"))
    return {unquote(unescape(n)) + "-v2" for n in names}


def test_a_year_of_questions_fits_the_page_budget(year) -> None:
    out, _ = year
    sizes = {p.name: p.stat().st_size / 1024 for p in (out / "questions").glob("*.html")}
    assert len(sizes) == 1 + len(TOPICS) + 53
    assert max(sizes.values()) < PAGE_KB, max(sizes.items(), key=lambda kv: kv[1])


def test_without_javascript_every_question_is_two_clicks_away(year) -> None:
    out, qs = year
    first = out / "questions" / "index.html"
    weeks = re.findall(r'href="(week-[^"]+)"', first.read_text(encoding="utf-8"))
    assert weeks == sorted(weeks, reverse=True) and len(set(weeks)) == len(weeks)
    reached = _questions_on(first).union(*(_questions_on(out / "questions" / w) for w in weeks))
    assert reached == {q.question_id for q in qs}
    # the same holds from a topic's own list
    topic = out / "questions" / "topic-power.html"
    assert len(_questions_on(topic)) == archive.RECENT_DAYS * PER_DAY / len(TOPICS)
    assert re.findall(r'href="(week-[^"]+)"', topic.read_text(encoding="utf-8")) == weeks


def test_weeks_follow_the_iso_calendar_over_the_new_year() -> None:
    days = [(date(2027, 1, 4) - timedelta(days=i), [question()]) for i in range(20)]
    weeks = archive.by_week(days)
    assert [w.name for w in weeks] == ["2027-W01", "2026-W53", "2026-W52", "2026-W51"]
    assert weeks[1].monday == date(2026, 12, 28) and weeks[1].sunday == date(2027, 1, 3)
    # day 15 is 2026-12-21: its week starts that Monday and is the newest with a hidden day
    assert [w.name for w in archive.older_weeks(days)] == ["2026-W52", "2026-W51"]
    assert archive.older_weeks(days[: archive.RECENT_DAYS]) == []


@pytest.mark.skipif(shutil.which("node") is None, reason="needs Node")
def test_the_search_covers_every_question_and_reads_old_links(year) -> None:
    out, qs = year
    oldest = min(qs, key=lambda q: (q.batch_date, q.question_id))
    code = """
const a = require(process.argv[1]);
const index = JSON.parse(require('fs').readFileSync(process.argv[2], 'utf8'));
const id = process.argv[3];
const all = a.rows(index);
const view = (s, h) => a.parse(s, h);
const n = (v) => a.find(all, v).length;
console.log(JSON.stringify({
  all: all.length, power: a.rows(index, 'power').length,
  id: a.find(all, view('', '#q=' + encodeURIComponent(id))).map((r) => a.href(r.id)),
  same: JSON.stringify(view('?q=wikipedia+yes&state=answered&page=3', '')) ===
    JSON.stringify(view('', '#q=wikipedia+yes&state=answered&page=3')),
  hashWins: view('?q=old', '#q=new').q, anchor: view('?q=old', '#content').q,
  bad: view('?state=nonsense&page=-4', ''),
  round: a.format(view('', a.format({ q: ' a&b=c #% ', state: 'void', page: 2 }))),
  empty: a.format(view('', '')),
  answered: n(view('?state=answered', '')), open: n(view('?state=open', '')),
  yes: n(view('?q=YES', '')), anyOrder: n(view('?q=2027-11-22+Weather', '')),
  newest: all[0].day, sorted: all.every((r, i) => !i || all[i - 1].day >= r.day),
}));
"""
    run = subprocess.run(
        ["node", "-e", code, str(SCRIPT), str(out / "data/questions-index.json"),
         oldest.question_id],
        capture_output=True, text=True, check=True,
    )  # fmt: skip
    got = json.loads(run.stdout)
    total = DAYS * PER_DAY
    answered = sum(1 for i in range(total) if i % 3)
    assert got["all"] == total and got["power"] == total // len(TOPICS)
    page = got["id"]
    assert len(page) == 1 and unquote(page[0]) == oldest.question_id + ".html"
    assert got["same"] and got["hashWins"] == "new" and got["anchor"] == "old"
    assert got["bad"] == {"q": "", "state": "all", "page": 1}
    assert got["round"] == "#q=a%26b%3Dc+%23%25&state=void&page=2" and got["empty"] == ""
    assert got["answered"] == answered and got["open"] == total - answered
    assert got["yes"] == sum(1 for i in range(total) if i % 3 and i % 2)
    assert got["anyOrder"] == PER_DAY // len(TOPICS)
    assert got["newest"] == "2027-11-22" and got["sorted"]
