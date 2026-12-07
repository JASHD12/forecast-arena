"""Exercise 2: single-head causal self-attention in NumPy (idea: nanoGPT's CausalSelfAttention)."""

from __future__ import annotations

import numpy as np


def causal_attention(q: np.ndarray, k: np.ndarray, v: np.ndarray) -> np.ndarray:
    """q, k, v have shape (t, d). Position i may only look at positions 0..i. Returns (t, d).

    Scores are q @ k.T / sqrt(d); masked scores are -inf; a softmax over each row weights v."""
    raise NotImplementedError("implement the scores, the causal mask, the softmax and the mix")
