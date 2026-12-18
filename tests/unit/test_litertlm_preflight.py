"""T487: the preflight applies the model card's minimums and notebook cells stay in sync."""

import json
from pathlib import Path

from arena.lab.litertlm_preflight import largest_vram_gb, not_runnable

NB = Path(__file__).resolve().parents[2] / "lab" / "notebooks" / "litertlm_qwen4_colab.ipynb"


def test_minimums() -> None:
    assert not_runnable(32.0, None) is None  # CPU only, enough RAM
    assert not_runnable(12.0, 24.0) is None  # enough GPU memory
    assert not_runnable(12.7, None) and "12.7 GB" in (not_runnable(12.7, None) or "")
    assert "unknown" in (not_runnable(None, None) or "")
    assert not_runnable(31.9, 16.0) is not None  # a T4 (16 GB) on a 12 GB session: not enough


def test_largest_vram() -> None:
    assert largest_vram_gb([]) is None
    assert largest_vram_gb([{"name": "a", "vram_gb": 16.0}, {"name": "b", "vram_gb": 40.0}]) == 40.0


def test_the_notebook_is_valid_runs_the_preflight_first_and_pins_nothing_it_cannot_know() -> None:
    nb = json.loads(NB.read_text(encoding="utf-8"))
    code = [c for c in nb["cells"] if c["cell_type"] == "code"]
    first = "".join(code[0]["source"])
    assert "not_runnable" in first and "litert-lm" not in first.replace("litertlm_preflight", "")
    text = json.dumps(nb)
    assert "arena lab serve-bench" in text and "--backend litertlm" in text
    assert all(c.get("outputs", []) == [] for c in code)  # committed without outputs
