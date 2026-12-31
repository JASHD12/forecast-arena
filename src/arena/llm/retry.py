# ruff: noqa: E501
"""One explicit retry for provider overload (HTTP 429 or 529), for new opt-in versions only (T484).

Live forecasters do not use it: a retry can change timing and, rarely, which answer is recorded, so by I8 it
may only be switched on for a new, labelled version or an evaluation run. Place it **inside** `SpendLLM` and give
`SpendLLM` `attempts=2`, so the reservation already covers the second call. Only the overload statuses are retried,
only once; every other error, and a second overload, is raised unchanged. The wait is injected (no bare sleeping
in tests).
"""

from __future__ import annotations

import re
import time
from collections.abc import Callable, Sequence
from typing import Any

from arena.llm.client import LLMClient, LLMError, LLMResponse, ToolSpec, Turn

OVERLOAD = re.compile(r"\bHTTP (429|529)\b")


class RetryOnceLLM:
    """An `LLMClient` that retries one overload error once, after `wait_s` seconds."""

    max_attempts = 2  # `SpendLLM` reserves the worst case of both calls

    def __init__(
        self,
        inner: LLMClient,
        *,
        wait_s: float = 5.0,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.inner = inner
        self.wait_s = wait_s
        self.sleep = sleep
        self.retries = 0
        self.provider = inner.provider
        self.model = inner.model

    def sampling(self) -> dict[str, Any]:
        """See `LLMClient.sampling`."""
        return self.inner.sampling()

    def complete(
        self, system: str, turns: Sequence[Turn], *, max_tokens: int, tools: Sequence[ToolSpec] = ()
    ) -> LLMResponse:
        """Call the inner client; on an overload error wait and call once more."""
        try:
            return self.inner.complete(system, turns, max_tokens=max_tokens, tools=tools)
        except LLMError as exc:
            if not OVERLOAD.search(str(exc)):
                raise
        self.retries += 1
        self.sleep(self.wait_s)
        return self.inner.complete(system, turns, max_tokens=max_tokens, tools=tools)
