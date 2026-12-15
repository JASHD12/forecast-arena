"""Dated list prices for LLM cost estimates (moved from `site/llm_obs.py`, T560).

The cost shown anywhere in the project is tokens times these prices: an estimate, not an
invoice. Library code (`llm/spend.py`, `evals/run.py`, the lab) and the site read them here,
so no core module imports the site.
"""

from __future__ import annotations

#: model id prefix -> (input USD per 1M tokens, output USD per 1M tokens), for prompts up
#: to 100K tokens (ours are far smaller). Source and date are shown with every figure.
PRICES: dict[str, tuple[float, float]] = {
    "claude-haiku-5-5": (0.10, 0.50),
    "claude-sonnet-5-5": (2.00, 10.00),  # second judge model (T328); docs/SOURCES.md
    # Amazon Ergo-1.0 on Bedrock, on-demand (Bedrock model card, read 2026-12-03; docs/SOURCES.md).
    # Cache reads cost 0.03 of the input price there; the shared 0.1 multiplier over-counts (safe).
    "global.amazon.ergo-1.0": (1.00, 3.00),
    "us.amazon.ergo-1.0": (1.10, 3.30),
    # Claude Haiku 5.5 on Bedrock through the EU geo profile (T465b). ASSUMPTION: the Anthropic
    # list price; a geo profile can carry a surcharge and the Bedrock price page was not read, so
    # the cost shown is a lower bound until the AWS bill is compared (docs/SOURCES.md).
    "eu.anthropic.claude-haiku-5-5": (0.10, 0.50),
}
PRICE_SOURCE = "Anthropic list prices for Claude Haiku 5.5 as of 2026-11-03 (docs/SOURCES.md)"
#: T190: prompt-cache reads and 5-minute cache writes, as multiples of the input price
#: (Claude Haiku 5.5; docs/SOURCES.md).
CACHE_READ_MULT, CACHE_WRITE_MULT = 0.1, 1.25
FREE_PROVIDERS = frozenset({"llama_cpp"})


def price_for(provider: str, model: str) -> tuple[float, float] | None:
    """(input, output) USD per 1M tokens, (0, 0) for local models, None if unknown."""
    if provider in FREE_PROVIDERS:
        return (0.0, 0.0)
    for prefix, p in PRICES.items():
        if model.startswith(prefix):
            return p
    return None
