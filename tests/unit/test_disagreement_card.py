"""A forecaster with no bar on the home page's spotlight card says why (display only)."""

from __future__ import annotations

from datetime import UTC, datetime
from types import SimpleNamespace

from factories import forecast, question
from jinja2 import Environment, FileSystemLoader

from arena.models import Skip
from arena.site.content import SKIP_HELP
from arena.site.shaping import _rows, featured_row


def _skip(q, fid: str, code: str) -> Skip:
    return Skip(
        question_id=q.question_id,
        forecaster_id=fid,
        reason_code=code,
        created_at=datetime(2026, 12, 7, 9, tzinfo=UTC),
    )


def test_rows_carry_the_recorded_reason_for_every_skip() -> None:
    q = question()
    rec = SimpleNamespace(
        forecasts=[forecast(q, "base_rate", 0.2), forecast(q, "ml", 0.8)],
        skips=[_skip(q, "agent_graph", "not_sampled"), _skip(q, "agent_committee", "error")],
        voids={},
        resolutions={},
    )
    rows, _ = _rows([q], rec)
    assert rows[0]["why"] == {"agent_graph": "not_sampled", "agent_committee": "error"}
    assert abs(featured_row(rows)["spread"] - 0.6) < 1e-9


def test_the_spotlight_lists_the_unanswered_forecasters_with_their_reason() -> None:
    env = Environment(loader=FileSystemLoader("src/arena/site/templates"), autoescape=True)
    env.globals.update(fname=lambda f: f.upper(), bar_class=lambda f: "bar")
    src = (
        (open("src/arena/site/templates/index.html", encoding="utf-8").read())  # noqa: PTH123, SIM115
        .split("{% macro bars_featured")[1]
        .split("{% endmacro %}")[0]
    )
    tpl = env.from_string(
        "{% macro bars_featured" + src + "{% endmacro %}{{ bars_featured(row, fs) }}"
    )
    row = {"pn": {"ml": 0.8}, "why": {"agent_graph": "not_sampled", "agent_committee": "error"}}
    html = tpl.render(
        row=row, fs=["ml", "agent_graph", "agent_committee", "agent"], skip_help=SKIP_HELP, root=""
    )
    assert "3 forecasters did not answer this one" in html
    assert SKIP_HELP["not_sampled"] in html and SKIP_HELP["error"] in html
    assert "no forecast recorded" in html  # a forecaster with no skip record is not hidden
    assert html.count('class="fill"') == 1  # only the answered one has a bar
