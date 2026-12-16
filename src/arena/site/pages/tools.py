"""Pages to try things: the game, open data and SQL, the JSON API, Ask, the euro value (T576)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from markupsafe import Markup

from arena.analytics.sql import (
    COLUMN_DOCS,
    column_types,
    export_parquet,
    export_sqlite,
    run_dbt_marts,
    run_queries,
)
from arena.analytics.sql import connect as sql_connect
from arena.naming import FORECASTER_NAMES
from arena.site.api import ENDPOINTS
from arena.site.game import live_deck, practice_deck
from arena.site.ops_status import players_state
from arena.site.pages.context import Pages, SiteContext


def https_origin(url: str | None) -> str | None:
    """`https://host` of an endpoint URL, or None when it is empty or not HTTPS (fail closed)."""
    if not url:
        return None
    u = urlparse(url)
    return f"https://{u.netloc}" if u.scheme == "https" and u.netloc else None


def _game(ctx: SiteContext) -> dict[str, list[dict[str, Any]]]:
    return ctx.memo(
        "game",
        lambda: {"live": live_deck(ctx.rec), "practice": practice_deck(ctx.settings.golden_path)},
    )


#: The play page carries the newest answered questions only, so that it stays under the page
#: weight budget (T582); `data/game.json` keeps every one.
PLAY_PAGE_ITEMS = 300


def _game_payload(ctx: SiteContext, newest: int | None = None) -> str:
    game = _game(ctx)
    if newest is not None:
        game = {**game, "live": newest_first(ctx, game["live"])[:newest]}
    return json.dumps({**game, "names": FORECASTER_NAMES}, sort_keys=True)


def newest_first(ctx: SiteContext, live: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Answered questions, latest target day first (ties by id, so the order is fixed)."""
    target = {g["id"]: ctx.rec.questions[g["id"]].target_date for g in live}
    by_id = sorted(live, key=lambda g: g["id"])
    return sorted(by_id, key=lambda g: target[g["id"]], reverse=True)


def pages(ctx: SiteContext, tmp: Path) -> Pages:
    """`play.html`, `data.html` (writes the data files into `tmp`), `api.html`, `ask.html`,
    and `value.html` when its result exists."""
    game = _game(ctx)
    live = newest_first(ctx, game["live"])[:PLAY_PAGE_ITEMS]
    payload = _game_payload(ctx, PLAY_PAGE_ITEMS)
    con = sql_connect(ctx.rec)
    ask_origin = https_origin(ctx.settings.ask_api_url)
    out: Pages = {
        "api.html": ("JSON API", {"endpoints": ENDPOINTS}),
        "play.html": (
            "Can you beat the AI?",
            {
                "players": players_state(ctx.ledger, ctx.clock.now().date()),
                "live": live,
                "live_n": len(live),
                "live_all": len(game["live"]),
                "practice_n": len(game["practice"]),
                # A JSON data block is never executed; "</" is escaped so it cannot end it.
                "game_json": Markup(payload.replace("</", "<\\/")),  # noqa: S704
            },
        ),
        "data.html": (
            "Open data & SQL",
            {
                "files": export_parquet(con, tmp / "data"),
                "sqlite_bytes": export_sqlite(con, tmp / "data" / "record.sqlite"),
                "results": run_queries(con),
                "dictionary": COLUMN_DOCS,
                "types": column_types(),
                "marts": run_dbt_marts(con, ctx.settings.marts_dir),
            },
        ),
        "ask.html": (
            "Ask the Arena",
            {
                "ask_api_url": ctx.settings.ask_api_url if ask_origin else None,
                "ask_api_origin": ask_origin,
            },
        ),
    }
    if ctx.value_page is not None:
        out["value.html"] = ("What a forecast is worth in euros", {"value": ctx.value_page})
    return out


def write(ctx: SiteContext, tmp: Path) -> None:
    """The game deck and the euro-value data files."""
    (tmp / "data" / "game.json").write_text(_game_payload(ctx) + "\n", encoding="utf-8")
    value = ctx.value_page
    if value is None:
        return
    (tmp / "data" / "decision-value-r1-days.json").write_bytes(value["days_source"].read_bytes())
    for name, src in ((value.get("tsfm") or {}).get("files") or {}).items():
        (tmp / "data" / name).write_bytes(src.read_bytes())
