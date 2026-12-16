"""Check a published Hugging Face copy against the folder that was uploaded (T580, T582).

`dataset`: the Hub `MANIFEST.json` equals the built one byte for byte, and every file it lists
is on the Hub with the same content. `lab`: every file of the built model or dataset folder is on
the Hub with the same content. Content is compared by SHA-256 for LFS files and by the git blob
id otherwise. Reads public repositories without a token.

Usage: python scripts/smoke_hub.py dataset --namespace NS --built hub-out/dataset
       python scripts/smoke_hub.py lab --namespace NS --built hub-out/<repo> --repo-type model
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

PathsInfo = Callable[[str, list[str], str], list[Any]]


def git_blob_id(data: bytes) -> str:
    """The id git gives a file's content (sha1 of `blob <size>\\0` and the bytes)."""
    return hashlib.sha1(b"blob %d\0" % len(data) + data, usedforsecurity=False).hexdigest()


def hub_paths_info(repo_id: str, paths: list[str], repo_type: str) -> list[Any]:
    """`HfApi.get_paths_info` on the public repository."""
    from huggingface_hub import HfApi

    return list(HfApi().get_paths_info(repo_id, paths, repo_type=repo_type))


def compare(
    folder: Path,
    paths: Sequence[str],
    repo_id: str,
    repo_type: str,
    info: PathsInfo = hub_paths_info,
) -> list[str]:
    """Problems found: files missing on the Hub or with other content."""
    remote = {e.path: e for e in info(repo_id, list(paths), repo_type)}
    problems = []
    for rel in paths:
        data = (folder / rel).read_bytes()
        e = remote.get(rel)
        if e is None:
            problems.append(f"{rel}: not on the Hub")
            continue
        lfs = getattr(e, "lfs", None)
        if lfs is not None:
            got, want = lfs.sha256, hashlib.sha256(data).hexdigest()
        else:
            got, want = e.blob_id, git_blob_id(data)
        if got != want:
            problems.append(f"{rel}: Hub content {got} differs from the built {want}")
    return problems


def check_dataset(
    namespace: str,
    built: Path,
    info: PathsInfo = hub_paths_info,
    fetch: Callable[[str], bytes] | None = None,
) -> list[str]:
    """The Hub MANIFEST equals the built one, and every listed file matches."""
    repo = f"{namespace}/forecast-arena"
    if fetch is None:
        from huggingface_hub import hf_hub_download

        def fetch(name: str) -> bytes:
            path = hf_hub_download(repo, name, repo_type="dataset", force_download=True)
            return Path(path).read_bytes()

    problems = []
    if fetch("MANIFEST.json") != (built / "MANIFEST.json").read_bytes():
        problems.append("MANIFEST.json on the Hub is not the one built")
    manifest = json.loads((built / "MANIFEST.json").read_text(encoding="utf-8"))
    files = [*sorted(manifest["files"]), "MANIFEST.json", "README.md"]
    return problems + compare(built, files, repo, "dataset", info)


def check_lab(
    namespace: str, built: Path, repo_type: str, info: PathsInfo = hub_paths_info
) -> list[str]:
    """Every file of a built model or lab-dataset folder matches the Hub."""
    files = sorted(p.relative_to(built).as_posix() for p in built.rglob("*") if p.is_file())
    return compare(built, files, f"{namespace}/{built.name}", repo_type, info)


def main(argv: Sequence[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("what", choices=["dataset", "lab"])
    p.add_argument("--namespace", required=True)
    p.add_argument("--built", type=Path, required=True)
    p.add_argument("--repo-type", default="model", choices=["model", "dataset"])
    a = p.parse_args(argv)
    if a.what == "dataset":
        problems = check_dataset(a.namespace, a.built)
    else:
        problems = check_lab(a.namespace, a.built, a.repo_type)
    for line in problems:
        print(f"FAIL {line}")
    print("hub smoke: ok" if not problems else f"hub smoke: {len(problems)} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
