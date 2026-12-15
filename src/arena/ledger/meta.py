"""Ledger metadata readers (T560: moved from `site/shaping.py`, used by scoring and the site)."""

from __future__ import annotations

import json

from arena.ledger import layout
from arena.ledger.store import Ledger


def official_start(ledger: Ledger) -> str | None:
    """The official start date if `meta/official_start.json` exists."""
    if not ledger.exists(layout.OFFICIAL_START_PATH):
        return None
    data = json.loads(ledger.read_bytes(layout.OFFICIAL_START_PATH))
    value = data.get("official_start")
    return str(value) if value else None
