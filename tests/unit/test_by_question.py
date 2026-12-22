"""T629: the record is grouped once, and dates are wrapped without walking through every tag."""

from __future__ import annotations

import re
from collections.abc import Iterator
from datetime import UTC, date, datetime
from pathlib import Path

from factories import forecast, question

from arena.models import Forecast
from arena.scoring.core import Record
from arena.site.api import build_api
from arena.site.by_question import ByQuestion
from arena.site.participation import sample_links
from arena.site.typography import nowrap_dates


class Counted(list[Forecast]):
    """A list that counts how often it is read from the start."""

    passes = 0

    def __iter__(self) -> Iterator[Forecast]:
        self.passes += 1
        return super().__iter__()


def _record(days: int) -> tuple[Record, Counted]:
    qs = [question(batch=date(2026, 11, d)) for d in range(1, days + 1)]
    fs = Counted(forecast(q, fid) for q in qs for fid in ("ml", "agent_graph"))
    return Record({q.question_id: q for q in qs}, {}, {}, fs, []), fs


def test_groups_keep_every_row_in_order() -> None:
    rec, fs = _record(3)
    rows = ByQuestion.of(rec)
    assert [f for q in rec.questions for f in rows.forecasts[q]] == list(fs)
    q = next(iter(rec.questions.values()))
    assert sample_links(rows, q) == [q]


def test_the_api_reads_the_record_as_often_for_ten_questions_as_for_two(tmp_path: Path) -> None:
    passes = []
    for days in (2, 10):
        rec, fs = _record(days)
        now = datetime(2026, 12, 1, tzinfo=UTC)
        build_api(tmp_path / str(days), rec, None, "official", now, str)
        passes.append(fs.passes)
    assert passes[0] == passes[1]


def _by_tags(html: str) -> str:
    """The first version of `nowrap_dates`: it split the page at every tag."""
    date_ = re.compile(r"(?<![\w\"'=/#.\-])(\d{4}-\d{2}-\d{2})(?![\w\-])")
    out, skipping = [], False
    for part in re.split(r"(<[^>]*>)", html):
        if part.startswith("<"):
            if part.lower().startswith(("<script", "<style", "<pre", "<textarea")):
                skipping = True
            elif part.lower().startswith(("</script", "</style", "</pre", "</textarea")):
                skipping = False
            out.append(part)
        else:
            out.append(part if skipping else date_.sub(r'<span class="nw">\1</span>', part))
    return "".join(out)


def test_dates_are_wrapped_in_text_only() -> None:
    body = (
        '<main><p title="on 2026-12-20 x">2026-12-21 and <b>2026-12-22</b>.</p>'
        "<pre><code>day 2026-12-20</code></pre><SCRIPT>var a = 2026-12-20 ;</SCRIPT>"
        "<p>power-2026-12-20 a/2026-12-20 (2026-12-23) &lt; 2026-12-24</p></main>"
    )
    html = "<head>2026-12-20</head>" + body + "2026-12-20"
    done = nowrap_dates(html)
    assert done == "<head>2026-12-20</head>" + _by_tags(body) + "2026-12-20"
    assert done.count('<span class="nw">') == 4
    assert nowrap_dates("no main 2026-12-20") == "no main 2026-12-20"
