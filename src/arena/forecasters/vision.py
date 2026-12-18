"""Forecasters that see a chart of the as-of data (T412, SPEC 7.0 multimodal inputs).

`llm_vision` is `llm_context` plus the chart; `llm_vision_only` (an evaluation arm, never
live) gets the chart and no numbers, so a gain of `llm_vision` can be attributed to reading
the picture. The chart is drawn from the same context the text forecaster sees, so there is
no extra information (I3). Image bytes are not stored: the forecast records each image's
SHA-256, size and the renderer version, and `arena vision rebuild` redraws them. If no chart
can be drawn or the client takes no images, the skip says so; the forecaster never answers
from the text alone under its own id (I6).
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from arena.forecasters.llm import LLMContext, render_context
from arena.llm import prompts
from arena.llm.client import UserText
from arena.models import Forecast, Question, Skip
from arena.vision.render import ChartImage, render_charts, renderer_version

#: The prompt and chart revision of the vision forecasters (a new one for any change, I8).
VISION_REVISION = "vision-r1"


class LLMVision(LLMContext):
    """`llm_context`'s question and data, plus a chart of the series."""

    forecaster_id = "llm_vision"
    prompt_files = ("system", "repair", "vision_user")
    user_prompt_name = "vision_user"
    with_numbers = True

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self._charts: dict[str, tuple[ChartImage, ...]] = {}

    def version(self) -> str:
        """As `llm_context`, plus the vision revision and the renderer version."""
        return f"{super().version()}|{VISION_REVISION}|render-{renderer_version()}"

    def user_prompt(self, q: Question, ctx: dict[str, Any], asof: datetime) -> str:
        """The vision prompt (with the JSON data unless `with_numbers` is off)."""
        text = (
            prompts.load(self.user_prompt_name, self.prompt_version)
            .replace("{today}", asof.date().isoformat())
            .replace("{lock_time}", q.lock_time.strftime("%Y-%m-%d %H:%M UTC"))
            .replace("{question}", q.text)
            .replace("{rule}", q.resolution_rule)
            .replace("{asof}", asof.strftime("%Y-%m-%d %H:%M UTC"))
        )
        return text.replace("{context}", render_context(ctx)) if self.with_numbers else text

    def first_turn(self, q: Question, ctx: dict[str, Any], asof: datetime) -> UserText:
        """The prompt with the chart(s) of this question."""
        return UserText(
            self.user_prompt(q, ctx, asof), tuple(c.block for c in self._charts[q.question_id])
        )

    def forecast(self, q: Question, ctx: dict[str, Any], asof: datetime) -> Forecast | Skip:
        """See `Forecaster.forecast`; a question without a chart is a recorded skip."""
        if self.client is None or (self.sample is not None and q.question_id not in self.sample):
            return super().forecast(q, ctx, asof)  # model_missing / not_sampled
        charts = render_charts(q, ctx)
        if not charts:
            return self._skip(q, "error", "no_chart: the context has no plottable series", asof)
        self._charts[q.question_id] = charts
        try:
            out = super().forecast(q, ctx, asof)
        finally:
            self._charts.pop(q.question_id, None)
        if isinstance(out, Forecast):
            meta = {**out.meta, "images": [c.meta() for c in charts], "vision": VISION_REVISION}
            out = out.model_copy(update={"meta": meta})
        return out


class LLMVisionOnly(LLMVision):
    """The chart, the question and the rule; no numbers (evaluation arm only)."""

    forecaster_id = "llm_vision_only"
    prompt_files = ("system", "repair", "vision_only_user")
    user_prompt_name = "vision_only_user"
    with_numbers = False
