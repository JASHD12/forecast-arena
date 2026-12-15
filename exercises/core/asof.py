"""Exercise 3 (T551): an as-of data gateway. Write it yourself.

The project's rule is SPEC 7.0 (`docs/SPEC.md`): a forecaster may only see data that was available
at forecast time. Spec:

- `AsOfStore.put(key, value, available_at)` stores a version of `key` (several versions per key;
  `available_at` is a timezone-aware datetime; a naive datetime is a `ValueError`).
- `AsOfStore.get(key, asof)` returns the value of the latest version with available_at <= asof.
  If none is available yet, raise `LookupError` (never return a later version, never guess).
- Versions may be put in any order.

Interview angle: what is leakage in a backtest, and why is "available at" different from "valid
for" (a forecast for tomorrow published today; a price revised a week later)?
"""

from __future__ import annotations

from datetime import datetime
from typing import Any


class AsOfStore:
    def __init__(self) -> None:
        raise NotImplementedError

    def put(self, key: str, value: Any, available_at: datetime) -> None:
        raise NotImplementedError

    def get(self, key: str, asof: datetime) -> Any:
        raise NotImplementedError
