# ruff: noqa: E501
"""Layer-c tool evaluation: do the stored live traces respect the harness rules? (T501)

Layers: (a) direct tool tests on recorded as-of contexts and (b) scripted fake-model loops live in
`tests/unit/test_tool_evals.py`; this module is (c), an audit of the traces that the morning job
stored in the public ledger. For every tool it reports calls, failures and rule violations:
more research calls than the limit, a news or Wikipedia call that returned no source, a stored
trace without arguments. Descriptive; a rule that is violated is a bug to fix, not a score.
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime
from typing import Any

from arena.agent.tools import MEMORY_TOOL, SKILL_TOOL
from arena.lab.results import LabResult

SOURCE_TOOLS = ("search_news", "wikipedia_summary")
#: Tools that do not use up the research-call limit.
FREE_TOOLS = (SKILL_TOOL, MEMORY_TOOL)


def audit(
    traces: Iterable[dict[str, Any]], max_calls: int = 4
) -> tuple[dict[str, dict[str, int]], list[str]]:
    """Per tool: questions, calls, failed calls, calls without a source (source tools only); and a
    list of violations (question, forecaster, what)."""
    per: dict[str, dict[str, int]] = {}
    violations: list[str] = []
    for t in traces:
        calls = t.get("tool_calls", [])
        research = [c for c in calls if c.get("tool") not in FREE_TOOLS]
        who = f"{t.get('forecaster_id')}/{t.get('question_id')}"
        if len(research) > max_calls:
            violations.append(f"{who}: {len(research)} research calls, limit {max_calls}")
        seen: set[str] = set()
        for c in calls:
            name = str(c.get("tool"))
            row = per.setdefault(name, {"questions": 0, "calls": 0, "failed": 0, "no_source": 0})
            row["calls"] += 1
            if name not in seen:
                row["questions"] += 1
                seen.add(name)
            if c.get("ok") is False:
                row["failed"] += 1
            elif name in SOURCE_TOOLS and not [s for s in c.get("sources", []) if s]:
                row["no_source"] += 1
            if "args" not in c:
                violations.append(f"{who}: call to {name} stored without arguments")
    return per, violations


def to_lab_result(traces: list[dict[str, Any]], max_calls: int, created_at: datetime) -> LabResult:
    """One row per tool; the violations are listed in the notes."""
    per, violations = audit(traces, max_calls)
    metrics: dict[str, dict[str, float | int | str | None]] = {}
    for name, r in sorted(per.items()):
        metrics[name] = {
            "n": r["calls"],
            "questions": r["questions"],
            "tool_error_rate_pct": round(100 * r["failed"] / r["calls"], 2),
            "no_source_calls": r["no_source"],
        }
    return LabResult(
        experiment="tool-evals",
        title="Tool reliability in the stored live traces",
        created_at=created_at.isoformat(),
        why="Agent teams test tools directly, in a controlled loop and in stored traces, because a model score hides which layer failed. (openai-cookbook-harness-evals)",
        metrics=metrics,
        notes=[
            f"{len(traces)} stored trace lines with {sum(r['calls'] for r in per.values())} tool calls; research-call limit {max_calls}.",
            f"Rule violations: {len(violations)}"
            + ("" if not violations else " (" + "; ".join(violations[:5]) + ")"),
            "Layers a and b are unit tests (`tests/unit/test_tool_evals.py`, `test_agent_tools.py`, `test_agent.py`).",
        ],
        limits=[
            "Failed calls include tools that have no data for a topic (for example a news backend that is not configured).",
            "Descriptive; it does not say whether a tool helped the forecast.",
        ],
        card="docs/lab/tool-evals.md",
    )
