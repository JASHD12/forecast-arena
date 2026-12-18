"""T413: `agent_vision` and its `get_chart` tool (FakeLLM only)."""

import json
from datetime import UTC, datetime

from test_vision_render import CASES

from arena.agent.tools import CHART_SPEC, ToolBox
from arena.agent.vision import AGENT_VISION_REVISION, AgentVision
from arena.llm.client import FakeLLM, ToolCall, ToolResults, UserText, tool_reply
from arena.models import Forecast
from arena.vision.render import render_charts

ASOF = datetime(2026, 11, 12, 6, tzinfo=UTC)
GOOD = json.dumps({"probability": 0.6, "rationale": "Trend.", "key_factors": ["trend"]})
Q, CTX = CASES["power"]


def box(**kw):
    return ToolBox(CTX, ASOF, chart=lambda n: render_charts(Q, CTX, last_days=n), **kw)


def test_get_chart_returns_text_plus_an_image_and_uses_a_call():
    b = box(max_calls=2)
    text, err = b.run(ToolCall("c1", "get_chart", {"lookback_days": 4}))
    data = json.loads(text)["data"]
    assert not err and data["lookback_days"] == 4 and data["last_day"] == "2026-11-11"
    ((cid, imgs),) = b.take_images()
    assert cid == "c1" and imgs[0].width == 800
    assert b.take_images() == ()  # taken once
    assert b.calls_left == 1
    assert b.chart_meta[0]["sha256"] == imgs[0].sha256


def test_the_chart_shows_only_the_requested_last_days():
    full = render_charts(Q, CTX)[0].block.sha256
    short = render_charts(Q, CTX, last_days=3)[0].block.sha256
    assert full != short


def test_get_chart_respects_the_call_limit_and_missing_renderer():
    b = box(max_calls=1)
    assert not b.run(ToolCall("1", "get_chart", {}))[1]
    text, err = b.run(ToolCall("2", "get_chart", {}))
    assert err and "limit" in text
    text, err = ToolBox(CTX, ASOF).run(ToolCall("3", "get_chart", {}))
    assert err and "no chart renderer" in text


def test_a_context_without_a_series_is_an_error_result_not_an_image():
    b = ToolBox({"daily": []}, ASOF, chart=lambda n: render_charts(Q, {"daily": []}, last_days=n))
    text, err = b.run(ToolCall("1", "get_chart", {}))
    assert err and "no chart" in text and b.take_images() == ()


def test_the_trace_holds_no_bytes():
    b = box()
    b.run(ToolCall("c1", "get_chart", {}))
    trace = json.dumps(b.compact_trace())
    assert "iVBOR" not in trace and "sha256" not in trace


def test_forecast_loop_sends_the_image_in_the_tool_result_and_records_hashes():
    fake = FakeLLM([tool_reply(ToolCall("c1", "get_chart", {})), GOOD])
    f = AgentVision(fake, per_domain=3, max_tool_calls=3)
    out = f.forecast(Q, CTX, ASOF)
    assert isinstance(out, Forecast) and out.probability == 0.6
    second_turns = fake.calls[1][1]
    results = next(t for t in second_turns if isinstance(t, ToolResults))
    assert results.images and results.images[0][0] == "c1"
    assert out.meta["images"][0]["sha256"] == results.images[0][1][0].sha256
    assert out.meta["vision"] == AGENT_VISION_REVISION
    assert any(t.name == CHART_SPEC.name for t in fake.calls[0][2])
    assert isinstance(second_turns[0], UserText) and not second_turns[0].images


def test_version_and_prompt_name_the_chart_tool():
    f = AgentVision(FakeLLM([]), per_domain=3)
    assert AGENT_VISION_REVISION in f.version() and "render-chart-r1" in f.version()
    assert "get_chart" in f._system(Q)
