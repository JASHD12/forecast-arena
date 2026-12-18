"""Exercise 3: one step of byte-pair encoding (idea: Karpathy's minbpe, written by you)."""

from __future__ import annotations


def most_common_pair(ids: list[int]) -> tuple[int, int] | None:
    """The adjacent pair that occurs most often (the smaller pair wins a tie); None if no pair."""
    raise NotImplementedError("count adjacent pairs")


def merge(ids: list[int], pair: tuple[int, int], new_id: int) -> list[int]:
    """Replace every non-overlapping occurrence of `pair`, left to right, by `new_id`."""
    raise NotImplementedError("scan left to right")
