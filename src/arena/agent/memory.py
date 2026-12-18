"""`agent_memory` (T420): `agent_skills` plus a recall of the agent's own track record.

The `recall_memory` tool returns a calibration card for this kind of question and the closest
earlier cases (`arena.memory.store`). The memory is built by code from questions that resolved
before the forecast time (I3); the algorithm and the prompt (`agent_system_v9`) are frozen under
`MEMORY_REVISION`, so a change needs a new version (I8). The forecast's meta records the memory
revision, how many cases it held and its fingerprint, never the cases themselves.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from arena.agent.quant import AgentSkills
from arena.agent.tools import MEMORY_SPEC, ToolBox
from arena.memory.store import MEMORY_REVISION, TrackRecordMemory
from arena.models import Forecast, Question, Skip


class AgentMemory(AgentSkills):
    """`agent_memory`: `agent_skills` plus `recall_memory`."""

    forecaster_id = "agent_memory"
    prompt_versions = {"agent_system": "v9"}  # noqa: RUF012 - read-only class default

    def __init__(self, *args: Any, memory: TrackRecordMemory | None = None, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.memory = memory if memory is not None else TrackRecordMemory()
        self.tools = (*self.tools, MEMORY_SPEC)

    def version(self) -> str:
        """The skills version plus the memory revision (the prompt fingerprint is in it)."""
        return f"{super().version()}|{MEMORY_REVISION}"

    def _toolbox(self, q: Question, ctx: dict[str, Any], asof: datetime, **extra: Any) -> ToolBox:
        return super()._toolbox(
            q,
            ctx,
            asof,
            memory=lambda k, same_domain: self.memory.recall(q, asof, k=k, same_domain=same_domain),
            **extra,
        )

    def forecast(self, q: Question, ctx: dict[str, Any], asof: datetime) -> Forecast | Skip:
        """See `Forecaster.forecast`; adds what the memory held to the forecast's meta."""
        out = super().forecast(q, ctx, asof)
        if isinstance(out, Forecast):
            meta = {
                **out.meta,
                "memory": MEMORY_REVISION,
                "memory_cases": len(self.memory),
                "memory_fingerprint": self.memory.fingerprint(),
            }
            out = out.model_copy(update={"meta": meta})
        return out
