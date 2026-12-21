"""The "What a forecast is worth in euros" page (decision-value-r1): context from the result file.

Every number comes from `evals/results/lab-decision-value-r1.json` (I5); the demo reads the
per-day data file that the same backtest wrote. Returns None when either file is missing (the
Docker image has no `evals/`), and the page is then not built.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[3]
RESULT = "evals/results/lab-decision-value-r1.json"
DAYS = "evals/decision/decision-value-r1-days.json"
SCENARIO_TEXT = {
    "ev": "an electric car (11 kW, 20 kWh, charging between 00:00 and 07:00)",
    "battery": "a home battery (10 kWh, 5 kW, 90% round trip, empty at both day boundaries)",
    "heatpump": "a heat pump (one 3-hour block of 2 kW between 08:00 and 17:00)",
}


def load_page(root: Path = REPO_ROOT) -> dict[str, Any] | None:
    """Rows and sentences for the page, or None if the result or the day file is missing."""
    res, days = root / RESULT, root / DAYS
    if not res.is_file() or not days.is_file():
        return None
    r = json.loads(res.read_text(encoding="utf-8"))
    m = r["metrics"]
    rows = []
    for key, text in SCENARIO_TEXT.items():
        risk, pers, orc = m[f"{key} / model_risk"], m[f"{key} / persistence"], m[f"{key} / oracle"]
        rows.append(
            {
                "key": key,
                "text": text,
                "saving": risk["saving_eur_year"],
                "ci": risk["saving_ci"],
                "vs_yesterday": risk["vs_persistence_eur_year"],
                "vs_yesterday_ci": risk["vs_persistence_ci"],
                "capture": risk["capture_pct"],
                "yesterday_saving": pers["saving_eur_year"],
                "oracle_saving": orc["saving_eur_year"],
                "n": risk["n"],
            }
        )
    prof = {k.split(" / ")[1]: v for k, v in m.items() if k.startswith("profile / ")}
    return {
        "tsfm": load_tsfm(root),
        "rows": rows,
        "profile": prof,
        "created": r["created_at"],
        "notes": r["notes"],
        "limits": r["limits"],
        "days_file": "data/decision-value-r1-days.json",
        "days_source": days,
    }


TSFM_FILES = ("tsfm-own-r1.bin", "tsfm-own-r1.json", "tsfm-history.json")
TSFM_RESULT = "evals/results/lab-tsfm-own-r1.json"


def load_tsfm(root: Path = REPO_ROOT) -> dict[str, Any] | None:
    """The in-browser transformer: file list and the numbers shown beside it, or None."""
    files = [root / "evals" / "tsfm" / f for f in TSFM_FILES]
    res = root / TSFM_RESULT
    if not res.is_file() or not all(f.is_file() for f in files):
        return None
    m = json.loads(res.read_text(encoding="utf-8"))["metrics"]
    own, lgbm = m["profile / tsfm_own"], m["profile / lightgbm"]
    return {
        "files": {f.name: f for f in files},
        "scenarios": [
            {
                "key": key,
                "assumption": assumption,
                "baseline": m[f"{key} / model_risk (lightgbm)"],
                "challenger": m[f"{key} / model_risk (tsfm_own)"],
                "paired": m[f"{key} / tsfm_own minus lightgbm"],
            }
            for key, assumption in SCENARIO_TEXT.items()
            if f"{key} / tsfm_own minus lightgbm" in m
        ],
        "pinball": own["profile_pinball"],
        "pinball_lightgbm": lgbm["profile_pinball"],
        "params": m["tsfm_own / size"]["params"],
        "bytes": files[0].stat().st_size,
        "n": own["n"],
    }
