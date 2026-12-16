"""Engineering numbers of the code base, measured from the files (T571, I5).

    python scripts/quality_report.py           # write docs/data/quality.json
    python scripts/quality_report.py --check   # fail if the file is stale

Everything is measured statically (no test run): lines, test functions, uses of `Any`,
function lengths, the lint rule families and the strict-typed packages from
`pyproject.toml`. Coverage and the passing-test count come from the CI-checked badges in
`docs/badges/`. The README block "Engineering in numbers" and the software engineer role
page read this file.

The check is exact for the lists (rule families, strict packages) and allows a drift of
5% on the counts, so an ordinary commit does not have to regenerate the file; a larger
change (or any change that would make a count overstate by more than 5%) does.
"""

from __future__ import annotations

import ast
import json
import sys
import tomllib
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "data" / "quality.json"
TOLERANCE = 0.05
LONG = 60


def _py(top: str) -> list[Path]:
    return sorted(p for p in (ROOT / top).rglob("*.py") if "__pycache__" not in p.parts)


def _lines(paths: list[Path]) -> int:
    return sum(len(p.read_text(encoding="utf-8").splitlines()) for p in paths)


def _functions(paths: list[Path]) -> list[tuple[int, str]]:
    """(length in lines, "path:name") of every function and method."""
    out: list[tuple[int, str]] = []
    for p in paths:
        tree = ast.parse(p.read_text(encoding="utf-8"))
        rel = p.relative_to(ROOT).as_posix()
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
                end = node.end_lineno or node.lineno
                out.append((end - node.lineno + 1, f"{rel}:{node.name}"))
    return out


def _any_uses(paths: list[Path]) -> int:
    n = 0
    for p in paths:
        for node in ast.walk(ast.parse(p.read_text(encoding="utf-8"))):
            if (isinstance(node, ast.Name) and node.id == "Any") or (
                isinstance(node, ast.Attribute) and node.attr == "Any"
            ):
                n += 1
    return n


def _families(codes: list[str]) -> list[str]:
    """Rule families of the selected ruff codes: `PLR0913` -> `PLR`, `C901` -> `C90`.

    A short selector such as `C4` or `T20` already names a family and is kept as it is.
    """
    fams = set()
    for c in codes:
        head = c.rstrip("0123456789")
        if len(c) - len(head) < 3:
            fams.add(c)
        else:
            fams.add("C90" if head == "C" else head)
    return sorted(fams)


def measure() -> dict[str, Any]:
    """Every number of the report, measured now."""
    cfg = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    src, tests = _py("src/arena"), _py("tests")
    funcs = _functions(src)
    longest = max(funcs)
    test_funcs = sum(
        1 for _, name in _functions(tests) if name.rsplit(":", 1)[1].startswith("test_")
    )
    strict = next(
        (
            o["module"]
            for o in cfg["tool"]["mypy"].get("overrides", [])
            if o.get("disallow_any_generics")
        ),
        [],
    )
    badge = {
        k: json.loads((ROOT / "docs" / "badges" / f"{k}.json").read_text())["message"]
        for k in ("tests", "coverage")
    }
    return {
        "source_files": len(src),
        "source_lines": _lines(src),
        "test_files": len(tests),
        "test_lines": _lines(tests),
        "test_functions": test_funcs,
        "tests_badge": badge["tests"],
        "coverage_badge": badge["coverage"],
        "any_uses": _any_uses(src),
        "functions": len(funcs),
        "functions_over_60_lines": sum(1 for n, _ in funcs if n > LONG),
        "longest_function": {"name": longest[1], "lines": longest[0]},
        "size_exceptions": len(cfg["tool"]["arena"]["complexity_exceptions"]),
        "ruff_families": _families(cfg["tool"]["ruff"]["lint"]["select"]),
        "mypy_strict_modules": sorted(strict),
        "workflows": len(list((ROOT / ".github" / "workflows").glob("*.yml"))),
    }


def stale(old: dict[str, Any], new: dict[str, Any]) -> list[str]:
    """Fields of `old` that no longer describe the code (counts within 5% are fine)."""
    bad = []
    for key, value in new.items():
        was = old.get(key)
        if isinstance(value, int) and isinstance(was, int):
            if abs(was - value) > TOLERANCE * max(value, 1):
                bad.append(f"{key}: file {was}, measured {value}")
        elif isinstance(value, dict) and isinstance(was, dict):
            if was.get("lines") != value.get("lines"):
                bad.append(f"{key}: file {was}, measured {value}")
        elif was != value:
            bad.append(f"{key}: file {was!r}, measured {value!r}")
    return bad


def main(argv: list[str]) -> int:
    new = measure()
    if "--check" in argv:
        if not OUT.is_file():
            print(f"missing {OUT.relative_to(ROOT)}; run scripts/quality_report.py")
            return 1
        bad = stale(json.loads(OUT.read_text(encoding="utf-8")), new)
        for line in bad:
            print("stale:", line)
        if bad:
            print("run: python scripts/quality_report.py")
        return 1 if bad else 0
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(new, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(f"wrote {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
