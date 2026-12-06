"""Exercise 1: a scalar autograd value (idea: Karpathy's micrograd, written by you)."""

from __future__ import annotations

import math


class Value:
    """A number that remembers how it was computed, so `backward` can fill in `grad`."""

    def __init__(self, data: float, children: tuple[Value, ...] = ()) -> None:
        self.data = float(data)
        self.grad = 0.0
        self._children = children
        self._backward = lambda: None

    def __add__(self, other: Value | float) -> Value:
        raise NotImplementedError("implement addition and its local gradient")

    def __mul__(self, other: Value | float) -> Value:
        raise NotImplementedError("implement multiplication and its local gradient")

    def tanh(self) -> Value:
        _ = math.tanh(self.data)
        raise NotImplementedError("implement tanh and its local gradient")

    def backward(self) -> None:
        """Set `self.grad = 1` and push gradients to every value it depends on (topological order)."""
        raise NotImplementedError("walk the graph in reverse topological order")
