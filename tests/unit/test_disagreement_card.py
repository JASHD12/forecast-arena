"""A forecaster with no bar on the home page's spotlight card says why (display only)."""

from __future__ import annotations

from datetime import UTC, datetime
from types import SimpleNamespace

from factories import forecast, question
from jinja2 import Environment, FileSystemLoader

from arena.models import Skip
from arena.site.content import CAUSE_HELP, MEMBER_MISSING, SKIP_HELP, skip_text
from arena.site.shaping import _rows, featured_row

#: The detail as recorded on 2026-12-27 (cut at 300 characters by the forecaster).
CREDIT = (
    "LLMError: anthropic HTTP 400: Error code: 400 - {'type': 'error', 'error': {'type': "
    "'invalid_request_error', 'message': 'Your credit balance is too low to access the "
    "Anthropic API. Please go to Plans & Billing to upgrade or purchase credits.'}}"
)


def _skip(q, fid: str, code: str, detail: str = "") -> Skip:
    return Skip(
        question_id=q.question_id,
        forecaster_id=fid,
        reason_code=code,
        detail=detail,
        created_at=datetime(2026, 12, 7, 9, tzinfo=UTC),
    )


def test_rows_carry_the_recorded_reason_for_every_skip() -> None:
    q = question()
    rec = SimpleNamespace(
        forecasts=[forecast(q, "base_rate", 0.2), forecast(q, "ml", 0.8)],
        skips=[
            _skip(q, "agent_graph", "not_sampled"),
            _skip(q, "agent_committee", "error"),
            _skip(q, "agent", "error", CREDIT),
        ],
        voids={},
        resolutions={},
    )
    rows, _ = _rows([q], rec)
    assert rows[0]["why"] == {
        "agent_graph": "not_sampled",
        "agent_committee": "error",
        "agent": "error",
    }
    assert rows[0]["why_text"] == {
        "agent_graph": SKIP_HELP["not_sampled"],
        "agent_committee": SKIP_HELP["error"],
        "agent": CAUSE_HELP["credit"],
    }
    assert abs(featured_row(rows)["spread"] - 0.6) < 1e-9


def test_the_reason_comes_from_the_recorded_detail_when_it_names_a_cause() -> None:
    assert skip_text("error", CREDIT) == CAUSE_HELP["credit"]
    assert (
        skip_text("error", "LLMError: anthropic HTTP 401: invalid x-api-key")
        == (CAUSE_HELP["access"])
    )
    assert (
        skip_text("error", "LLMError: anthropic HTTP 503: credential validation failed")
        == (CAUSE_HELP["provider"])
    )
    members = "no forecast from llm_context, agent for this question"
    assert skip_text("model_missing", members) == MEMBER_MISSING
    # a detail that names no provider call keeps the general text of its code
    for code, detail in (
        ("error", "skeptic failed: ValueError: no JSON object in the reply"),
        ("error", "LLMError: local model hit the 60s time limit"),
        ("error", "KeyError: 'credit balance'"),
        ("model_missing", "no LLM configured"),
        ("not_sampled", "not in today's LLM sample"),
    ):
        assert skip_text(code, detail) == SKIP_HELP[code]


def test_the_spotlight_lists_the_unanswered_forecasters_with_their_reason() -> None:
    env = Environment(loader=FileSystemLoader("src/arena/site/templates"), autoescape=True)
    env.globals.update(fname=lambda f: f.upper(), series_class=lambda f: "bar")
    src = (
        (open("src/arena/site/templates/index.html", encoding="utf-8").read())  # noqa: PTH123, SIM115
        .split("{% macro bars_featured")[1]
        .split("{% endmacro %}")[0]
    )
    tpl = env.from_string(
        "{% macro bars_featured" + src + "{% endmacro %}{{ bars_featured(row, fs) }}"
    )
    texts = {"agent_graph": SKIP_HELP["not_sampled"], "agent_committee": SKIP_HELP["error"]}
    row = {"pn": {"ml": 0.8}, "why_text": texts}
    html = tpl.render(row=row, fs=["ml", "agent_graph", "agent_committee", "agent"], root="")
    assert "3 forecasters did not answer this one" in html
    assert SKIP_HELP["not_sampled"] in html and SKIP_HELP["error"] in html
    assert "no forecast recorded" in html  # a forecaster with no skip record is not hidden
    assert html.count('class="fill"') == 1  # only the answered one has a bar
