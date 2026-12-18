"""Rewards, soft targets and the stacking layer of `llm_own` (T442).

All of it is pure arithmetic on numbers known after the fact only where training needs them
(`outcome`); the stacking layer itself uses only `p_model` and `p_ml`, so it runs the same live.
"""

from __future__ import annotations

import math
from collections.abc import Sequence

import numpy as np
from sklearn.linear_model import LogisticRegression

CLIP = 0.01


def clip(p: float) -> float:
    """Probabilities are kept in [0.01, 0.99], like the scoring code."""
    return min(1 - CLIP, max(CLIP, p))


def logit(p: float) -> float:
    """Log odds of a clipped probability."""
    p = clip(p)
    return math.log(p / (1 - p))


def sigmoid(x: float) -> float:
    """Numerically safe logistic function."""
    return 1 / (1 + math.exp(-x)) if x >= 0 else math.exp(x) / (1 + math.exp(x))


def brier(p: float, outcome: int) -> float:
    """Squared error of a probability."""
    return (p - outcome) ** 2


def reward(
    p: float | None,
    outcome: int,
    *,
    valid: bool,
    tokens: int = 0,
    max_tokens: int = 256,
    format_weight: float = 0.05,
    length_weight: float = 0.02,
) -> float:
    """RL reward: minus the Brier score, plus a format bonus and a small length penalty.

    A reply without a parsed probability scores the worst Brier (1.0) and no format bonus.
    """
    if p is None or not valid:
        return -1.0 - length_weight * min(1.0, tokens / max(1, max_tokens))
    return (
        -brier(clip(p), outcome)
        + format_weight
        - length_weight * min(1.0, tokens / max(1, max_tokens))
    )


def soft_target(
    outcome: int,
    p_ml: float,
    p_teacher: float | None = None,
    *,
    w_out: float = 0.7,
    w_teacher: float = 0.0,
) -> float:
    """Training target `w_out*outcome + w_teacher*p_teacher + rest*p_ml` (weights sum to 1).

    `p_teacher` is None unless the owner allowed a Claude teacher (H62); then its weight is 0.
    """
    if p_teacher is None:
        w_teacher = 0.0
    w_ml = 1.0 - w_out - w_teacher
    if w_ml < -1e-9 or not 0.0 <= w_out <= 1.0:
        raise ValueError("weights must be in [0, 1] and sum to at most 1")
    t = w_out * outcome + w_ml * p_ml + w_teacher * (p_teacher or 0.0)
    return clip(t)


def stack_layer(p_model: float, p_ml: float, coef: tuple[float, float, float]) -> float:
    """`sigmoid(a*logit(p_model) + b*logit(p_ml) + c)`, clipped: the shipped probability."""
    a, b, c = coef
    return clip(sigmoid(a * logit(p_model) + b * logit(p_ml) + c))


def fit_stack_layer(
    p_model: Sequence[float], p_ml: Sequence[float], outcomes: Sequence[int]
) -> tuple[float, float, float]:
    """Fit the layer on validation rows only (logistic regression on the two log odds)."""
    if len(p_model) < 20 or len(set(outcomes)) < 2:
        return (0.0, 1.0, 0.0)  # too little data: fall back to the ML probability
    x = np.array([[logit(m), logit(b)] for m, b in zip(p_model, p_ml, strict=True)])
    y = np.array(list(outcomes))
    lr = LogisticRegression(C=1.0, max_iter=1000).fit(x, y)
    return (float(lr.coef_[0][0]), float(lr.coef_[0][1]), float(lr.intercept_[0]))
