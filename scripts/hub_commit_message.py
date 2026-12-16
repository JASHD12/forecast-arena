"""Commit message of a dataset upload: the ledger commit and the rows added per table (T580).

Usage: python3 -I scripts/hub_commit_message.py NEW_MANIFEST PUBLISHED_MANIFEST
(the published file may be empty: nothing published yet). Standard library only.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any


def _read(path: Path) -> dict[str, Any] | None:
    text = path.read_text(encoding="utf-8").strip() if path.is_file() else ""
    return json.loads(text) if text else None


def message(new: dict[str, Any], old: dict[str, Any] | None) -> str:
    """First line: ledger commit and day; then one line per table with the rows added."""
    commit = str(new.get("ledger_commit") or "unknown")[:12]
    head = f"Ledger {commit}, sealed to {new.get('last_sealed_day') or 'none'}"
    lines = [head, ""]
    before = (old or {}).get("rows") or {}
    for table, n in sorted(new["rows"].items()):
        lines.append(f"{table}: {n} rows ({n - int(before.get(table, 0)):+d})")
    if old is None:
        lines.append("first copy")
    else:
        lines.append(f"extends ledger {str(old.get('ledger_commit'))[:12]}")
    lines.append(f"policy version {new.get('policy_version')}, code {new.get('code_commit')}")
    return "\n".join(lines)


def main(argv: list[str]) -> int:
    new = _read(Path(argv[1]))
    if new is None:
        print("no new manifest", file=sys.stderr)
        return 1
    print(message(new, _read(Path(argv[2]))))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
