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
    assert imp["paired"], "the improvement round has gate rows"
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
        "Designed an append-only, hash-chained forecast ledger and an as-of data gateway so no "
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


def main() -> int:
    """Write the file, or with --check compare it."""
    text = render()
    if "--check" in sys.argv:
        ok = OUT.is_file() and OUT.read_text(encoding="utf-8") == text
        print("cv bullets up to date" if ok else "cv bullets are stale")
        return 0 if ok else 1
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(text, encoding="utf-8")
    print(f"wrote {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
