"""The Platt fit of the fine-tuning runs, without torch (T244; used by the Space, T562).

`train.py` re-exports it, so the recorded lab run and the Space's own calibration run fit their
maps with the same code.
"""

from __future__ import annotations

from collections.abc import Sequence

from sklearn.linear_model import LogisticRegression


def fit_platt(margins_val: Sequence[float], outcomes: Sequence[float]) -> tuple[float, float]:
    """Platt map P = sigmoid(a * margin + b), fitted on validation data only."""
    if len(set(outcomes)) < 2:
        raise ValueError("calibration needs both outcomes")
    clf = LogisticRegression(C=1e6, max_iter=1000)
    clf.fit([[m] for m in margins_val], list(outcomes))
    return float(clf.coef_[0][0]), float(clf.intercept_[0])
