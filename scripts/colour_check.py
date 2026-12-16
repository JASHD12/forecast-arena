"""Colour-vision check of the chart palette (T583).

Reads the series colours from `src/arena/site/static/style.css` (light and dark blocks),
simulates protanopia, deuteranopia and tritanopia with the full-severity matrices of
Machado, Oliveira and Fernandes (2009), and prints the smallest CIE76 colour difference
(Delta E in CIELAB) between every pair of the headline series: the base rate (`--sref`), the
ML model (`--s1`), the AI with data (`--s3`) and the AI agent (`--s4`).

    python scripts/colour_check.py            # table
    python scripts/colour_check.py --check    # exit 1 if a pair falls below MIN_DELTA_E

No dependency beyond the standard library; the numbers go into DECISIONS.md.
"""

from __future__ import annotations

import argparse
import itertools
import re
import sys
from pathlib import Path

CSS = Path(__file__).resolve().parents[1] / "src" / "arena" / "site" / "static" / "style.css"
HEADLINE = {"base rate": "sref", "ML model": "s1", "AI with data": "s3", "AI agent": "s4"}
#: The smallest difference accepted between two headline series under any simulation. Lines
#: also differ by width and end labels, so colour is never the only cue.
MIN_DELTA_E = 10.0
# Machado et al. 2009, severity 1.0, applied to linear RGB
MACHADO = {
    "protanopia": (
        (0.152286, 1.052583, -0.204868),
        (0.114503, 0.786281, 0.099216),
        (-0.003882, -0.048116, 1.051998),
    ),
    "deuteranopia": (
        (0.367322, 0.860646, -0.227968),
        (0.280085, 0.672501, 0.047413),
        (-0.011820, 0.042940, 0.968881),
    ),
    "tritanopia": (
        (1.255528, -0.076749, -0.178779),
        (-0.078411, 0.930809, 0.147602),
        (0.004733, 0.691367, 0.303900),
    ),
}

Rgb = tuple[float, float, float]


def palettes(css: str) -> dict[str, dict[str, str]]:
    """The first (light) and second (dark) definition of each `--sN` / `--sref` variable."""
    out: dict[str, dict[str, str]] = {"light": {}, "dark": {}}
    for name, value in re.findall(r"--(s\d+|sref):\s*(#[0-9a-fA-F]{6})", css):
        mode = "light" if name not in out["light"] else "dark"
        out[mode].setdefault(name, value)
    return out


def _linear(c: float) -> float:
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _srgb(c: float) -> float:
    c = min(1.0, max(0.0, c))
    return 12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055


def hex_rgb(h: str) -> Rgb:
    """sRGB components in 0..1."""
    return (int(h[1:3], 16) / 255, int(h[3:5], 16) / 255, int(h[5:7], 16) / 255)


def simulate(rgb: Rgb, kind: str | None) -> Rgb:
    """The colour as seen with the given deficiency (None: normal vision)."""
    if kind is None:
        return rgb
    lin = [_linear(c) for c in rgb]
    m = MACHADO[kind]
    out = [sum(m[i][j] * lin[j] for j in range(3)) for i in range(3)]
    return (_srgb(out[0]), _srgb(out[1]), _srgb(out[2]))


def lab(rgb: Rgb) -> Rgb:
    """CIELAB (D65) of an sRGB colour."""
    r, g, b = (_linear(c) for c in rgb)
    x = (0.4124 * r + 0.3576 * g + 0.1805 * b) / 0.95047
    y = 0.2126 * r + 0.7152 * g + 0.0722 * b
    z = (0.0193 * r + 0.1192 * g + 0.9505 * b) / 1.08883

    def f(t: float) -> float:
        return t ** (1 / 3) if t > 216 / 24389 else (24389 / 27 * t + 16) / 116

    fx, fy, fz = f(x), f(y), f(z)
    return (116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz))


def delta_e(a: Rgb, b: Rgb) -> float:
    """CIE76 difference of two sRGB colours."""
    la, lb = lab(a), lab(b)
    return sum((p - q) ** 2 for p, q in zip(la, lb, strict=True)) ** 0.5


def table(css: str) -> list[tuple[str, str, str, float]]:
    """(mode, vision, closest pair, its Delta E) for both modes and four kinds of vision."""
    rows = []
    for mode, pal in palettes(css).items():
        colours = {n: hex_rgb(pal[v]) for n, v in HEADLINE.items()}
        for kind in (None, *MACHADO):
            pairs = [
                (delta_e(simulate(colours[a], kind), simulate(colours[b], kind)), f"{a} / {b}")
                for a, b in itertools.combinations(colours, 2)
            ]
            d, pair = min(pairs)
            rows.append((mode, kind or "normal", pair, round(d, 1)))
    return rows


def main() -> int:
    """Print the table; with --check, fail when a pair is closer than MIN_DELTA_E."""
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    rows = table(CSS.read_text(encoding="utf-8"))
    for mode, kind, pair, d in rows:
        sys.stdout.write(f"{mode:5} {kind:12} closest: {pair:28} Delta E {d}\n")
    worst = min(d for *_, d in rows)
    if args.check and worst < MIN_DELTA_E:
        sys.stdout.write(f"FAIL: {worst} < {MIN_DELTA_E}\n")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
