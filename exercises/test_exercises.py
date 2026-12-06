"""Tests for the three exercises. They fail until the stubs are implemented."""

from __future__ import annotations

import math

import numpy as np
import pytest

from exercises.bpe_step import merge, most_common_pair
from exercises.causal_attention import causal_attention
from exercises.micrograd_value import Value


def test_value_gradients_match_hand_calculation() -> None:
    a, b, c = Value(2.0), Value(-3.0), Value(10.0)
    out = (a * b + c).tanh()
    out.backward()
    t = math.tanh(2.0 * -3.0 + 10.0)
    d = 1 - t * t
    assert out.data == pytest.approx(t)
    assert a.grad == pytest.approx(d * -3.0)
    assert b.grad == pytest.approx(d * 2.0)
    assert c.grad == pytest.approx(d)


def test_value_reused_node_adds_its_gradients() -> None:
    a = Value(3.0)
    out = a * a + a  # d/da = 2a + 1
    out.backward()
    assert a.grad == pytest.approx(7.0)


def test_causal_attention_matches_torch() -> None:
    torch = pytest.importorskip("torch")
    rng = np.random.default_rng(0)
    q, k, v = (rng.normal(size=(6, 8)).astype("float32") for _ in range(3))
    got = causal_attention(q, k, v)
    want = torch.nn.functional.scaled_dot_product_attention(
        torch.from_numpy(q)[None], torch.from_numpy(k)[None], torch.from_numpy(v)[None], is_causal=True
    )[0].numpy()
    assert got == pytest.approx(want, abs=1e-5)
    q2 = q.copy()
    k2, v2 = k.copy(), v.copy()
    k2[5], v2[5] = 99.0, -99.0  # the last position must not change earlier outputs
    assert causal_attention(q2, k2, v2)[:5] == pytest.approx(got[:5], abs=1e-5)


def test_bpe_worked_example() -> None:
    ids = [97, 97, 97, 98, 100, 97, 97, 97, 98, 100, 97, 97, 97, 98, 97]  # aaabdaaabdaaaba
    assert most_common_pair(ids) == (97, 97)
    assert merge([1, 2, 3, 1, 2], (1, 2), 9) == [9, 3, 9]
    assert merge([5, 5, 5], (5, 5), 7) == [7, 5]
    assert most_common_pair([4]) is None
