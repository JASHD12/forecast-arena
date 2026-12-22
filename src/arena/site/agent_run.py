"""The timeline of one recorded agent run (T625): model call, the tools it asked for, next call.

Everything comes from the stored trace. Tool calls carry no time stamp, so the pause between two
model calls is called that and never "tool time". Where the recorded tool calls are not exactly the
ones the model asked for, in that order, their place in the run is unknown and is not guessed.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from arena.site.llm_obs import token_cost


def _model_step(span: dict[str, Any], begin: datetime) -> dict[str, Any]:
    start = datetime.fromisoformat(span["start"])
    return {
        "kind": "model",
        "at": (start - begin).total_seconds(),
        "seconds": float(span.get("duration_ms") or 0) / 1000,
        "model": span.get("model", ""),
        "input_tokens": int(span.get("input_tokens", 0)),
        "output_tokens": int(span.get("output_tokens", 0)),
        "cached_tokens": int(span.get("cache_read_tokens", 0)),
        "cost": token_cost([span]),
        "asked": list(span.get("tools_requested") or []),
        "repair": bool(span.get("repair")),
        "error": span.get("error"),
        "pause": None,
    }


def timeline(trace: dict[str, Any]) -> dict[str, Any]:
    """The steps of a trace in order, and the totals over its model calls."""
    spans = sorted(trace.get("spans") or [], key=lambda s: s["start"])
    calls = list(trace.get("tool_calls") or [])
    asked = [name for s in spans for name in s.get("tools_requested") or []]
    placed = asked == [c.get("tool") for c in calls]
    steps: list[dict[str, Any]] = []
    begin = datetime.fromisoformat(spans[0]["start"]) if spans else None
    done = 0
    for i, span in enumerate(spans):
        assert begin is not None  # noqa: S101
        step = _model_step(span, begin)
        steps.append(step)
        if i + 1 < len(spans):
            following = datetime.fromisoformat(spans[i + 1]["start"])
            step["pause"] = max(0.0, (following - begin).total_seconds() - _end(step))
        if placed and step["asked"]:
            used = calls[done : done + len(step["asked"])]
            done += len(used)
            steps.append({"kind": "tools", "calls": used, "placed": True})
    if calls and not placed:
        steps.append({"kind": "tools", "calls": calls, "placed": False})
    if trace.get("a2a_calls"):
        steps.append({"kind": "agents", "calls": trace["a2a_calls"]})
    models = [s for s in steps if s["kind"] == "model"]
    usage = trace.get("usage") or {}
    counted = (usage.get("requests"), usage.get("input_tokens"), usage.get("output_tokens"))
    tokens = [sum(s[k] for s in models) for k in ("input_tokens", "output_tokens")]
    return {
        "steps": steps,
        # a run that broke off can count other calls than the trace holds: show both
        "counted": usage if usage and counted != (len(models), *tokens) else None,
        "calls": len(models),
        "tools": len(calls),
        "failed_tools": sum(1 for c in calls if not c.get("ok")),
        "input_tokens": tokens[0],
        "output_tokens": tokens[1],
        "cost": token_cost(spans) if spans else None,
        "seconds": max((_end(s) for s in models), default=0.0),
    }


def _end(step: dict[str, Any]) -> float:
    return float(step["at"]) + float(step["seconds"])
