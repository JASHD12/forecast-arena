"""The dependency rule (T575): which package may import which.

Packages sit in layers, lowest first. A module may import from its own layer and from any
lower layer, never from a higher one. `tests/unit/test_architecture.py` reads every import
in `src/arena` with `ast` and fails on an upward one. `docs/DESIGN.md` shows this table.

The rule keeps the core (ledger, scoring, domains) free of the website and keeps the live
forecasters free of the lab, so a lab experiment can never change a live forecast by import.
"""

from __future__ import annotations

LAYERS: tuple[tuple[str, ...], ...] = (
    # 0: data types and leaf helpers with no arena imports of their own
    ("models", "clock", "config", "cloud", "nlp", "decision", "layers"),
    # 1: storage and raw data
    ("ledger", "sources", "calendar_de"),
    # 2: scoring and the as-of question domains
    ("scoring", "domains"),
    # 3: everything that produces a live forecast
    ("llm", "forecasters", "agent", "memory", "vision", "a2a", "naming"),
    # 4: offline analysis, the scheduled jobs and entries to outside benchmarks
    ("evals", "backtest", "analytics", "ops", "external"),
    # 5: experiments
    ("lab",),
    # 6: entry points, the website and the Hugging Face copy (it reuses the site's tables and
    # the MCP server's read-only SQL check)
    ("site", "api", "cli", "mcp_server", "hub"),
)

# Modules that sit in another layer than their package, with the reason.
OVERRIDES: dict[str, int] = {
    # Pure result schema (pydantic only); backtests write lab result cards with it.
    "arena.lab.results": 4,
    # The A2A oracle serves the site's data to other agents: an entry point.
    "arena.a2a.oracle": 6,
}


def layer_of(module: str) -> int | None:
    """The layer of a dotted `arena.*` module name, or None for an unknown package."""
    parts = module.split(".")
    for i in range(len(parts), 1, -1):
        name = ".".join(parts[:i])
        if name in OVERRIDES:
            return OVERRIDES[name]
    if len(parts) < 2:
        return None
    for index, packages in enumerate(LAYERS):
        if parts[1] in packages:
            return index
    return None
