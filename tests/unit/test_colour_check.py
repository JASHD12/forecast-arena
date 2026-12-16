"""T583: the headline chart colours stay apart for the three common colour-vision deficiencies."""

import importlib.util
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "colour_check.py"


def _module():
    spec = importlib.util.spec_from_file_location("colour_check", SCRIPT)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_headline_series_differ_under_every_simulation_in_both_modes() -> None:
    cc = _module()
    rows = cc.table(cc.CSS.read_text(encoding="utf-8"))
    assert {(m, k) for m, k, _, _ in rows} == {
        (m, k)
        for m in ("light", "dark")
        for k in ("normal", "protanopia", "deuteranopia", "tritanopia")
    }
    assert min(d for *_, d in rows) >= cc.MIN_DELTA_E


def test_simulation_keeps_grey_grey_and_identical_colours_have_no_difference() -> None:
    cc = _module()
    grey = cc.hex_rgb("#808080")
    for kind in cc.MACHADO:
        assert all(abs(c - grey[0]) < 0.01 for c in cc.simulate(grey, kind))
    assert cc.delta_e(grey, grey) == 0
