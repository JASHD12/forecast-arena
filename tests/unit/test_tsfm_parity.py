"""T516: the browser forward pass (site_ts/tsfm.ts) equals the PyTorch model within 1e-4."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest
import torch

from arena.lab.tsfm import export as ex
from arena.lab.tsfm import train as T
from arena.lab.tsfm.model import Config, TSModel

ROOT = Path(__file__).resolve().parents[2]
JS = ROOT / "src" / "arena" / "site" / "static" / "tsfm.js"
needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="needs Node")


def _model() -> TSModel:
    torch.manual_seed(3)
    m = TSModel(Config(depth=2))
    with torch.no_grad():
        for p in m.parameters():
            p.add_(torch.randn_like(p) * 0.05)  # non-zero calendar embeddings too
    m.use_calendar = True
    return m.eval()


def test_weight_files_round_trip(tmp_path: Path) -> None:
    m = _model()
    man = ex.export(m, tmp_path)
    back = ex.read_bin(man, (tmp_path / "tsfm-own-r1.bin").read_bytes())
    for k, v in m.state_dict().items():
        assert np.array_equal(back[k], v.numpy().astype("<f4"))
    assert man["bytes"] == sum(v.numel() for v in m.state_dict().values()) * 4


@needs_node
def test_js_forward_equals_pytorch(tmp_path: Path) -> None:
    m = _model()
    ex.export(m, tmp_path)
    rng = np.random.default_rng(1)
    cases = []
    for _ in range(3):
        x = (rng.normal(70, 30, (21, 24))).astype("float32")
        cal = np.stack([rng.integers(0, 7, 21), rng.integers(0, 12, 21), rng.integers(0, 2, 21)], 1)
        cases.append((x, cal.astype("int64")))
    code = (
        f"const fs=require('fs');const t=require({json.dumps(str(JS))});"
        f"const man=JSON.parse(fs.readFileSync({json.dumps(str(tmp_path / 'tsfm-own-r1.json'))}));"
        f"const b=fs.readFileSync({json.dumps(str(tmp_path / 'tsfm-own-r1.bin'))});"
        "const buf=b.buffer.slice(b.byteOffset,b.byteOffset+b.byteLength);"
        "const m=t.parse(man,buf);"
        f"const cases={json.dumps([[x.tolist(), c.tolist()] for x, c in cases])};"
        "console.log(JSON.stringify(cases.map(([x,c])=>t.forecast(m,x,c))));"
    )
    out = subprocess.run(["node", "-e", code], capture_output=True, text=True, check=True)
    for (x, cal), got in zip(cases, json.loads(out.stdout), strict=True):
        want = T.predict(m, x, cal)
        assert np.max(np.abs(np.asarray(got) - want)) < 1e-4


@needs_node
def test_js_erf_and_mean_sigma() -> None:
    code = (
        f"const t=require({json.dumps(str(JS))});"
        "console.log(JSON.stringify([t.erf(0.3),t.erf(-1.2),t.erf(3.1)]));"
    )
    out = json.loads(
        subprocess.run(["node", "-e", code], capture_output=True, text=True, check=True).stdout
    )
    import math

    assert out == pytest.approx([math.erf(0.3), math.erf(-1.2), math.erf(3.1)], abs=1e-9)


@needs_node
def test_js_what_if_equals_the_python_reference() -> None:
    from arena.lab.tsfm.evaluate import what_if

    x = np.random.default_rng(2).normal(60, 20, (21, 24))
    code = (
        f"const t=require({json.dumps(str(JS))});"
        f"const x={json.dumps(x.tolist())};"
        "console.log(JSON.stringify([t.perturb(x,3,-10,1.2),t.perturb(x,0,5,2)]));"
    )
    got = json.loads(
        subprocess.run(["node", "-e", code], capture_output=True, text=True, check=True).stdout
    )
    assert np.allclose(got[0], what_if(x, 3, -10, 1.2), atol=1e-9)
    assert np.allclose(got[1], x)  # no day changed, so the context is untouched


def test_what_if_changes_the_forecast_only_when_a_slider_moves() -> None:
    from arena.lab.tsfm.evaluate import what_if

    m = _model()
    x = np.random.default_rng(4).normal(70, 25, (21, 24)).astype("float32")
    cal = np.zeros((21, 3), dtype="int64")
    base = T.predict(m, x, cal)
    assert np.allclose(T.predict(m, what_if(x, 7, 0, 1.0).astype("float32"), cal), base)
    assert not np.allclose(T.predict(m, what_if(x, 7, 30, 1.0).astype("float32"), cal), base)
