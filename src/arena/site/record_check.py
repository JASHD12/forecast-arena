"""One sealed day of the record for "Try to cheat the record" on the guide (T624).

The browser gets the day's questions, forecasts and batch seal and three day seals as the exact
bytes of the ledger, so that it can recompute the published hashes itself (`site_ts/record.ts`).
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from arena.ledger import Ledger, layout
from arena.ledger.seal import day_seals, sha256_bytes

LATER = 2
FOLDER = "data/record-check"


def sealed_day(ledger: Ledger) -> dict[str, Any] | None:
    """The newest day with questions, forecasts and `LATER` later day seals, or None."""
    seals = day_seals(ledger)
    for i in range(len(seals) - LATER - 1, -1, -1):
        seal = seals[i]
        paths = [
            layout.questions_path(seal.day),
            layout.forecasts_path(seal.day),
            layout.batch_seal_path(seal.day),
        ]
        if all(p in seal.files for p in paths):
            chain = [layout.day_seal_path(s.day) for s in seals[i : i + LATER + 1]]
            return {
                "day": seal.day.isoformat(),
                "sealed_files": len(seal.files),
                "files": dict(
                    zip(paths, ("questions.jsonl", "forecasts.jsonl", "batch.json"), strict=True)
                ),
                "seals": {p: f"seal-{n}.json" for n, p in enumerate(chain)},
                "example": _example(ledger, paths[1], seal.files[paths[1]]),
            }
    return None


def _example(ledger: Ledger, path: str, sealed: str) -> dict[str, str]:
    """The same file with its first probability changed, and what that does to the hash."""
    data = ledger.read_bytes(path)
    found = re.search(rb'"probability":([0-9.eE+-]+)', data)
    if found is None:  # a forecasts file with skips only
        return {}
    old, new = found.group(1), b"0.99"
    changed = data[: found.start(1)] + new + data[found.end(1) :]
    return {
        "path": path,
        "sealed": sealed,
        "old": old.decode(),
        "new": new.decode(),
        "changed": sha256_bytes(changed),
    }


def write(ledger: Ledger, day: dict[str, Any] | None, out: Path) -> None:
    """Copy the files of `sealed_day` into `out`, byte for byte."""
    if day is None:
        return
    folder = out / FOLDER
    folder.mkdir(parents=True)
    for path, name in {**day["files"], **day["seals"]}.items():
        (folder / name).write_bytes(ledger.read_bytes(path))
