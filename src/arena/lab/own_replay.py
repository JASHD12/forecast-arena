"""The `ml` probability each replayed question would have had on its morning (T444b, I3).

Crypto and currency models have no fitted parameters, so they are applied directly. The power
model is retrained walk-forward on an expanding window, every `retrain_days`, with targets only up
to the day before the batch (the setting of `backtest/power.py`), so no row sees its own future.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from datetime import date, timedelta
from typing import Any

from arena.evals.golden import GoldenItem


def stateless(models: Mapping[str, Any], items: Sequence[GoldenItem]) -> dict[str, float]:
    """`p_ml` of items whose topic model has no fitted state (crypto, markets)."""
    out: dict[str, float] = {}
    for it in items:
        model = models.get(it.question.domain)
        if model is not None:
            out[it.question.question_id] = float(model.probability(it.question, it.context))
    return out


def walk_forward(
    items: Sequence[GoldenItem],
    fit: Callable[[date], Any],
    *,
    retrain_days: int = 91,
) -> dict[str, float]:
    """`p_ml` with a model fitted on data up to the day before each batch, refitted every
    `retrain_days`; `fit(train_end)` returns an object with `.train_end` and `.probability`."""
    out: dict[str, float] = {}
    model: Any = None
    for it in sorted(items, key=lambda i: (i.question.batch_date, i.question.question_id)):
        day = it.question.batch_date
        if model is None or (day - model.train_end).days > retrain_days:
            model = fit(day - timedelta(days=1))
        out[it.question.question_id] = float(model.probability(it.question, it.context))
    return out
