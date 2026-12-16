"""Replay of a frozen test question through the fine-tuned model (T560; Space tab 2).

The Space shows one row of the fine-tuning set's test splits, runs the base model and the QLoRA
adapter on its prompt (one YES/NO logit pass each, through any `Scorer`), maps each margin with
that arm's Platt map, and puts the result next to the score recorded for that row in the
`lab-qlora-r1` run and the outcome.

A Platt map belongs to the runtime it was fitted on (brief trap 5). On the recorded runtime (4-bit
NF4 base, `nf4`) the maps are read back from the recorded validation scores (`p = sigmoid(a *
margin + b)` holds exactly on every unclipped row). On any other runtime (the Space runs `fp16`)
the maps come from one calibration run on the 552 validation rows on that runtime, recorded before
any test row is scored; until it exists the replay refuses. No map is ever fitted on test rows.
A model call that fails is returned as an error with no number (I6). Nothing here is a forecast
of record (I1, I4).
"""

from __future__ import annotations

import gzip
import json
import math
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from arena.forecasters.own.ft_runtime import Scorer, calibrated

LABEL = (
    "Evaluation replay of a frozen test question, not the live record and not a forecast. "
    "Research project, not advice."
)
ARMS = ("base_1_5b", "qlora_1_5b")
TEST_SPLITS = ("test_oct", "test_nov")
VALIDATION_FILE = "validation"  # data/validation.jsonl.gz of the fine-tuning set on the Hub
RECORDED_RUNTIME = "nf4"
CALIBRATION_RUN = "hf-space-calib-r1"


@dataclass(frozen=True)
class Row:
    """One test question of the fine-tuning set."""

    id: str
    split: str
    batch_date: str
    template: str
    system: str
    user: str
    outcome: int
    base_rate: float


def load_rows(folder: Path, splits: Iterable[str] = TEST_SPLITS) -> list[Row]:
    """Rows of `data/<split>.jsonl.gz` in a fine-tuning-set folder (the Hub repository layout)."""
    out: list[Row] = []
    for split in splits:
        with gzip.open(folder / "data" / f"{split}.jsonl.gz", "rt", encoding="utf-8") as fh:
            for line in fh:
                d = json.loads(line)
                out.append(
                    Row(
                        id=d["id"],
                        split=d["split"],
                        batch_date=d["batch_date"],
                        template=d["template"],
                        system=d["system"],
                        user=d["user"],
                        outcome=int(d["outcome"]),
                        base_rate=float(d["base_rate"]),
                    )
                )
    return out


def load_scores(path: Path) -> list[dict[str, Any]]:
    """The recorded per-row scores (`eval/scores_qlora_1_5b.jsonl` of the adapter repository)."""
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def _logit(p: float) -> float:
    return math.log(p / (1 - p))


def platt_from_scores(
    scores: Iterable[Mapping[str, Any]], variant: str, tol: float = 1e-9
) -> tuple[float, float]:
    """The Platt map the recorded run used for `variant`, read from its validation rows.

    Least squares of logit(p) on the margin over unclipped rows; refuses unless every row lies on
    the line (so this is a read-back of the map, not a new fit)."""
    pts = [
        (float(s["margin"]), _logit(float(s["p"])))
        for s in scores
        if s["variant"] == variant and s["split"] == "val" and 0.01 < float(s["p"]) < 0.99
    ]
    if len(pts) < 2:
        raise ValueError(f"no recorded validation scores for {variant!r}")
    n = len(pts)
    mx = sum(x for x, _ in pts) / n
    my = sum(y for _, y in pts) / n
    sxx = sum((x - mx) ** 2 for x, _ in pts)
    if sxx == 0:
        raise ValueError(f"recorded margins of {variant!r} do not vary")
    a = sum((x - mx) * (y - my) for x, y in pts) / sxx
    b = my - a * mx
    worst = max(abs(a * x + b - y) for x, y in pts)
    if worst > tol:
        raise ValueError(f"recorded scores of {variant!r} are not one Platt map (off by {worst})")
    return a, b


class NotCalibrated(RuntimeError):
    """This runtime has no Platt map of its own yet."""


def runtime_maps(
    runtime: str, scores: Iterable[Mapping[str, Any]], calibration: Mapping[str, Any] | None
) -> dict[str, tuple[float, float]]:
    """The Platt map of each arm for `runtime`: read back from the record on the recorded runtime,
    else the map of that runtime's own calibration run (never the recorded runtime's map)."""
    if runtime == RECORDED_RUNTIME:
        return {arm: platt_from_scores(scores, arm) for arm in ARMS}
    if not calibration or calibration.get("runtime") != runtime:
        raise NotCalibrated(
            f"No calibration for the {runtime} runtime yet: its Platt maps are fitted once on the "
            "552 validation rows on this runtime, and recorded, before any test row is scored. "
            "The map of the recorded 4-bit run does not apply here."
        )
    maps = calibration["maps"]
    return {arm: (float(maps[arm][0]), float(maps[arm][1])) for arm in ARMS}


def calibration_record(
    rows: Sequence[Row],
    margins: Sequence[Mapping[str, float]],
    fit: Callable[[Sequence[float], Sequence[float]], tuple[float, float]],
    meta: Mapping[str, Any],
) -> dict[str, Any]:
    """Fit each arm's Platt map on validation rows only and return the full record of the run.

    Refuses a test row, a margin that is not a number, an arm whose margins never vary (a model
    without weights), or a margin list of the wrong length: the record is either complete or not
    written."""
    if not rows or len(rows) != len(margins):
        raise ValueError("one margin pair per validation row is needed")
    for row, got in zip(rows, margins, strict=True):
        if row.split != "val":
            raise ValueError(f"{row.id} is a {row.split} row; maps are fitted on validation only")
        if not all(math.isfinite(float(got[arm])) for arm in ARMS):
            raise ValueError(f"{row.id}: a margin is not a number")
    for arm in ARMS:
        if len({float(m[arm]) for m in margins}) < 2:
            raise ValueError(f"every {arm} margin is the same: the model output is degenerate")
    outcomes = [row.outcome for row in rows]
    maps = {
        arm: [round(v, 6) for v in fit([float(m[arm]) for m in margins], outcomes)] for arm in ARMS
    }
    return {
        "schema": 1,
        "run": CALIBRATION_RUN,
        "what": (
            "Platt maps of the base model and the QLoRA adapter fitted on the validation rows on "
            "the Space's own runtime (brief trap 5), before any test row was scored there."
        ),
        **dict(meta),
        "n_rows": len(rows),
        "maps": maps,
        "rows": [
            {"id": row.id, "outcome": row.outcome, **{arm: float(m[arm]) for arm in ARMS}}
            for row, m in zip(rows, margins, strict=True)
        ],
    }


def recorded(scores: Iterable[Mapping[str, Any]]) -> dict[tuple[str, str], dict[str, Any]]:
    """Recorded scores by (variant, question id)."""
    return {(str(s["variant"]), str(s["id"])): dict(s) for s in scores}


def replay(
    row: Row,
    scorers: Mapping[str, Scorer],
    maps: Mapping[str, tuple[float, float]],
    record: Mapping[tuple[str, str], Mapping[str, Any]],
    *,
    user: str | None = None,
) -> dict[str, Any]:
    """Run every arm on `row` (or on an edited `user` text) and compare with the record.

    Each arm gives `probability` and `margin`, or `error` and no number. The recorded score is
    shown only for the unedited prompt; after an edit there is nothing recorded to compare."""
    prompt = row.user if user is None else user
    edited = prompt != row.user
    arms: dict[str, Any] = {}
    for arm in ARMS:
        if arm not in scorers:
            continue
        try:
            margin = float(scorers[arm].margin(row.system, prompt))
            if not math.isfinite(margin):
                raise ValueError("the model returned a margin that is not a number")
        # any model failure is shown as such, never as a number
        except Exception as exc:  # noqa: BLE001
            arms[arm] = {"error": f"{type(exc).__name__}: {exc}"}
            continue
        entry: dict[str, Any] = {
            "margin": round(margin, 4),
            "probability": round(calibrated(margin, maps[arm]), 4),
        }
        rec = record.get((arm, row.id))
        if rec is not None and not edited:
            entry["recorded_probability"] = round(float(rec["p"]), 4)
            entry["recorded_margin"] = float(rec["margin"])
            entry["difference"] = round(entry["probability"] - float(rec["p"]), 4)
        arms[arm] = entry
    return {
        "question_id": row.id,
        "split": row.split,
        "outcome": "YES" if row.outcome else "NO",
        "base_rate": round(row.base_rate, 4),
        "edited": edited,
        "arms": arms,
        "label": LABEL,
    }
