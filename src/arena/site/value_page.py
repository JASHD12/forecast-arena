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
    "battery": "a home battery (10 kWh, 5 kW, 90 percent round trip, one cycle a day)",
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
        "rows": rows,
        "profile": prof,
        "created": r["created_at"],
        "notes": r["notes"],
        "limits": r["limits"],
        "days_file": "data/decision-value-r1-days.json",
        "days_source": days,
    }
