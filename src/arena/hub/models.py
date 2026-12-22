"""Build the folder of one Hugging Face model or lab-dataset repository (T558, SPEC 17.z).

`hub/manifest.json` names every file, where it comes from and its SHA-256 pin (L4). A file whose
hash differs is refused, never replaced; a source on the deny list (the distilled student and its
labels, H62) is refused before anything is read. Release assets are downloaded by the workflow
into an assets folder (`gh release download`); this module reads only local files.
"""

from __future__ import annotations

import gzip
import hashlib
import json
import shutil
import zipfile
from pathlib import Path
from typing import Any

from arena.hub import HubError

REPO_ROOT = Path(__file__).resolve().parents[3]
MANIFEST = REPO_ROOT / "hub" / "manifest.json"


def load_manifest(path: Path = MANIFEST) -> dict[str, Any]:
    """The model manifest; every entry checked against the deny list."""
    data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    for entry in data["repos"]:
        check_allowed(entry, data.get("deny", []))
    return data


def check_allowed(entry: dict[str, Any], deny: list[str]) -> None:
    """Refuse an entry whose name or any source names a denied artefact."""
    texts = [entry["name"], *(f["source"] for f in entry["files"])]
    for word in deny:
        for text in texts:
            if word in text.lower():
                raise HubError(f"{entry['name']}: '{text}' is on the deny list ('{word}')")


def entry_for(name: str, manifest: dict[str, Any]) -> dict[str, Any]:
    """The manifest entry of repository `name`."""
    repos: list[dict[str, Any]] = manifest["repos"]
    for entry in repos:
        if entry["name"] == name:
            return entry
    raise HubError(f"no repository named {name} in hub/manifest.json")


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _read_source(source: str, assets: Path, root: Path) -> bytes:
    """Bytes of `release:<tag>/<asset>[!<member>]` or `repo:<path>`."""
    kind, _, rest = source.partition(":")
    if kind == "repo":
        return (root / rest).read_bytes()
    if kind == "release":
        tag_asset, _, member = rest.partition("!")
        asset = assets / tag_asset.split("/", 1)[1]
        if not asset.is_file():
            raise HubError(f"release asset missing: {asset}")
        if not member:
            return asset.read_bytes()
        with zipfile.ZipFile(asset) as z:
            return z.read(member)
    raise HubError(f"unknown source kind in {source!r}")


def state_sha256(tensors: dict[str, Any]) -> str:
    """Hash of the weights as `arena.lab.tsfm.model.state_hash` computes it (names, then bytes)."""
    h = hashlib.sha256()
    for k, v in sorted(tensors.items()):
        h.update(k.encode())
        h.update(v.detach().cpu().numpy().tobytes())
    return h.hexdigest()


def _safetensors_from_pt(
    pt: Path, pinned: str, out: Path, state_pin: str | None = None
) -> dict[str, Any]:
    """Re-save a PyTorch state dict (checked against `pinned`) as safetensors; returns a config.

    The written file is read back and its weights hashed: they must equal `state_pin`, the hash
    the lab result recorded (`Weights sha256` in `lab-tsfm-own-r1.json`)."""
    import torch
    from safetensors.torch import save_file

    digest = _sha(pt.read_bytes())
    if digest != pinned:
        raise HubError(f"{pt}: sha256 {digest} does not match the pin {pinned}")
    sd = torch.load(pt, map_location="cpu", weights_only=True)
    tensors = {k: v.detach().contiguous() for k, v in sd.items()}
    save_file(tensors, str(out), metadata={"format": "pt", "source_sha256": pinned})
    from safetensors.torch import load_file

    back = state_sha256(load_file(str(out)))
    if back != state_sha256(tensors) or (state_pin is not None and back != state_pin):
        raise HubError(f"{out}: weights hash {back} does not match the recorded {state_pin}")
    depth = len({k.split(".")[1] for k in tensors if k.startswith("blocks.")})
    return {
        "architecture": "arena.lab.tsfm.model.TSModel",
        "depth": depth,
        "width": 64 * depth,
        "context_days": 21,
        "parameters": int(sum(t.numel() for t in tensors.values())),
        "source": pt.name,
        "source_sha256": pinned,
    }


def build_repo(
    name: str,
    out_dir: Path,
    *,
    assets: Path,
    namespace: str | None,
    code_commit: str | None = None,
    manifest: dict[str, Any] | None = None,
    root: Path = REPO_ROOT,
) -> dict[str, Any]:
    """Write the folder of repository `name` (files, README.md card, PROVENANCE.json)."""
    from arena.hub.cards import repo_card

    man = manifest if manifest is not None else load_manifest(root / "hub" / "manifest.json")
    entry = entry_for(name, man)
    check_allowed(entry, man.get("deny", []))
    tmp = out_dir.with_name(out_dir.name + ".building")
    if tmp.exists():
        shutil.rmtree(tmp)
    tmp.mkdir(parents=True)
    provenance: list[dict[str, Any]] = []
    config: dict[str, Any] | None = None
    for spec in entry["files"]:
        target = tmp / spec["path"]
        target.parent.mkdir(parents=True, exist_ok=True)
        source = spec["source"]
        if source.startswith("safetensors:"):
            config = _safetensors_from_pt(
                root / source.split(":", 1)[1], spec["sha256"], target, spec.get("state_sha256")
            )
        else:
            data = _read_source(source, assets, root)
            if "sha256" in spec and _sha(data) != spec["sha256"]:
                raise HubError(f"{source}: sha256 {_sha(data)} does not match the pin")
            if "sha256_gunzip" in spec and _sha(gzip.decompress(data)) != spec["sha256_gunzip"]:
                raise HubError(f"{source}: decompressed sha256 does not match the pin")
            target.write_bytes(data)
        provenance.append(
            {
                "path": spec["path"],
                "source": source,
                "pin": spec.get("sha256") or spec.get("sha256_gunzip"),
                "sha256": _sha(target.read_bytes()),
            }
        )
    if config is not None:
        (tmp / "config.json").write_text(json.dumps(config, indent=1, sort_keys=True) + "\n")
    (tmp / "PROVENANCE.json").write_text(
        json.dumps(
            {
                "repo": name,
                "namespace": namespace,
                "code_commit": code_commit,
                "files": provenance,
            },
            indent=1,
            sort_keys=True,
        )
        + "\n",
        encoding="utf-8",
    )
    (tmp / "README.md").write_text(repo_card(entry, namespace, root), encoding="utf-8")
    if out_dir.exists():
        shutil.rmtree(out_dir)
    tmp.rename(out_dir)
    return {"repo": name, "files": provenance}


def hf_resource(entry: dict[str, Any], namespace: str) -> str:
    """The `HF_OIDC_RESOURCE` value of an entry (docs/SOURCES.md, Trusted Publishers)."""
    repo = f"{namespace}/{entry['name']}"
    return repo if entry["type"] == "model" else f"{entry['type']}s/{repo}"
