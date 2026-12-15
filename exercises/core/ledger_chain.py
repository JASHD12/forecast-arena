"""Exercise 1 (T551): a hash-chained, append-only log. Write it yourself; do not copy.

The project's version is `src/arena/ledger/` (read it after you finish, not before). Spec:

- `Chain()` starts empty. `head` is the hash of the last entry, or "0" * 64 when empty.
- `append(record)` takes a dict with a string field "id". It refuses an id it has seen
  (`ValueError`). The entry hash is sha256 of the previous hash followed by the record serialised
  as canonical JSON (keys sorted, separators "," and ":", UTF-8). It returns the new hash.
- `entries` is the list of (record, hash) pairs in order.
- `verify(entries)` (a module function) returns None when every hash is right, else the index of
  the first entry whose hash does not match. Changing, removing or reordering any earlier record
  must be detected.

Interview angle: why does changing record 3 break every hash after it? Why is that not enough to
prove *when* a record was written (and what does this project add: git history and a lock time)?
"""

from __future__ import annotations

from typing import Any

GENESIS = "0" * 64


class Chain:
    def __init__(self) -> None:
        raise NotImplementedError

    @property
    def head(self) -> str:
        raise NotImplementedError

    @property
    def entries(self) -> list[tuple[dict[str, Any], str]]:
        raise NotImplementedError

    def append(self, record: dict[str, Any]) -> str:
        raise NotImplementedError


def verify(entries: list[tuple[dict[str, Any], str]]) -> int | None:
    raise NotImplementedError
