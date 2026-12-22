"""The two what-if tools (T626): another threshold for one electricity question, and which limit
breaks first when the daily questions grow. Every number comes from the ledger, a committed result
file, a workflow file or a dated provider limit; the script `what_if.js` only moves the slider."""

from __future__ import annotations

import json
import math
import re
from collections.abc import Mapping
from datetime import datetime
from pathlib import Path
from typing import Any

from arena.config import Settings
from arena.lab.estimates import prob_above, prob_below
from arena.ledger import Ledger
from arena.models import Forecast, Question, RunManifest
from arena.scoring.core import Record

#: A probability at the published threshold must equal the published one this closely.
TOLERANCE = 0.001
#: docs.github.com, GitHub Pages limits, read 2026-12-22 (docs/SOURCES.md).
PAGES_LIMIT_BYTES = 1_000_000_000
STEPS = (1, 10, 100)


# ---- a) another threshold -----------------------------------------------------------------------


def _nice(x: float) -> float:
    """The largest of 1, 2 or 5 times a power of ten that is not above `x`."""
    base = 10.0 ** math.floor(math.log10(x))
    return next(m * base for m in (5, 2, 1) if m * base <= x * (1 + 1e-9))


def threshold_tool(
    q: Question, forecasts: list[Forecast], gate: Mapping[str, str]
) -> dict[str, Any] | None:
    """The section of one question page: `{"closed": True}` where the check of estimates failed for
    the topic, None where no distribution was published or it does not give the published number."""
    ml = next((f for f in forecasts if f.forecaster_id == "ml"), None)
    dist = None if ml is None else ml.meta.get("dist")
    if ml is None or not isinstance(dist, dict):
        return None
    if gate.get(q.domain) == "not met":
        return {"closed": True}
    if dist.get("kind") != "quantiles" or q.threshold is None:
        return None
    below = q.comparator == "lt"
    prob = prob_below if below else prob_above
    if abs(prob(dist, q.threshold) - ml.probability) > TOLERANCE:
        return None
    low, high = min(*dist["values"], q.threshold), max(*dist["values"], q.threshold)
    if not high > low:
        return None
    coarse, fine = _nice((high - low) / 6), _nice((high - low) / 100)
    rows = [round(q.threshold + k * coarse, 6) for k in (-2, -1, 0, 1, 2)]
    return {
        "closed": False,
        "below": below,
        "unit": q.unit,
        "published": ml.probability,
        "rows": [{"threshold": t, "p": prob(dist, t), "real": k == 2} for k, t in enumerate(rows)],
        "script": {
            "dist": dist,
            "threshold": q.threshold,
            "step": fine,
            "from": math.floor((low - q.threshold) / fine),
            "to": math.ceil((high - q.threshold) / fine),
            "below": below,
        },
    }


# ---- b) more load -------------------------------------------------------------------------------


def _json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}


def _job_minutes(root: Path, workflow: str) -> int | None:
    """The time limit of the workflow's longest job, or None where the file is not in the build."""
    path = root / ".github" / "workflows" / f"{workflow}.yml"
    if not path.is_file():
        return None
    found = re.findall(r"^    timeout-minutes: (\d+)", path.read_text(encoding="utf-8"), re.M)
    return max(map(int, found), default=None)


def _forecast_runs(ledger: Ledger) -> list[RunManifest]:
    """The real morning runs of the newest batch whose forecasts used an LLM."""
    runs: list[RunManifest] = []
    for rel in ledger.list_files("runs"):
        if "-morning-" not in rel:
            continue
        run = ledger.read_json(rel)
        if isinstance(run, RunManifest) and not run.dry_run and run.llm_usage.get("requests"):
            runs.append(run)
    newest = max((r.batch_date for r in runs), default=None)
    return sorted((r for r in runs if r.batch_date == newest), key=lambda r: r.started_at)


def load_table(
    ledger: Ledger, rec: Record, site_bytes: int, results: Path, root: Path
) -> dict[str, Any] | None:
    """Each limit with the value now, the factor at which it breaks and the fix, first to break
    first. None while no morning run has used an LLM."""
    runs = _forecast_runs(ledger)
    if not runs:
        return None
    day = runs[0].batch_date
    todays = [q for q in rec.questions.values() if q.batch_date == day]
    if not todays:
        return None
    rows = _run_rows(runs, min(q.lock_time for q in todays), _job_minutes(root, "morning"))
    rows.append(
        _row("Size of the published site", site_bytes / 1e6, PAGES_LIMIT_BYTES / 1e6, "MB",
             "Keep the pages of old days as a downloadable archive.",
             "this build, against the size limit of GitHub Pages; "
             "the site also grows with every day at today's load"),
    )  # fmt: skip
    timing, minutes = _json(results / "ledger-timing-r1.json"), _job_minutes(root, "resolve")
    if timing and minutes:
        measured = int(timing["ledger"]["questions"])
        grown = len(rec.questions) / measured
        where = f"measured with {measured:,} questions, scaled to {len(rec.questions):,}"
        for name, key, fix in (
            ("Building the site", "site_build", "Render the pages of a sealed day only once."),
            ("Checking the whole ledger", "verify_chain", "Remember the result per sealed day."),
        ):
            seconds = float(timing["seconds"][key]) * grown
            rows.append(
                _row(name, seconds, minutes * 60, "s", fix, f"{where}; the job stops at the limit")
            )
    cells = _json(results / "serve-load-r1.json").get("cells") or []
    single = next((c for c in cells if c["mode"] == "single" and c["clients"] == 1), None)
    if single:
        rows.append(
            _row("Prediction API, one process", len(todays) / float(single["calls_per_s"]), 86_400,
                 "s", "Start more processes.",
                 "every question of the day asked once, in seconds of a day"),
        )  # fmt: skip
    return {
        "day": day.isoformat(),
        "questions": len(todays),
        "steps": STEPS,
        "rows": sorted(rows, key=lambda r: r["factor"]),
    }


def _run_rows(runs: list[RunManifest], lock: datetime, minutes: int | None) -> list[dict[str, Any]]:
    tokens = sum(n for r in runs for k, n in r.llm_usage.items() if k.endswith("_tokens"))
    start = runs[0].started_at
    longest = max((r.ended_at - r.started_at).total_seconds() / 60 for r in runs)
    busy = sum((r.ended_at - r.started_at).total_seconds() / 60 for r in runs)
    cap = Settings.model_fields["llm_max_tokens_per_day"].default
    rows = [
        _row("Daily token cap", tokens, cap, "tokens",
             "Keep the daily sample of questions for the AI forecasters fixed.",
             "tokens of the morning run; above the cap the forecaster records a skip"),
        _row(f"The {lock:%H:%M} UTC lock", busy, (lock - start).total_seconds() / 60, "min",
             "Ask the model about several questions at the same time.",
             "forecasting time, against the time from its start to the lock"),
    ]  # fmt: skip
    if minutes:
        rows.append(
            _row("Time limit of the morning job", longest, minutes, "min",
                 "Split the work over several jobs.",
                 "longest run, against the limit in its workflow file"),
        )  # fmt: skip
    return rows


def _row(  # one line of the table
    name: str, now: float, limit: float, unit: str, fix: str, basis: str
) -> dict[str, Any]:
    return {
        "name": name,
        "now": now,
        "limit": limit,
        "unit": unit,
        "factor": limit / now if now else math.inf,
        "fix": fix,
        "basis": basis,
    }
