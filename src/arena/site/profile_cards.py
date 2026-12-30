"""SVG cards for the owner's GitHub profile README: a banner and one card per featured project.

The numbers arrive from `scripts/profile_readme.py`, which reads them from the committed result
files and model cards (I5); nothing here types a figure. Each card comes in a light and a dark
theme, because GitHub shows README images through `<picture>` and strips media queries inside an
SVG used as an image. Plain shapes and `<text>`, a system font stack, no external fonts or images.
"""

from __future__ import annotations

import html
from collections.abc import Mapping, Sequence

THEMES: Mapping[str, Mapping[str, str]] = {
    "light": {
        "bg": "#ffffff",
        "border": "#d0d7de",
        "ink": "#1f2328",
        "muted": "#59636e",
        "accent": "#0969da",
        "chip": "#f6f8fa",
        "good": "#1a7f37",
        "warn": "#9a6700",
    },
    "dark": {
        "bg": "#0d1117",
        "border": "#30363d",
        "ink": "#e6edf3",
        "muted": "#9198a1",
        "accent": "#4493f8",
        "chip": "#161b22",
        "good": "#3fb950",
        "warn": "#d29922",
    },
}
FONT = "system-ui, -apple-system, 'Segoe UI', Helvetica, Arial, sans-serif"
W = 840


def _open(h: int, title: str, desc: str, t: Mapping[str, str]) -> list[str]:
    e = html.escape
    return [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {h}" width="{W}" height="{h}" '
        f'role="img" aria-labelledby="t d" font-family="{FONT}">',
        f'<title id="t">{e(title)}</title>',
        f'<desc id="d">{e(desc)}</desc>',
        f'<rect x="0.5" y="0.5" width="{W - 1}" height="{h - 1}" rx="12" fill="{t["bg"]}" '
        f'stroke="{t["border"]}"/>',
    ]


def _stat(x: int, y: int, big: str, small: str, t: Mapping[str, str]) -> list[str]:
    e = html.escape
    return [
        f'<rect x="{x}" y="{y}" width="248" height="78" rx="8" fill="{t["chip"]}" '
        f'stroke="{t["border"]}"/>',
        f'<text x="{x + 16}" y="{y + 34}" font-size="22" font-weight="700" '
        f'fill="{t["accent"]}">{e(big)}</text>',
        f'<text x="{x + 16}" y="{y + 58}" font-size="12.5" fill="{t["muted"]}">{e(small)}</text>',
    ]


def banner(n: Mapping[str, str], theme: str) -> str:
    """Name, role, pitch and three headline numbers."""
    t, e = THEMES[theme], html.escape
    h = 250
    out = _open(
        h,
        "Jashdeep Singh: forecasting systems, tested honestly",
        f"Three results: {n['euro_big']} {n['euro_small']}; {n['brier_big']} {n['brier_small']}; "
        f"{n['locked_big']} {n['locked_small']}.",
        t,
    )
    out += [
        f'<text x="32" y="52" font-size="28" font-weight="700" fill="{t["ink"]}">'
        "Jashdeep Singh</text>",
        f'<text x="32" y="80" font-size="15" fill="{t["muted"]}">{e(n["role"])}</text>',
        f'<text x="32" y="116" font-size="16" fill="{t["ink"]}">'
        "I build forecasting systems and test them honestly: forecasts locked before the "
        "answer,</text>",
        f'<text x="32" y="138" font-size="16" fill="{t["ink"]}">'
        "pre-registered experiments, and negative results published.</text>",
    ]
    out += _stat(32, 152, n["euro_big"], n["euro_small"], t)
    out += _stat(296, 152, n["brier_big"], n["brier_small"], t)
    out += _stat(560, 152, n["locked_big"], n["locked_small"], t)
    out.append("</svg>")
    return "\n".join(out) + "\n"


def readme_banner(stats: Sequence[tuple[str, str]], theme: str) -> str:
    """The banner of the project README (T660): the question, the promise and three numbers.
    The text is large because GitHub shows the picture at about 360 px on a phone."""
    accent, ring = {"light": ("#2f55d4", "#b9c8ff"), "dark": ("#93abff", "#5a73c9")}[theme]
    t, e = {**THEMES[theme], "accent": accent}, html.escape
    question, promise = "Can an AI agent beat a classical model?", "Every forecast is locked"
    out = _open(
        330,
        f"Forecast Arena: {question}",
        f"{promise} before the answer exists. " + "; ".join(f"{a} {b}" for a, b in stats) + ".",
        t,
    )
    mark = "#ffffff" if theme == "light" else t["bg"]
    out += [
        f'<rect x="700" y="36" width="104" height="104" rx="26" fill="{accent}"/>',
        f'<circle cx="752" cy="88" r="34" fill="none" stroke="{mark}" stroke-width="8.5"/>',
        f'<circle cx="752" cy="88" r="18" fill="none" stroke="{ring}" stroke-width="8.5"/>',
        f'<circle cx="752" cy="88" r="6.5" fill="{mark}"/>',
        f'<text x="36" y="80" font-size="46" font-weight="700" fill="{t["ink"]}">'
        "Can an AI agent beat</text>",
        f'<text x="36" y="132" font-size="46" font-weight="700" fill="{t["ink"]}">'
        "a classical model?</text>",
        f'<text x="36" y="176" font-size="23" fill="{t["muted"]}">'
        f"{promise} before the answer exists.</text>",
    ]
    for i, (big, small) in enumerate(stats[:3]):
        x = 36 + 260 * i
        out += [
            f'<rect x="{x}" y="206" width="248" height="94" rx="10" fill="{t["chip"]}" '
            f'stroke="{t["border"]}"/>',
            f'<text x="{x + 18}" y="248" font-size="29" font-weight="700" fill="{accent}">'
            f"{e(big)}</text>",
            f'<text x="{x + 18}" y="280" font-size="18" fill="{t["muted"]}">{e(small)}</text>',
        ]
    out.append("</svg>")
    return "\n".join(out) + "\n"


def project_card(
    title: str,
    lines: Sequence[str],
    chips: Sequence[tuple[str, str]],
    tags: Sequence[str],
    theme: str,
) -> str:
    """A project card: title, two or three lines, up to three result chips, tech tags."""
    t, e = THEMES[theme], html.escape
    h = 120 + 22 * len(lines) + (92 if chips else 0)
    desc = " ".join(lines) + " " + "; ".join(f"{a} {b}" for a, b in chips)
    out = _open(h, title, desc.strip(), t)
    out.append(
        f'<text x="32" y="46" font-size="22" font-weight="700" fill="{t["ink"]}">{e(title)}</text>'
    )
    y = 76
    for ln in lines:
        out.append(f'<text x="32" y="{y}" font-size="15" fill="{t["ink"]}">{e(ln)}</text>')
        y += 22
    if chips:
        for i, (big, small) in enumerate(chips[:3]):
            out += _stat(32 + 264 * i, y, big, small, t)
        y += 92
    x = 32
    for tag in tags:
        w = 16 + 7 * len(tag)
        out += [
            f'<rect x="{x}" y="{y}" width="{w}" height="24" rx="12" fill="{t["chip"]}" '
            f'stroke="{t["border"]}"/>',
            f'<text x="{x + w / 2:.0f}" y="{y + 16}" font-size="12" text-anchor="middle" '
            f'fill="{t["muted"]}">{e(tag)}</text>',
        ]
        x += w + 8
    out.append("</svg>")
    return "\n".join(out) + "\n"
