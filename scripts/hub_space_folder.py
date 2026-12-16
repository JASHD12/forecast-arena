"""Assemble the Space folder for upload (T562): the app, its README and pins, a copy of the
`arena` package at this commit, and `space_config.json`. Standard library only.

The package is copied rather than pip-installed because the Space's Gradio needs an older
pydantic than the package declares (DECISIONS 2026-12-16).
"""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPACE_FILES = ("app.py", "README.md", "requirements.txt")
SPACE_RUNTIME = "nf4"  # the recorded run's runtime (DECISIONS, T562 addendum 6)


def parity_verdict(root: Path) -> str | None:
    """The sentence the Space shows next to the GPU number, from the T563 result when it exists."""
    path = root / "evals" / "results" / "hf-space-r1.json"
    if not path.is_file():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    verdict = data.get("parity_verdict")
    return f"Checked against the recorded run (hf-space-r1): {verdict}." if verdict else None


def assemble(out: Path, namespace: str, code_commit: str, root: Path = ROOT) -> dict[str, object]:
    """Write the folder and return the config written into it."""
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    for name in SPACE_FILES:
        shutil.copy2(root / "apps" / "hf_space" / name, out / name)
    shutil.copytree(
        root / "src" / "arena",
        out / "arena",
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
    )
    manifest = json.loads((root / "hub" / "manifest.json").read_text(encoding="utf-8"))
    adapter = next(e for e in manifest["repos"] if e["card"] == "adapter")
    config: dict[str, object] = {
        "namespace": namespace,
        "code_commit": code_commit,
        "site_url": "https://jashd12.github.io/forecast-arena/",
        "base_model": adapter["base_model"],
        "base_revision": adapter["base_revision"],
        "parity": parity_verdict(root),
        # nf4 reads the recorded Platt maps back; on fp16 (the fallback, brief trap 5) the maps
        # come from its own calibration run once that is recorded in the manifest.
        "runtime": SPACE_RUNTIME,
        "calibration": adapter.get("space_calibration"),
    }
    (out / "space_config.json").write_text(
        json.dumps(config, indent=1, sort_keys=True) + "\n", encoding="utf-8"
    )
    return config


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--namespace", required=True)
    p.add_argument("--code-commit", required=True)
    a = p.parse_args()
    print(json.dumps(assemble(a.out, a.namespace, a.code_commit), sort_keys=True))


if __name__ == "__main__":
    main()
