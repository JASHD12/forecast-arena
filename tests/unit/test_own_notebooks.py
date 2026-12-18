"""T444: the three llm_own notebooks are current, compile, start in dry mode, import real code."""

import ast
import importlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
NAMES = ("own_midtrain", "own_sft", "own_rl", "own_teacher")


def _cells(name: str) -> list[str]:
    nb = json.loads((ROOT / "notebooks" / "lab" / f"{name}.ipynb").read_text(encoding="utf-8"))
    assert nb["nbformat"] == 4
    return ["".join(c["source"]) for c in nb["cells"] if c["cell_type"] == "code"]


def test_notebooks_are_generated_and_current() -> None:
    done = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "make_own_notebooks.py"), "--check"],
        capture_output=True,
        text=True,
    )
    assert done.returncode == 0, done.stdout


def test_every_code_cell_compiles_and_the_first_two_check_the_environment() -> None:
    for name in NAMES:
        cells = _cells(name)
        for code in cells:
            ast.parse(code)
        assert "DRY = True" in cells[0], name
        assert "is_bf16_supported" in cells[1] and "flash-linear-attention" in cells[1], name


def test_notebooks_import_only_existing_arena_names() -> None:
    for name in NAMES:
        for code in _cells(name):
            for node in ast.walk(ast.parse(code)):
                if isinstance(node, ast.ImportFrom) and (node.module or "").startswith("arena."):
                    mod = importlib.import_module(str(node.module))
                    for alias in node.names:
                        assert hasattr(mod, alias.name), f"{name}: {node.module}.{alias.name}"
