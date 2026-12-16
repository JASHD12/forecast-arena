"""The map of the unit tests by package, in tests/README.md (T574).

    python scripts/test_map.py           # rewrite the generated block
    python scripts/test_map.py --check   # fail if a test file is missing from the map

The unit tests stay in one flat folder (see docs/project/DECISIONS.md, T574). Each test
file is listed under the `arena` package it imports most; files that import none (docs,
workflows, scripts) are listed under "project".
"""

from __future__ import annotations

import ast
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UNIT = ROOT / "tests" / "unit"
README = ROOT / "tests" / "README.md"
# Imported by almost every test for setup; they decide only when nothing else is imported.
SHARED = {"clock", "config", "models", "naming", "layers"}
START, END = "<!-- test-map:start -->", "<!-- test-map:end -->"


def package_of(path: Path) -> str:
    """The `arena` subpackage a test file imports most often, or "project"."""
    counts: Counter[str] = Counter()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        names: list[str] = []
        if isinstance(node, ast.ImportFrom) and node.module:
            names = [node.module]
        elif isinstance(node, ast.Import):
            names = [a.name for a in node.names]
        for name in names:
            parts = name.split(".")
            if parts[0] == "arena" and len(parts) > 1:
                counts[parts[1]] += 1
    if not counts:
        return "project"
    specific = Counter({k: v for k, v in counts.items() if k not in SHARED})
    counts = specific or counts
    best = max(counts.values())
    return min(k for k, v in counts.items() if v == best)


def table() -> str:
    """The generated Markdown block: one line per package with its test files."""
    groups: dict[str, list[str]] = {}
    for path in sorted(UNIT.glob("test_*.py")):
        groups.setdefault(package_of(path), []).append(path.name)
    lines = ["| Package | Files | Test files |", "|---|---|---|"]
    for pkg in sorted(groups, key=lambda k: (k == "project", k)):
        files = groups[pkg]
        label = "project (docs, workflows, scripts)" if pkg == "project" else f"`arena.{pkg}`"
        listed = ", ".join(f"[`{f[5:-3]}`](unit/{f})" for f in files)
        lines.append(f"| {label} | {len(files)} | {listed} |")
    return "\n".join(lines)


def render(text: str) -> str:
    """`text` with the generated block replaced."""
    pat = re.compile(re.escape(START) + r".*?" + re.escape(END), re.S)
    if not pat.search(text):
        raise SystemExit(f"missing {START} ... {END} in tests/README.md")
    return pat.sub(lambda _m: f"{START}\n{table()}\n{END}", text)


def main(argv: list[str]) -> int:
    old = README.read_text(encoding="utf-8")
    new = render(old)
    if "--check" in argv:
        if new != old:
            print("tests/README.md map is stale: run python scripts/test_map.py")
            return 1
        print("test map up to date")
        return 0
    README.write_text(new, encoding="utf-8")
    print("wrote tests/README.md")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
