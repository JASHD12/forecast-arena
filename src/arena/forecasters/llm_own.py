"""`llm_own`: our own trained open-weight model as an experimental forecaster (T443).

Qwen3.5-4B, fine-tuned by the pipeline of `lab/prereg/llm-own-r1.md` (mid-training, SFT with a
probability head, RL with a Brier reward), run on the runner CPU through llama.cpp. It reads a
prompt that carries the ML probability, the base rate, the reference estimate and the peers'
probabilities (`ctx["peer_forecasts"]`, so it is listed after them), scores YES and NO as one
forward pass, and ships `stack_layer(p_model, p_ml)`: a per-topic layer fitted on validation
data only, so it can always fall back to the ML probability. No text, no parse failures. No
silent fallback: a missing artefact, a failed load or a failed call is a skip with its reason
(I6). The flag is off until the owner has read the gates (H60).
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from arena.agent.quant import numeric_estimate
from arena.forecasters.llm import LLMContext
from arena.forecasters.own import own_features as feat
from arena.forecasters.own.ft_runtime import Scorer
from arena.forecasters.own.own_artefact import OwnArtefact
from arena.forecasters.own.own_reward import clip, sigmoid, stack_layer
from arena.llm.client import LLMError
from arena.memory.store import TrackRecordMemory
from arena.models import Forecast, Question, Skip


class LLMOwn(LLMContext):
    """`llm_own`; `scorer=None` records `model_missing` skips with `missing`."""

    forecaster_id = "llm_own"
    needs_peers = True  # reads `ctx["peer_forecasts"]` (listed after ml, base_rate, llm_context)

    def __init__(
        self,
        scorer: Scorer | None,
        artefact: OwnArtefact | None,
        per_domain: int = 3,
        *,
        features: feat.Features = feat.Features(),  # noqa: B008 - frozen dataclass
        memory: TrackRecordMemory | None = None,
        missing: str = "llm_own is not published yet",
    ) -> None:
        super().__init__(None, per_domain)
        self.scorer, self.artefact, self.missing = scorer, artefact, missing
        self.features, self.memory = features, memory

    def version(self) -> str:
        """Artefact hash, stacking layer, prompt-features revision."""
        tag = f"{feat.FEATURES_REVISION}|head"
        return "none|" + tag if self.artefact is None else self.artefact.version(tag)

    def _estimate(self, q: Question, ctx: dict[str, Any]) -> dict[str, Any] | None:
        try:
            return numeric_estimate(q, ctx)
        except (ValueError, KeyError, IndexError, TypeError):
            return None  # no reference estimate for this topic or template

    def forecast(self, q: Question, ctx: dict[str, Any], asof: datetime) -> Forecast | Skip:
        """See `Forecaster.forecast`."""
        if self.scorer is None or self.artefact is None:
            return self._skip(q, "model_missing", self.missing, asof)
        if self.sample is not None and q.question_id not in self.sample:
            return self._skip(q, "not_sampled", "not in today's LLM sample", asof)
        peers: dict[str, float] = {
            k: float(v) for k, v in ctx.get("peer_forecasts", {}).items() if v is not None
        }
        p_ml = peers.get("ml")
        if p_ml is None:
            return self._skip(q, "not_sampled", "no ml forecast for this question", asof)
        card, similar = None, []
        if self.memory is not None and self.features.memory:
            recalled = self.memory.recall(q, asof, k=feat.MAX_SIMILAR)
            card, similar = recalled["calibration"], recalled["cases"]
        user = feat.build_prompt(
            q,
            ctx,
            asof,
            p_ml=p_ml,
            base_rate=peers.get("base_rate"),
            estimate=self._estimate(q, ctx),
            peers={k: v for k, v in peers.items() if k not in ("ml", "base_rate")},
            memory_card=card,
            similar=similar,
            features=self.features,
        )
        try:
            margin = self.scorer.margin(feat.SYSTEM_PROMPT, user)
        except LLMError as exc:
            return self._skip(q, "error", f"{type(exc).__name__}: {exc}", asof)
        p_model = clip(sigmoid(margin))
        coef = self.artefact.stack_for(q.domain)
        return Forecast(
            forecast_id=f"{q.question_id}::{self.forecaster_id}",
            question_id=q.question_id,
            forecaster_id=self.forecaster_id,
            forecaster_version=self.version(),
            probability=stack_layer(p_model, p_ml, coef),
            created_at=asof,
            meta={
                "model": self.scorer.model,
                "provider": "llama_cpp",
                "features": feat.FEATURES_REVISION,
                "margin": round(margin, 6),
                "p_model": round(p_model, 6),
                "p_ml": round(p_ml, 6),
                "stack": list(coef),
                "artefact_sha256": self.artefact.sha256,
                "experimental": True,
            },
        )
