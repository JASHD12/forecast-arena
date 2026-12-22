"""T630: the whole package is type-checked strictly, and every exception says why."""

from __future__ import annotations

import re
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EXPLAINED = re.compile(r"# type: ignore\[[a-z-]+\]  # (?!noqa)\w")


def test_mypy_is_strict_for_the_whole_package() -> None:
    cfg = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["tool"]["mypy"]
    strict = [
        "disallow_any_generics",
        "disallow_subclassing_any",
        "disallow_untyped_calls",
        "disallow_untyped_defs",
        "disallow_incomplete_defs",
        "disallow_untyped_decorators",
        "check_untyped_defs",
        "warn_return_any",
        "warn_unused_ignores",
        "warn_redundant_casts",
        "no_implicit_reexport",
        "strict_equality",
        "extra_checks",
    ]
    assert [f for f in strict if cfg.get(f) is not True] == []
    assert "overrides" not in cfg  # no module is let off


def test_every_ignore_names_its_code_and_its_reason() -> None:
    bare = [
        f"{path.relative_to(ROOT)}:{n}"
        for path in sorted((ROOT / "src" / "arena").rglob("*.py"))
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
        if "type: ignore" in line and not EXPLAINED.search(line)
    ]
    assert bare == []
