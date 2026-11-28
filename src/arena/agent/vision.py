"""`agent_vision` (T413): the agent plus a `get_chart` tool that returns an image.

The chart is drawn from the same as-of context as `get_series` (the gateway, I3), counts as
one of the research calls, and is shown to the model as an image in the tool result. The
forecast records the hash, size and renderer of each chart sent, never the bytes.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from arena.agent.forecaster import AgentForecaster
from arena.agent.tools import CHART_SPEC, SIMILAR_SPEC, TOOL_SPECS, ToolBox
from arena.models import Forecast, Question, Skip
from arena.vision.render import render_charts, renderer_version

#: Revision of the chart tool and its prompt (`agent_system_v8`); any change needs a new one (I8).
AGENT_VISION_REVISION = "agent-vision-r1"


class AgentVision(AgentForecaster):
    """`agent_vision`: `agent` plus `get_chart`."""

    forecaster_id = "agent_vision"
    prompt_versions = {"agent_system": "v8"}  # noqa: RUF012 - read-only class default

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.tools = (*TOOL_SPECS, CHART_SPEC, *((SIMILAR_SPEC,) if self.retriever else ()))
        self._boxes: dict[str, ToolBox] = {}

    def version(self) -> str:
        """The agent version plus the chart-tool revision and the renderer version."""
        return f"{super().version()}|{AGENT_VISION_REVISION}|render-{renderer_version()}"

    def _toolbox(self, q: Question, ctx: dict[str, Any], asof: datetime, **extra: Any) -> ToolBox:
        box = super()._toolbox(
            q, ctx, asof, chart=lambda days: render_charts(q, ctx, last_days=days), **extra
        )
        self._boxes[q.question_id] = box
        return box

    def forecast(self, q: Question, ctx: dict[str, Any], asof: datetime) -> Forecast | Skip:
        """See `Forecaster.forecast`; adds the charts that were shown to the forecast's meta."""
        try:
            out = super().forecast(q, ctx, asof)
        finally:
            box = self._boxes.pop(q.question_id, None)
        if isinstance(out, Forecast) and box is not None:
            meta = {**out.meta, "images": list(box.chart_meta), "vision": AGENT_VISION_REVISION}
            out = out.model_copy(update={"meta": meta})
        return out
