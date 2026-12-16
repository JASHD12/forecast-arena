"""T585: every size-limit exception is named in pyproject.toml, so the list can only shrink.

Ruff enforces C901 (complexity 12), PLR0913 (8 arguments) and PLR0915 (60 statements).
A function over a limit carries an inline `# noqa: <code>` on its `def` line and an entry
`"<path>:<function>:<code>"` in `[tool.arena].complexity_exceptions`. This test keeps the
two equal: a new noqa without an entry fails, and so does an entry whose noqa is gone.
"""

from __future__ import annotations

import re
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LINTED = ("src", "tests", "scripts", "apps", "orchestration", "examples")
CODES = {"C901", "PLR0913", "PLR0915"}
DEF = re.compile(r"^\s*(?:async\s+)?def\s+(\w+)\(.*#\s*noqa:\s*([A-Z0-9, ]+)")


def _inline() -> set[str]:
    found: set[str] = set()
    for top in LINTED:
        for path in sorted((ROOT / top).rglob("*.py")):
            rel = path.relative_to(ROOT).as_posix()
            for line in path.read_text(encoding="utf-8").splitlines():
                m = DEF.match(line)
                if m:
                    codes = {c.strip() for c in m.group(2).split(",")} & CODES
                    found |= {f"{rel}:{m.group(1)}:{c}" for c in codes}
    return found


def _listed() -> list[str]:
    data = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    return list(data["tool"]["arena"]["complexity_exceptions"])


def test_every_exception_is_listed_and_every_listed_one_exists() -> None:
    listed = _listed()
    assert len(listed) == len(set(listed)), "duplicate entries"
    inline = _inline()
    assert sorted(inline - set(listed)) == [], "new noqa: fix the function instead"
    assert sorted(set(listed) - inline) == [], "fixed: remove the entry from pyproject.toml"


def test_the_list_never_grows_past_its_first_size() -> None:
    # 56 entries when the rules were switched on (2026-12-16). Lower this number as entries go.
    assert len(_listed()) <= 56
