"""Decision records (T573): every relative link in docs/adr and docs/README.md resolves."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_decision_record_links_resolve() -> None:
    files = [*sorted((ROOT / "docs" / "adr").glob("*.md")), ROOT / "docs" / "README.md"]
    assert len(files) >= 13
    for md in files:
        for target in re.findall(r"\]\(([^)#]+)(?:#[^)]*)?\)", md.read_text(encoding="utf-8")):
            if target.startswith(("http://", "https://")):
                continue
            assert (md.parent / target).resolve().exists(), (md.name, target)
