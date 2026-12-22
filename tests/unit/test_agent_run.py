"""T625: the timeline of a recorded agent run."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest
from jinja2 import Environment, PackageLoader, select_autoescape

from arena.site.agent_run import timeline
from arena.site.llm_obs import runs_with_tools, token_cost, usage_rows

RUN_JS = Path(__file__).resolve().parents[2] / "src/arena/site/static/run.js"


def _span(seq: int, start: str, ms: float, asked: list[str], **more: Any) -> dict[str, Any]:
    return {
        "seq": seq, "start": f"2026-12-20T01:10:{start}+00:00", "duration_ms": ms,
        "forecaster_id": "agent", "provider": "anthropic", "model": "claude-haiku-5-5",
        "input_tokens": 1000 * (seq + 1), "output_tokens": 100, "error": None, "repair": False,
        "tools_requested": asked, **more,
    }  # fmt: skip


def _call(tool: str, ok: bool = True) -> dict[str, Any]:
    error = None if ok else "HttpError: <b>timeout</b>"
    return {"tool": tool, "ok": ok, "error": error, "sources": [], "result_chars": 9 if ok else 0}


FAILED = {
    "forecaster_id": "agent",
    "outcome": "forecast",
    "question_id": "attention-x",
    "spans": [
        _span(0, "00.000000", 1500, ["get_base_rate", "search_news"]),
        _span(1, "31.500000", 2000, ["search_news"]),
        _span(2, "33.600000", 1000, []),
    ],
    "tool_calls": [_call("get_base_rate"), _call("search_news", False), _call("search_news")],
    "usage": {"input_tokens": 6000, "output_tokens": 300, "requests": 3},
}


def _html(trace: dict[str, Any]) -> str:
    env = Environment(
        loader=PackageLoader("arena.site", "templates"), autoescape=select_autoescape()
    )
    macro = env.get_template("_agent_run.html").module.agent_run  # type: ignore[attr-defined]
    return " ".join(str(macro(timeline(trace), "AI agent")).split())


def test_tools_follow_the_call_that_asked_for_them_and_a_failure_shows() -> None:
    run = timeline(FAILED)
    assert [s["kind"] for s in run["steps"]] == ["model", "tools", "model", "tools", "model"]
    assert [c["tool"] for c in run["steps"][1]["calls"]] == ["get_base_rate", "search_news"]
    assert run["steps"][0]["pause"] == pytest.approx(30.0)
    assert run["steps"][2]["pause"] == pytest.approx(0.1)
    assert run["steps"][4]["pause"] is None
    assert run["failed_tools"] == 1 and run["seconds"] == pytest.approx(34.6)
    html = _html(FAILED)
    assert "30.0 s between calls" in html and "✗ failed" in html
    assert "&lt;b&gt;timeout" in html and "<b>timeout" not in html


def test_the_steps_add_up_to_the_recorded_totals() -> None:
    run = timeline(FAILED)
    models = [s for s in run["steps"] if s["kind"] == "model"]
    usage = FAILED["usage"]
    assert run["input_tokens"] == sum(s["input_tokens"] for s in models) == usage["input_tokens"]
    assert run["output_tokens"] == sum(s["output_tokens"] for s in models) == usage["output_tokens"]
    assert run["calls"] == usage["requests"] and run["tools"] == len(FAILED["tool_calls"])
    assert run["cost"] == pytest.approx(sum(s["cost"] for s in models))
    # the same price formula as the observability page
    (row,) = usage_rows(FAILED["spans"])
    assert run["cost"] == pytest.approx(row.cost_usd)


def test_a_run_that_broke_off_shows_both_counts() -> None:
    assert timeline(FAILED)["counted"] is None
    html = _html({**FAILED, "spans": [], "tool_calls": [], "outcome": "error"})
    assert "0 model calls" in html and "own counter says 3 model calls" in html


def test_a_run_without_tools() -> None:
    trace = {**FAILED, "spans": [_span(0, "00.000000", 1500, [])], "tool_calls": []}
    run = timeline(trace)
    assert [s["kind"] for s in run["steps"]] == ["model"] and run["tools"] == 0
    html = _html(trace)
    assert "Asked for no tool" in html and "run-play" not in html  # one step needs no player


def test_a_run_that_asked_other_agents() -> None:
    calls = [
        {"agent": "historian", "duration_ms": 17000, "error": None, "state": "COMPLETED"},
        {"agent": "news-scout", "duration_ms": 900, "error": "unreachable", "state": "FAILED"},
    ]
    trace = {**FAILED, "tool_calls": None, "a2a_calls": calls}
    trace["spans"] = [_span(0, "00.000000", 1500, [])]
    assert timeline(trace)["steps"][-1] == {"kind": "agents", "calls": calls}
    assert "historian" in _html(trace) and "unreachable" in _html(trace)


def test_unmatched_tool_calls_are_not_given_a_place() -> None:
    run = timeline({**FAILED, "tool_calls": [_call("load_skill")]})
    assert [s["kind"] for s in run["steps"]] == ["model", "model", "model", "tools"]
    assert run["steps"][-1]["placed"] is False


def test_a_trace_without_spans_and_an_unknown_price() -> None:
    assert timeline({"forecaster_id": "agent", "tool_calls": []})["steps"] == []
    assert token_cost([_span(0, "00.0", 1, [], provider="nobody", model="x")]) is None
    assert token_cost([_span(0, "00.0", 1, [], provider="llama_cpp", model="x")]) == 0


def test_how_many_answers_used_a_tool() -> None:
    bare = {**FAILED, "tool_calls": []}
    other = {**FAILED, "forecaster_id": "agent_graph"}
    skipped = {**FAILED, "outcome": "bad_output"}
    assert runs_with_tools([FAILED, bare, other, skipped], "agent") == (1, 2)


@pytest.mark.skipif(shutil.which("node") is None, reason="needs Node")
def test_the_player_starts_over_after_the_last_step() -> None:
    code = f"const m=require({json.dumps(str(RUN_JS))});"
    code += "console.log(JSON.stringify([-1,0,3,4].map(i=>m.following(i,5))))"
    out = subprocess.run(["node", "-e", code], capture_output=True, text=True, check=True)
    assert json.loads(out.stdout) == [0, 1, 4, 0]
