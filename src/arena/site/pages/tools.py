"""Pages to try things: the game, open data and SQL, the JSON API, Ask, the euro value (T576)."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from arena.analytics.sql import (
    COLUMN_DOCS,
    column_types,
    export_parquet,
    export_sqlite,
    run_dbt_marts,
    run_queries,
)
from arena.analytics.sql import connect as sql_connect
from arena.hub.links import mcp_url
from arena.naming import FORECASTER_NAMES
from arena.ops.jobs import LOCK as LOCK_TIME
from arena.scoring.boards import COMMON_GROUP
from arena.site.api import ENDPOINTS
from arena.site.game import live_deck, practice_deck
from arena.site.pages.context import Pages, SiteContext
from arena.site.rounds import RULE as ROUND_RULE
from arena.site.rounds import rounds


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


def _game_payload(ctx: SiteContext) -> str:
    return json.dumps({**_game(ctx), "names": FORECASTER_NAMES}, sort_keys=True)


def _rounds(ctx: SiteContext) -> dict[date, dict[str, Any]]:
    return ctx.memo("rounds", lambda: rounds(ctx.ledger, ctx.rec))


def _play(ctx: SiteContext) -> dict[str, Any]:
    """The values of `play.html`; the page loads one round at a time from `data/play/`."""
    every = list(_rounds(ctx).values())
    states = [[q["state"] for q in r["questions"]] for r in every]
    return {
        "days": [
            {"day": r["day"], "open": s.count("open")} for r, s in zip(every, states, strict=True)
        ],
        "names": {f: FORECASTER_NAMES[f] for f in COMMON_GROUP},
        "static": next(
            (r for r, s in zip(every, states, strict=True) if "open" not in s and "resolved" in s),
            None,
        ),
        "lock_utc": LOCK_TIME.strftime("%H:%M"),
        "rule": ROUND_RULE,
    }


def pages(ctx: SiteContext, tmp: Path) -> Pages:
    """`play.html`, `data.html` (writes the data files into `tmp`), `api.html`, `ask.html`,
    and `value.html` when its result exists."""
    con = sql_connect(ctx.rec)
    ns = ctx.settings.hf_namespace
    ask_origin = https_origin(ctx.settings.ask_api_url)
    out: Pages = {
        "api.html": ("JSON API", {"endpoints": ENDPOINTS, "mcp_url": mcp_url(ns) if ns else None}),
        "play.html": ("Can you beat the AI?", _play(ctx)),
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
    """The rounds of the game, the full game deck and the euro-value data files."""
    (tmp / "data" / "play").mkdir()
    for day, one in _rounds(ctx).items():
        (tmp / "data" / "play" / f"{day}.json").write_text(
            json.dumps(one, sort_keys=True) + "\n", encoding="utf-8"
        )
    (tmp / "data" / "game.json").write_text(_game_payload(ctx) + "\n", encoding="utf-8")
    value = ctx.value_page
    if value is None:
        return
    (tmp / "data" / "decision-value-r1-days.json").write_bytes(value["days_source"].read_bytes())
    for name, src in ((value.get("tsfm") or {}).get("files") or {}).items():
        (tmp / "data" / name).write_bytes(src.read_bytes())
