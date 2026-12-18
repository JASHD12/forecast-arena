"""USD spending controller (T504): reserve the worst case, settle to usage, refuse at the cap."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from arena.clock import FixedClock
from arena.llm.budget import BudgetExhausted
from arena.llm.client import FakeLLM, LLMError, Usage
from arena.llm.spend import SpendCapReached, SpendController, SpendLLM, UnknownPrice, cost_usd

PRICE = {"m": (1.0, 2.0)}  # USD per 1M tokens (input, output)


def _price(provider: str, model: str) -> tuple[float, float] | None:
    return (0.0, 0.0) if provider == "llama_cpp" else PRICE.get(model)


def _client(reply: str = "ok", usage: tuple[int, int] = (100, 20), model: str = "m") -> FakeLLM:
    return FakeLLM(replies=[reply] * 50, model=model, tokens_per_call=usage)


def test_cost_counts_cache_reads_and_writes_at_their_multiples() -> None:
    u = Usage(
        requests=1,
        input_tokens=1_000_000,
        output_tokens=1_000_000,
        cache_read_tokens=1_000_000,
        cache_write_tokens=1_000_000,
    )
    assert cost_usd(u, (1.0, 2.0)) == pytest.approx(1.0 + 2.0 + 0.1 + 1.25)


def test_reserve_then_settle_moves_money_from_reserved_to_spent() -> None:
    s = SpendController(1.0, price=_price)
    amount, price = s.reserve("fake", "m", 1000, 500)
    assert price == (1.0, 2.0)
    assert amount == pytest.approx(
        (1000 * 1.25 + 500 * 2.0) / 1e6
    )  # input at the dearer cache-write price
    assert s.reserved == pytest.approx(amount) and s.spent == 0.0
    s.settle(amount, 0.0001)
    assert s.reserved == 0.0 and s.spent == pytest.approx(0.0001)


def test_unknown_usage_stays_charged_at_the_worst_case() -> None:
    s = SpendController(1.0, price=_price)
    amount, _ = s.reserve("fake", "m", 1000, 500)
    s.settle(amount, None)
    assert s.spent == pytest.approx(amount) and s.reserved == 0.0


def test_a_call_that_would_pass_the_cap_is_refused_before_it_is_made() -> None:
    inner = _client()
    s = SpendController(0.001, price=_price)
    llm = SpendLLM(inner, s)
    with pytest.raises(SpendCapReached):
        llm.complete("x" * 3000, [], max_tokens=2000)  # worst case about US$0.005
    assert inner.calls == []  # never reached the provider
    assert s.refusals == 1


def test_calls_run_until_the_cap_then_stop_and_spent_never_exceeds_it() -> None:
    inner = _client(usage=(1000, 200))
    s = SpendController(0.01, price=_price)
    llm = SpendLLM(inner, s, out_cap=300)
    done = 0
    with pytest.raises(BudgetExhausted):  # noqa: PT012
        for _ in range(100):
            llm.complete("hello", [], max_tokens=1000)
            done += 1
    assert 0 < done < 100
    assert s.spent <= 0.01 and s.reserved == 0.0
    assert s.spent == pytest.approx(done * (1000 * 1.0 + 200 * 2.0) / 1e6)


def test_an_unknown_model_is_refused_never_guessed() -> None:
    s = SpendController(10.0, price=_price)
    llm = SpendLLM(_client(model="mystery-1"), s)
    with pytest.raises(UnknownPrice):
        llm.complete("hi", [], max_tokens=10)
    assert s.spent == 0.0


def test_a_local_model_is_free() -> None:
    inner = _client()
    inner.provider = "llama_cpp"
    s = SpendController(0.0, price=_price)
    SpendLLM(inner, s).complete("hi", [], max_tokens=10)
    assert s.spent == 0.0


def test_a_failed_call_is_charged_what_the_provider_reported_else_the_worst_case() -> None:
    s = SpendController(1.0, price=_price)
    err = LLMError("boom", usage=Usage(requests=1, input_tokens=10, output_tokens=0))
    llm = SpendLLM(FakeLLM(replies=[err], model="m"), s)
    with pytest.raises(LLMError):
        llm.complete("hi", [], max_tokens=100)
    assert s.spent == pytest.approx(10 * 1.0 / 1e6)
    llm2 = SpendLLM(FakeLLM(replies=[RuntimeError("no usage")], model="m"), s)
    before = s.spent
    with pytest.raises(RuntimeError):
        llm2.complete("hi", [], max_tokens=100)
    assert s.spent > before and s.reserved == 0.0


def test_attempts_multiply_the_reservation() -> None:
    s = SpendController(1.0, price=_price)
    one, _ = s.reserve("fake", "m", 100, 100, attempts=1)
    s.settle(one, 0.0)
    three, _ = s.reserve("fake", "m", 100, 100, attempts=3)
    assert three == pytest.approx(3 * one)


def test_eval_run_is_unchanged_without_a_cap_and_stops_cleanly_with_one() -> None:
    from pathlib import Path

    from arena.evals.golden import load
    from arena.evals.run import EvalCaps, run, sample

    items, sha = load(Path("evals/golden/power-2026-10.jsonl"))
    items = sample(items, 4)
    clock = FixedClock(datetime(2026, 12, 5, 12, tzinfo=UTC))
    answer = '{"probability": 0.7, "rationale": "r", "key_factors": []}'

    def go(spend: SpendController | None) -> dict:
        return run(
            items,
            {"llm_context": FakeLLM(replies=lambda s, t, tools: answer, model="m")},
            clock,
            golden="g",
            golden_sha256=sha,
            caps=EvalCaps(max_requests=100, max_tokens=100000),
            spend=spend,
        )

    plain, unlimited = go(None), go(SpendController(1e9, price=_price))
    assert plain["rows"] == unlimited["rows"]  # no output change when the cap is not reached
    capped = go(SpendController(1e-9, price=_price))
    assert {r["skip"] for r in capped["rows"]} == {
        "budget_exhausted"
    }  # recorded, never a silent 0.5
    assert all(r["probability"] is None for r in capped["rows"])
