"""Write docs/owner/cv_bullets.md: six CV bullets whose numbers are copied from result files (I5).

Run `python scripts/cv_bullets.py` after any result changes; `--check` fails if the file is stale.
Wording is a draft for the owner to edit; every figure is read here, never typed.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "owner" / "cv_bullets.md"


def _res(name: str) -> dict:
    return json.loads((ROOT / "evals" / "results" / name).read_text(encoding="utf-8"))


def bullets() -> list[str]:
    """The five bullets, in the order of the pitch."""
    dv = _res("lab-decision-value-r1.json")["metrics"]
    bat, ev = dv["battery / model_risk"], dv["ev / model_risk"]
    sql = _res("lab-sql-analyst-r1.json")["metrics"]["api"]
    serve = _res("serving-r2-llamacpp.json")
    lam = _res("aws-lambda-bench-r1.json")
    imp = _res("lab-agent-improve-r1.json")
    ts = _res("lab-tsfm-own-r1.json")["metrics"]
    ar = _res("lab-autoresearch-r1.json")["metrics"]
    p50 = round(serve["cells"]["4"]["p50_s"])
    assert imp["paired"], "the improvement round has gate rows"  # noqa: S101
    return [
        "Built a pre-registered backtest that prices an hourly German day-ahead price forecast "
        f"in euros: scheduling a home battery on it saves {bat['saving_eur_year']:.0f} EUR a year "
        f"(95% interval {bat['saving_ci']}), {bat['capture_pct']}% of perfect foresight, and "
        f"{bat['vs_persistence_eur_year']:+.0f} EUR against planning on yesterday's prices; "
        f"an electric car {ev['saving_eur_year']:.0f} EUR a year (LightGBM quantile models, "
        "day-block bootstrap, linear-programming scheduler, spot energy only).",
        f"Wrote a {ts['tsfm_own / size']['params']:,}-parameter transformer from scratch in "
        "PyTorch "
        "(plus its forward pass in TypeScript for the browser) and trained it on a CPU in three "
        f"stages: pinball loss {ts['profile / tsfm_own']['profile_pinball']} against "
        f"{ts['profile / lightgbm']['profile_pinball']} for LightGBM on a held-out year, a tie in "
        "euros; a capped hyperparameter search "
        f"({ar['search / trials']['trials'].split(';')[0]} configurations) gained on validation "
        "and "
        f"not on the test year (gain {ar['gain on test (default minus best)']['test_pinball']}), "
        "which is published as selection optimism.",
        "Specified an append-only, hash-chained forecast ledger and an as-of data gateway so no "
        "forecaster can see data from after its forecast time; every published number is computed "
        "from the ledger by code.",
        f"Evaluated an LLM agent with golden sets, a USD spend cap and a gated improvement loop "
        "(candidate prompts tested on a held-out validation split; the first paid round found "
        "none that passed the pre-registered gate, and the negative result is published); a "
        f"read-only SQL analyst "
        f"reached {sql['correct']}/{sql['n']} execution accuracy.",
        f"Served a 1.5B open model with llama.cpp on a CI runner (median {p50} s "
        f"per answer, {serve['n']} questions) and in an arm64 AWS Lambda "
        f"(upper-bound US${lam['cost']['usd_per_1000_answers']:.2f} per 1,000 answers), with "
        "Terraform, keyless GitHub OIDC and a US$10 monthly budget action.",
        "Ran the project as a specification plus an operating manual for an AI coding agent "
        "(integrity rules, task backlog, CI gates); reviewed and merged every pull request.",
    ]


def render() -> str:
    """The file text."""
    lines = [
        "# CV bullets (draft, generated)",
        "",
        "Edit freely, but keep every number tied to a result file. Regenerate with "
        "`python scripts/cv_bullets.py` after results change. Do not add employer names or "
        "claims about companies here.",
        "",
    ]
    lines += [f"- {b}" for b in bullets()]
    return "\n".join(lines) + "\n"


CV_SOURCE = ROOT / "site_content" / "profile_cv.md"
SITE = "https://jashd12.github.io/forecast-arena/recruiters.html"
#: T544: one-page CV texts for full-time ML / AI engineer roles (owner answer 2026-12-15).
CV_OUT = {
    "india": ROOT / "docs" / "owner" / "cv-ml-engineer-india.md",
    "germany": ROOT / "docs" / "owner" / "cv-ml-engineer-germany.md",
}


def cv_sections(text: str) -> dict[str, str]:
    """The owner's CV text split by `## ` headings; the lead text is under the key ''."""
    out: dict[str, list[str]] = {"": []}
    key = ""
    for line in text.splitlines():
        if line.startswith("## "):
            key = line[3:].strip()
            out[key] = []
        else:
            out[key].append(line)
    return {k: "\n".join(v).strip() for k, v in out.items()}


def project_lines() -> list[str]:
    """Three project lines with one number each, read from result files (I5)."""
    bat = _res("lab-decision-value-r1.json")["metrics"]["battery / model_risk"]
    sql = _res("lab-sql-analyst-r1.json")["metrics"]["api"]
    who = json.loads((ROOT / "docs" / "data" / "authorship.json").read_text(encoding="utf-8"))
    return [
        "Priced a day-ahead electricity price forecast in euros: a home battery scheduled on it "
        f"saves {bat['saving_eur_year']:.0f} EUR a year in a backtest ({bat['capture_pct']}% of "
        "perfect foresight; LightGBM quantile models, day-block bootstrap intervals).",
        "Specified an append-only, hash-chained forecast ledger and an as-of data gateway, so no "
        "forecast can be written after its question locks; specified, reviewed and merged "
        f"{who['pull_requests_merged']} pull requests, with the code written by AI coding agents "
        "under integrity rules enforced in CI.",
        "Evaluated LLM agents against the classical model with pre-registered, paired tests and "
        f"published the negative results; a read-only SQL analyst reached {sql['correct']}/"
        f"{sql['n']} execution accuracy.",
    ]


def render_cv(country: str) -> str:
    """A one-page CV draft for an ML / AI engineer role: experience first, the project in three
    lines. Text other than the project lines is the owner's own, copied from profile_cv.md."""
    secs = cv_sections(CV_SOURCE.read_text(encoding="utf-8"))
    lead = secs[""].splitlines()[0]
    out = [
        f"# Jashdeep Singh · ML / AI engineer ({country.title()}, draft, generated)",
        "",
        "Generated by `python scripts/cv_bullets.py` from `site_content/profile_cv.md` and the "
        "result files. Edit the source file, not this one. Add phone, email and links yourself.",
        "",
        lead,
        "",
        "## Work experience",
        "",
        secs["Work experience"],
        "",
        "## Project: Forecast Arena (live ML benchmark, 2026)",
        "",
        *[f"- {line}" for line in project_lines()],
        f"- Recruiter page with evidence: {SITE}",
        "",
    ]
    achievements = ["## Achievements", "", secs["Achievements"], ""]
    if country == "india":  # the India draft puts the algorithm contests before the skills
        out += achievements
    out += ["## Technical skills", "", secs["Technical skills"], ""]
    out += ["## Education", "", secs["Education"], ""]
    if country == "germany":
        out += [*achievements, "## Languages", "", secs["Languages"], ""]
    return "\n".join(out).rstrip() + "\n"


def outputs() -> dict[Path, str]:
    """Every file this script writes, with its text."""
    return {OUT: render(), **{path: render_cv(c) for c, path in CV_OUT.items()}}


def main() -> int:
    """Write the files, or with --check compare them."""
    files = outputs()
    if "--check" in sys.argv:
        stale = [p for p, t in files.items() if not p.is_file() or p.read_text("utf-8") != t]
        print(
            "cv files are stale: " + ", ".join(p.name for p in stale)
            if stale
            else "cv files up to date"
        )
        return 1 if stale else 0
    for path, text in files.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        print(f"wrote {path.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
