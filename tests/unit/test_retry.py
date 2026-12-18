"""T484: one retry on 429 or 529, nothing else."""

from collections.abc import Sequence
from typing import Any

import pytest

from arena.llm.client import FakeLLM, LLMError, LLMResponse, ToolSpec, Turn, UserText
from arena.llm.retry import RetryOnceLLM
from arena.llm.spend import SpendController, SpendLLM


class Flaky:
    """Fails with the given messages in order, then answers through a FakeLLM."""

    provider = "fake"
    model = "fake-model-1"

    def __init__(self, errors: list[str]) -> None:
        self.errors = list(errors)
        self.calls = 0
        self.ok = FakeLLM(['{"probability": 0.5}'])

    def sampling(self) -> dict[str, Any]:
        return {}

    def complete(
        self, system: str, turns: Sequence[Turn], *, max_tokens: int, tools: Sequence[ToolSpec] = ()
    ) -> LLMResponse:
        self.calls += 1
        if self.errors:
            raise LLMError(self.errors.pop(0))
        return self.ok.complete(system, turns, max_tokens=max_tokens, tools=tools)


def _call(client: Any) -> LLMResponse:
    return client.complete("s", [UserText("q")], max_tokens=50)


def test_overload_is_retried_once_after_the_wait() -> None:
    waits: list[float] = []
    inner = Flaky(["anthropic HTTP 529: overloaded"])
    client = RetryOnceLLM(inner, wait_s=2.0, sleep=waits.append)
    assert _call(client).text
    assert inner.calls == 2 and client.retries == 1 and waits == [2.0]


def test_a_second_overload_and_other_errors_are_raised() -> None:
    inner = Flaky(["anthropic HTTP 429: slow down", "anthropic HTTP 429: slow down"])
    with pytest.raises(LLMError):
        _call(RetryOnceLLM(inner, sleep=lambda _s: None))
    assert inner.calls == 2
    other = Flaky(["anthropic HTTP 400: bad request"])
    with pytest.raises(LLMError):
        _call(RetryOnceLLM(other, sleep=lambda _s: None))
    assert other.calls == 1


def test_the_spend_reservation_covers_both_attempts() -> None:
    inner = Flaky([])
    ctl = SpendController(cap_usd=1.0, price=lambda _p, _m: (1.0, 1.0))
    one = SpendLLM(RetryOnceLLM(inner), ctl, attempts=1)
    two = SpendLLM(RetryOnceLLM(inner), ctl, attempts=2)
    w1, _ = ctl.reserve("fake", "fake-model-1", 100, 50, 1)
    w2, _ = ctl.reserve("fake", "fake-model-1", 100, 50, 2)
    assert w2 == pytest.approx(2 * w1)
    assert one.attempts == 1 and two.attempts == 2
