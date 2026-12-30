"""Typed values of the three pages a reviewer opens first (T586).

Each page builder returns a `TypedDict` instead of a loose `dict[str, Any]`, so mypy
checks the keys the templates read and the type of every value the builder computes.
Rows that come straight from the ledger views keep their `dict[str, Any]` shape.
"""

from __future__ import annotations

from datetime import date
from typing import Any, TypedDict

from markupsafe import Markup

from arena.scoring.boards import Board
from arena.scoring.core import Counts
from arena.site.verdict import Verdict


class HomeData(TypedDict):
    """`index.html`."""

    verdict: Verdict | None
    race: dict[str, Any]
    race_scope: str
    featured: dict[str, Any] | None
    demos: list[dict[str, Any]]
    min_days: int
    min_common: int
    topics: list[dict[str, Any]]
    forecast_count: int
    ml_live: bool
    backtest: dict[str, Any] | None
    agent_card: dict[str, Any] | None
    days_live: int
    counts: Counts
    verify_ok: bool
    verify_summary: str
    latest_batch: date | None
    next_batch: dict[str, Any] | None
    no_batch_today: bool
    latest: list[dict[str, Any]]
    awaiting_forecasts: bool
    cards: list[dict[str, Any]]
    card_forecasters: tuple[str, ...]
    outcomes: dict[str, Any]
    forecasters: list[str]
    previous_batch: date | None
    previous: list[dict[str, Any]]
    headline: Board
    rehearsal_board: Board
    official_days: int


class LeaderboardData(TypedDict):
    """`leaderboard.html`."""

    verdict: Verdict | None
    headline: list[Board]
    rehearsal: list[Board]
    official_days: int
    too_early: str
    min_days: int
    min_common: int
    readout_from: str | None
    heat: dict[str, Any]
    h2h: dict[str, Any]
    matrix_scope: str
    min_n: int
    experimental: list[dict[str, Any]]


class AboutCounts(TypedDict):
    """The record's size, as shown on the About page."""

    questions: int
    forecasts: int
    forecasters: int
    days: int


class AboutData(TypedDict):
    """`recruiters.html` (the About-me page)."""

    personal: Markup | None
    value: dict[str, Any] | None
    mirror: list[dict[str, Any]]
    facts: dict[str, str]
    experience: dict[str, Any] | None
    default_role: str
    authorship: dict[str, Any] | None
    audit: dict[str, Any] | None
    role_cards: list[dict[str, Any]]
    hero: dict[str, str] | None
    backtest: dict[str, Any] | None
    json_change: dict[str, str] | None
    tiles: list[dict[str, str]]
    verdict: Verdict | None
    system: Markup
    role_pages: tuple[tuple[str, str, str], ...]
    k: AboutCounts
