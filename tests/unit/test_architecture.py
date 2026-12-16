"""The dependency rule in `arena.layers` holds for every import in `src/arena` (T560)."""

from __future__ import annotations

import ast
from pathlib import Path

from arena.layers import LAYERS, OVERRIDES, layer_of

SRC = Path(__file__).resolve().parents[2] / "src"


def _module_name(path: Path) -> str:
    name = ".".join(path.relative_to(SRC).with_suffix("").parts)
    return name.removesuffix(".__init__")


def _imports(path: Path) -> list[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    found: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            found.append(node.module)
        elif isinstance(node, ast.Import):
            found.extend(alias.name for alias in node.names)
    return [name for name in found if name.startswith("arena.")]


def _modules() -> list[Path]:
    return sorted(p for p in (SRC / "arena").rglob("*.py") if "__pycache__" not in p.parts)


def test_every_package_has_a_layer() -> None:
    missing = [
        _module_name(p)
        for p in _modules()
        if _module_name(p) != "arena" and layer_of(_module_name(p)) is None
    ]
    assert missing == [], f"add these to arena.layers.LAYERS: {missing}"


def test_nothing_imports_upward() -> None:
    upward = []
    for path in _modules():
        module = _module_name(path)
        mine = layer_of(module)
        if mine is None:
            continue
        for target in _imports(path):
            theirs = layer_of(target)
            if theirs is not None and theirs > mine:
                upward.append(f"{module} (layer {mine}) imports {target} (layer {theirs})")
    assert upward == [], "\n".join(upward)


def test_live_code_never_imports_the_lab() -> None:
    lab = LAYERS.index(("lab",))
    offenders = [
        f"{_module_name(p)} -> {t}"
        for p in _modules()
        if (layer_of(_module_name(p)) or 0) < lab
        for t in _imports(p)
        if t.startswith("arena.lab") and t not in OVERRIDES
    ]
    assert offenders == []


def test_the_rule_catches_an_upward_import() -> None:
    assert layer_of("arena.scoring.cv") == 2
    assert layer_of("arena.site.build") == 6
    assert layer_of("arena.lab.results") == 4
    assert layer_of("arena.lab.paid") == 5
    assert layer_of("arena.unknown") is None


def test_build_site_only_orchestrates() -> None:
    """T561: the page values live in `arena.site.pages`; `build_site` stays short."""
    path = SRC / "arena" / "site" / "build.py"
    tree = ast.parse(path.read_text(encoding="utf-8"))
    fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "build_site")
    assert fn.end_lineno is not None
    assert fn.end_lineno - fn.lineno + 1 <= 60
