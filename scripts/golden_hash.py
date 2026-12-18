#!/usr/bin/env python3
"""Hash the ledger and the site written by the offline end-to-end run (T569).

A refactor that claims "no behaviour change" must leave both hashes equal. The run is the
same as `scripts/build_e2e_site.py`, but the site URL is a constant, so the hash does not
depend on the output folder.

Usage: python scripts/golden_hash.py [--json]
"""

from __future__ import annotations

import hashlib
import json
import shutil
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tests" / "unit"), str(ROOT / "tests" / "e2e")]

from test_e2e import run_schedule  # noqa: E402

from arena.clock import FixedClock  # noqa: E402
from arena.site.build import build_site  # noqa: E402

SITE_URL = "https://example.invalid/forecast-arena/"

#: Files left out of the site hash, with the reason. Keep this empty unless a file is
#: proved to differ between two runs of unchanged code.
SKIP: dict[str, str] = {}


def tree_hash(root: Path, skip: dict[str, str] | None = None) -> str:
    """SHA-256 over every file below `root`: sorted relative path, then its bytes."""
    h = hashlib.sha256()
    for p in sorted(x for x in root.rglob("*") if x.is_file()):
        rel = p.relative_to(root).as_posix()
        if skip and rel in skip:
            continue
        h.update(rel.encode() + b"\0")
        h.update(p.read_bytes())
        h.update(b"\0")
    return h.hexdigest()


def _pin_code_sha() -> None:
    """Run manifests record the checked-out commit (`code_sha`), and the hash chain covers
    the manifests, so every commit would change the ledger. Pin it for this run only."""
    from arena.forecasters import registry
    from arena.ledger import manifest

    def pinned(repo_dir: Path | None = None) -> str:
        return "golden"

    manifest.code_sha = pinned  # type: ignore[assignment]
    registry.code_sha = pinned  # type: ignore[attr-defined]


def golden(keep: Path | None = None) -> dict[str, str]:
    """Run the offline schedule, build the site, return the two hashes.

    With `keep`, the built site is copied there so two builds can be diffed.
    """
    _pin_code_sha()
    with tempfile.TemporaryDirectory() as tmp:
        led = run_schedule(Path(tmp) / "ledger")
        out = Path(tmp) / "site"
        build_site(
            led,
            out,
            FixedClock(datetime(2026, 10, 27, tzinfo=UTC)),
            site_url=SITE_URL,
            evals_dir=ROOT / "evals/results",
            golden_path=ROOT / "evals/golden/power-2026-10.jsonl",
            models_dir=ROOT / "docs/models",
            marts_dir=ROOT / "analytics/dbt/models/marts",
        )
        if keep is not None:
            shutil.copytree(out, keep, dirs_exist_ok=True)
        return {"ledger": tree_hash(Path(tmp) / "ledger"), "site": tree_hash(out, SKIP)}


def main() -> int:
    keep = Path(sys.argv[sys.argv.index("--out") + 1]) if "--out" in sys.argv else None
    res = golden(keep)
    if "--json" in sys.argv:
        print(json.dumps(res))
    else:
        print(f"ledger {res['ledger']}\nsite   {res['site']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
