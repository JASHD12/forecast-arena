"""T584: the whole `arena` command tree (every command and group, every parameter with its
type, default and help) is pinned, so moving command code between modules changes nothing.

Help text is normalised with `inspect.cleandoc` because Python 3.13 dedents docstrings at
compile time and 3.12 does not (T592), so the snapshot is the same on both.

Regenerate on purpose with `ARENA_UPDATE_SNAPSHOT=1 pytest tests/unit/test_cli_tree.py`."""

from __future__ import annotations

import inspect
import json
import os
from pathlib import Path
from typing import Any

import click

from arena.cli import main

SNAP = Path(__file__).parents[2] / "tests" / "fixtures" / "cli_tree_snapshot.json"


def _clean(text: str | None) -> str | None:
    """Help text with indentation normalised, so Python 3.12 and 3.13 agree."""
    return None if text is None else inspect.cleandoc(text)


def _type(t: click.ParamType) -> str:
    """A stable description of a parameter type (no object addresses)."""
    name = getattr(t, "name", type(t).__name__)
    if isinstance(t, click.Choice):
        return f"{name}{sorted(map(str, t.choices))}"
    if isinstance(t, click.Path):
        return f"{name}(exists={t.exists}, dir_okay={t.dir_okay}, file_okay={t.file_okay})"
    return str(name)


def _param(p: click.Parameter) -> dict[str, Any]:
    default = p.default
    if callable(default):
        default = "<callable>"
    return {
        "name": p.name,
        "kind": type(p).__name__,
        "opts": sorted(p.opts + p.secondary_opts),
        "type": _type(p.type),
        "required": p.required,
        "multiple": p.multiple,
        "default": json.loads(json.dumps(default, default=str)),
        "help": _clean(getattr(p, "help", None)),
    }


def tree(cmd: click.Command, path: str = "arena") -> dict[str, Any]:
    """Every command below `cmd`, keyed by its full path."""
    out = {
        path: {
            "group": isinstance(cmd, click.Group),
            "help": _clean(cmd.help),
            "short_help": _clean(cmd.short_help),
            "hidden": cmd.hidden,
            "params": [_param(p) for p in cmd.params],
        }
    }
    if isinstance(cmd, click.Group):
        for name in sorted(cmd.commands):
            out.update(tree(cmd.commands[name], f"{path} {name}"))
    return out


def test_the_command_tree_is_unchanged() -> None:
    now = tree(main)
    if os.environ.get("ARENA_UPDATE_SNAPSHOT"):
        SNAP.write_text(json.dumps(now, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    assert now == json.loads(SNAP.read_text(encoding="utf-8"))
