"""Generate the GitHub profile README draft that presents Forecast Arena (T326).

    python scripts/profile_readme.py          # writes docs/profile/PROFILE_README.md
    python scripts/profile_readme.py --check  # fails if the file is stale

The profile page is the README of the owner's separate repository `JASHD12/JASHD12`, which this
repository's automation never writes to (CLAUDE.md). The owner pastes this file there. Every
figure comes from the same generators as the main README (I5); contact lines appear only when the
owner supplied them in `site_content/recruiter_facts.json` (H16), and no personal fact is invented.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

import json  # noqa: E402
import re  # noqa: E402

import readme_sections as rs  # noqa: E402

from arena.site.profile_cards import banner, project_card  # noqa: E402
from arena.site.recruiters import load_facts  # noqa: E402

SITE = "https://jashd12.github.io/forecast-arena/"
OUT = ROOT / "docs" / "profile" / "PROFILE_README.md"


REPO = "https://github.com/JASHD12/forecast-arena"
# The three highlight bullets shown on the profile, picked by their opening words (the text and
# every figure in them come from readme_sections.highlights(), never typed here: I5).
HIGHLIGHT_KEYS = ("A classical model", "Forecasts locked")


def cv_sections(text: str) -> dict[str, str]:
    """Split the owner's CV text by its `## ` headings; the lead text is under the key ''."""
    out: dict[str, list[str]] = {"": []}
    key = ""
    for line in text.splitlines():
        if line.startswith("## "):
            key = line[3:].strip()
            out[key] = []
        else:
            out[key].append(line)
    return {k: "\n".join(v).strip() for k, v in out.items()}


def _pick(section_prefix: str, secs: dict[str, str]) -> str:
    return next((v for k, v in secs.items() if k.startswith(section_prefix)), "")


def _highlights() -> str:
    bullets = [b for b in rs.highlights().splitlines() if b.startswith("- ")]
    chosen = [b for key in HIGHLIGHT_KEYS for b in bullets if b[2:].lstrip("*").startswith(key)]
    return "\n".join(chosen)


def _headline() -> str:
    """The generated result paragraph without its long caveat, then the live-record verdict."""
    first, _, live = rs.headline().partition("\n\n")
    verdict = live[live.index("Whether") :]
    return first.split(" Caveat:")[0] + "\n\n**Live record:** " + verdict


def _res(name: str) -> dict:
    return json.loads((ROOT / "evals" / "results" / name).read_text(encoding="utf-8"))


def numbers() -> dict[str, str]:
    """Every figure the profile cards show, read from result files and model cards (I5)."""
    dv = _res("lab-decision-value-r1.json")["metrics"]["battery / model_risk"]
    power = rs._card("power")
    days = re.search(r"\((\d+) batch days\)", power)
    ts = _res("lab-tsfm-own-r1.json")["metrics"]
    ar = _res("lab-autoresearch-r1.json")["metrics"]
    st = rs._standings()
    return {
        "role": "Software engineer · M.Sc. Data Science student (Marburg, expected 2028)",
        "euro_big": f"{dv['saving_eur_year']:.0f} EUR a year",
        "euro_small": f"battery plan on our forecast, {dv['capture_pct']}% of perfect foresight",
        "brier_big": f"Brier {rs._brier(power, 'ml')} vs {rs._brier(power, 'base_rate')}",
        "brier_small": f"ML vs base rate, {days.group(1) if days else '?'}-day backtest",
        "locked_big": f"{st['official']['questions']} questions",
        "locked_small": f"forecast before the answer, {st['official_days']} official days",
        "euro_ci": dv["saving_ci"],
        "ts_params": f"{ts['tsfm_own / size']['params']:,}",
        "ts_pin": str(ts["profile / tsfm_own"]["profile_pinball"]),
        "lgbm_pin": str(ts["profile / lightgbm"]["profile_pinball"]),
        "ts_cov": str(ts["profile / tsfm_own"]["coverage80_pct"]),
        "trials": ar["search / trials"]["trials"].split(";")[0],
        "gain": ar["gain on test (default minus best)"]["test_pinball"],
    }


def cards() -> dict[str, str]:
    """The SVG files (light and dark) keyed by file name."""
    n = numbers()
    out: dict[str, str] = {}
    for theme in ("light", "dark"):
        out[f"banner-{theme}.svg"] = banner(n, theme)
        out[f"card-forecast-arena-{theme}.svg"] = project_card(
            "Forecast Arena",
            [
                "A live benchmark: baselines, an ML model and LLM agents forecast tomorrow,",
                "every forecast locked in a hash-chained ledger before the answer exists.",
            ],
            [
                (n["euro_big"], f"backtest {n['euro_ci']}"),
                (n["brier_big"], n["brier_small"]),
                (n["locked_big"], n["locked_small"]),
            ],
            ("Python", "LightGBM", "LLM agents", "GitHub Actions", "AWS", "Terraform"),
            theme,
        )
        out[f"card-models-from-scratch-{theme}.svg"] = project_card(
            "Models from scratch",
            [
                "A transformer written in PyTorch, trained on a CPU in three stages, tuned by",
                "a capped search, and run in the browser in plain TypeScript.",
            ],
            [
                (f"{n['ts_params']} params", "own day-patch transformer"),
                (f"pinball {n['ts_pin']}", f"vs {n['lgbm_pin']} LightGBM (backtest)"),
                (f"{n['trials']} trials", f"test gain {n['gain']}"),
            ],
            ("PyTorch", "Transformer", "Muon", "TypeScript", "Off-policy eval"),
            theme,
        )
    return out


def _picture(stem: str, alt: str, href: str) -> str:
    base = f"{SITE}profile/{stem}"
    return (
        f'<a href="{href}"><picture>'
        f'<source media="(prefers-color-scheme: dark)" srcset="{base}-dark.svg">'
        f'<img src="{base}-light.svg" alt="{alt}" width="840">'
        "</picture></a>"
    )


def _skill_table(skills: str) -> str:
    rows = ["| Area | Tools |", "|---|---|"]
    for line in skills.splitlines():
        if line.startswith("- **") and ":**" in line:
            area, _, tools = line[4:].partition(":**")
            rows.append(f"| {area} | {tools.strip()} |")
    return "\n".join(rows)


def render() -> str:
    """The profile README text: short, open to all roles, every figure generated."""
    facts = load_facts(ROOT / "site_content")
    contact = []
    if facts.get("email"):
        contact.append(f"[{facts['email']}](mailto:{facts['email']})")
    if facts.get("cv_url"):
        contact.append(f"[CV (PDF)]({facts['cv_url']})")
    if facts.get("linkedin"):
        contact.append(f"[LinkedIn]({facts['linkedin']})")
    cv_file = ROOT / "site_content" / "profile_cv.md"
    secs = cv_sections(cv_file.read_text(encoding="utf-8")) if cv_file.is_file() else {"": ""}
    lead, _, place = secs[""].partition("\n\n")
    if place.strip():
        contact.append(place.strip().removeprefix("\U0001f4cd").strip())
    exp = _pick("Work experience", secs)
    n = numbers()
    lines = [
        _picture("banner", "Jashdeep Singh: forecasting systems, tested honestly", SITE),
        "",
        "# Jashdeep Singh",
        "",
        "Open to Werkstudent and full-time roles in AI/ML, data science, data engineering and "
        "software engineering in Germany.",
        "",
        (
            " · ".join(
                f"\U0001f4cd {c}" if c == contact[-1] and place.strip() else c for c in contact
            )
        ),
        "",
        lead.strip(),
        "",
        "## Featured projects",
        "",
        _picture("card-forecast-arena", "Forecast Arena: three results", REPO),
        "",
        f"### [Forecast Arena]({REPO})",
        "",
        "A live, public benchmark: simple baselines, a classical ML model and LLM forecasters "
        "publish probabilities for yes/no questions about tomorrow (electricity, weather, "
        "Wikipedia attention, exchange rates) **before the answer exists**, into an "
        "append-only, hash-chained ledger. When does an LLM agent beat a "
        'classical model, and when does it not? An honest "it does not" is a valid result.',
        "",
        f"**[Live site]({SITE})** · **[For recruiters]({SITE}recruiters.html)** · "
        f"**[Ask the Arena]({SITE}ask.html)** · [Source]({REPO})",
        "",
        _headline(),
        "",
        _highlights(),
        "",
    ]
    lines += [
        "### Models from scratch (inside Forecast Arena)",
        "",
        _picture("card-models-from-scratch", "Models from scratch: transformer and search", REPO),
        "",
        f"A {n['ts_params']}-parameter transformer of my own scores pinball {n['ts_pin']} against "
        f"{n['lgbm_pin']} for LightGBM on a held-out year, but its 80% range covers only "
        f"{n['ts_cov']}% of hours; a capped search ({n['trials']} configurations) did not "
        f"improve it on the test year ({n['gain']}). Backtest, not the live record. "
        f"[Try it in your browser]({SITE}value.html).",
        "",
    ]
    dp = _pick("Another project", secs)
    if dp:
        title = next(k for k in secs if k.startswith("Another project"))
        lines += [f"### {title.removeprefix('Another project: ')}", "", dp, ""]
    lines += [
        "## Experience",
        "",
        exp,
        "",
        "## Skills",
        "",
        _skill_table(_pick("Technical skills", secs)),
        "",
        "## Education, achievements, languages",
        "",
        _pick("Education", secs),
        "",
        _pick("Achievements", secs),
        "",
        "**Languages:** " + _pick("Languages", secs),
        "",
        "## How it was built",
        "",
        "Specified and directed by me; implemented with AI coding agents; every figure on the "
        "site is generated from the public record by code. Research project, not advice of "
        "any kind.",
        "",
    ]
    return "\n".join(lines)


def main() -> int:
    """Write the file, or with --check compare it."""
    text = render()
    if "--check" in sys.argv:
        stale_svg = any(
            not (OUT.parent / k).is_file() or (OUT.parent / k).read_text(encoding="utf-8") != v
            for k, v in cards().items()
        )
        if stale_svg or not OUT.exists() or OUT.read_text(encoding="utf-8") != text:
            print("profile README is stale: run python scripts/profile_readme.py")
            return 1
        print("profile README up to date")
        return 0
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(text, encoding="utf-8")
    for name, svg in cards().items():
        (OUT.parent / name).write_text(svg, encoding="utf-8")
    print(f"wrote {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
