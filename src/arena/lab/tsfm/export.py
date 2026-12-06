"""Write the trained weights as a float32 file for the browser forward pass (T516).

Layout: a JSON manifest (config and an ordered list of (name, shape)) and one little-endian
float32 file with the tensors concatenated in that order. The TypeScript forward pass
(site_ts/tsfm.ts) reads both from the site's own files; nothing is fetched elsewhere.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import numpy as np
import torch

from arena.lab.tsfm.model import Config, TSModel


def export(model: TSModel, out_dir: Path, stem: str = "tsfm-own-r1") -> dict[str, Any]:
    """Write `<stem>.json` and `<stem>.bin`; return the manifest."""
    out_dir.mkdir(parents=True, exist_ok=True)
    sd = model.state_dict()
    tensors = [(k, v.detach().cpu().numpy().astype("<f4")) for k, v in sd.items()]
    blob = b"".join(t.tobytes() for _, t in tensors)
    manifest = {
        "depth": model.cfg.depth,
        "width": model.cfg.width,
        "n_in": 21,
        "tensors": [{"name": k, "shape": list(t.shape)} for k, t in tensors],
        "bin_sha256": hashlib.sha256(blob).hexdigest(),
        "bytes": len(blob),
    }
    (out_dir / f"{stem}.bin").write_bytes(blob)
    (out_dir / f"{stem}.json").write_text(json.dumps(manifest, sort_keys=True) + "\n")
    return manifest


def load_model(weights: Path) -> TSModel:
    """A model from a saved state dict (the file written by `lab tsfm run`)."""
    sd = torch.load(weights, map_location="cpu")
    depth = len({k.split(".")[1] for k in sd if k.startswith("blocks.")})
    m = TSModel(Config(depth=depth))
    m.load_state_dict(sd)
    m.use_calendar = True
    return m


def read_bin(manifest: dict[str, Any], blob: bytes) -> dict[str, np.ndarray]:
    """The tensors back from the files (round-trip test)."""
    out: dict[str, np.ndarray] = {}
    pos = 0
    for t in manifest["tensors"]:
        n = int(np.prod(t["shape"]))
        out[t["name"]] = np.frombuffer(blob, dtype="<f4", count=n, offset=pos).reshape(t["shape"])
        pos += 4 * n
    return out
