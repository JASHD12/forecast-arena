# ruff: noqa: E501
"""USD spending controller for one run (T504; idea from the OpenAI Cookbook "per-run spending controller").

`arena.llm.budget` caps tokens and requests per UTC day. This adds a **dollar** cap for one run: before each
request the worst-case cost is reserved (input estimate at the dearer of the plain and cache-write price, plus the
full output cap, times the attempts the client may make), the call runs only if spent + reserved + worst case stays
under the cap, and afterwards the reservation is replaced by the cost of the usage the provider reported. A call whose
usage is unknown stays charged at its worst case (conservative, never zero). A model with no price row is refused, never
guessed (I6); a local model is free. It is used only where a cap is given (evaluation runs, the improvement loop), so
live forecasting and every existing result are unchanged.
"""

from __future__ import annotations

import threading
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import Any

from arena.llm.budget import BudgetExhausted, estimate_input_tokens
from arena.llm.client import LLMClient, LLMError, LLMResponse, ToolSpec, Turn, Usage
from arena.llm.pricing import CACHE_READ_MULT, CACHE_WRITE_MULT, price_for

PriceFn = Callable[[str, str], "tuple[float, float] | None"]


class SpendCapReached(BudgetExhausted):
    """The next call could take the run over its USD cap (recorded as a `budget_exhausted` skip)."""


class UnknownPrice(BudgetExhausted):
    """The model has no price row, so its cost cannot be bounded and the call is refused."""


def cost_usd(usage: Usage, price: tuple[float, float]) -> float:
    """Cost of reported usage: cache reads and writes at their multiples of the input price."""
    billed_in = (
        usage.input_tokens
        + CACHE_READ_MULT * usage.cache_read_tokens
        + CACHE_WRITE_MULT * usage.cache_write_tokens
    )
    return (billed_in * price[0] + usage.output_tokens * price[1]) / 1e6


@dataclass
class SpendController:
    """Reserve, then settle. Shared by every client of a run; thread-safe."""

    cap_usd: float
    price: PriceFn = price_for
    spent: float = 0.0
    reserved: float = 0.0
    refusals: int = 0
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def reserve(
        self,
        provider: str,
        model: str,
        input_tokens: int,
        max_tokens: int,
        attempts: int = 1,
        fees_usd: float = 0.0,
    ) -> tuple[float, tuple[float, float]]:
        """Reserve the worst case; returns (amount, price). Raises `UnknownPrice` or `SpendCapReached`.

        `fees_usd` is the most one attempt can cost besides tokens (web searches)."""
        price = self.price(provider, model)
        if price is None:
            self.refusals += 1
            raise UnknownPrice(
                f"no price row for {provider}/{model}: the call is refused, never guessed"
            )
        in_price = price[0] * max(1.0, CACHE_WRITE_MULT)
        worst = attempts * ((input_tokens * in_price + max_tokens * price[1]) / 1e6 + fees_usd)
        with self._lock:
            if self.spent + self.reserved + worst > self.cap_usd + 1e-12:
                self.refusals += 1
                raise SpendCapReached(
                    f"USD cap {self.cap_usd:.4f} would be exceeded (spent {self.spent:.4f}, "
                    f"reserved {self.reserved:.4f}, next call up to {worst:.4f})"
                )
            self.reserved += worst
        return worst, price

    def settle(self, reservation: float, actual: float | None) -> None:
        """Replace the reservation with the actual cost; `None` (usage unknown) keeps the worst case charged."""
        with self._lock:
            self.reserved = max(0.0, self.reserved - reservation)
            self.spent += reservation if actual is None else actual


class SpendLLM:
    """An `LLMClient` that refuses calls the USD cap cannot cover. Wrap it outside the token guard."""

    def __init__(
        self,
        inner: LLMClient,
        spend: SpendController,
        *,
        out_cap: int | None = None,
        attempts: int = 1,
    ) -> None:
        self.inner = inner
        self.spend = spend
        self.out_cap = out_cap
        self.attempts = attempts
        self.provider = inner.provider
        self.model = inner.model

    def sampling(self) -> dict[str, Any]:
        """See `LLMClient.sampling`."""
        return self.inner.sampling()

    def complete(
        self, system: str, turns: Sequence[Turn], *, max_tokens: int, tools: Sequence[ToolSpec] = ()
    ) -> LLMResponse:
        """Reserve, call, settle (a failed call is charged what the provider reported, else its worst case)."""
        out = min(max_tokens, self.out_cap) if self.out_cap else max_tokens
        reservation, price = self.spend.reserve(
            self.provider,
            self.model,
            estimate_input_tokens(system, turns, tools),
            out,
            self.attempts,
        )
        try:
            resp = self.inner.complete(system, turns, max_tokens=max_tokens, tools=tools)
        except Exception as exc:
            known = exc.usage if isinstance(exc, LLMError) else None
            self.spend.settle(reservation, None if known is None else cost_usd(known, price))
            raise
        self.spend.settle(reservation, cost_usd(resp.usage, price))
        return resp
