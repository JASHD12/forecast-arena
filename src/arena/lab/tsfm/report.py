"""The whole tsfm-own-r1 study and its result file (T514)."""

from __future__ import annotations

import hashlib
from collections.abc import Mapping, Sequence
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import torch

from arena.backtest import decision_value as dv
from arena.lab.results import LabResult
from arena.lab.tsfm import evaluate as ev
from arena.lab.tsfm import train as T


def study(
    days: Mapping[date, Sequence[float]],
    *,
    seeds: Sequence[int],
    depth: int,
    weights_out: Path | None,
    val: tuple[date, date],
    test: tuple[date, date],
    stages: Sequence[T.Stage] = T.STAGES,
    retrain_days: int = 91,
) -> dict[str, Any]:
    """Train one model per seed (first seed = headline), compare on the shared test days."""
    train_last = val[0] - timedelta(days=1)
    val_targets = dv.span(*val)
    lg_val = dv.predict_period(days, *val, retrain_days=retrain_days)
    lg_test = dv.predict_period(days, *test, retrain_days=retrain_days)
    runs: list[dict[str, Any]] = []
    for seed in seeds:
        model, rows, h = T.train_all(
            days,
            train_last=train_last,
            val_targets=val_targets,
            depth=depth,
            seed=seed,
            stages=stages,
        )
        cmp = ev.compare(
            days,
            lg_val,
            lg_test,
            ev.tsfm_preds(model, days, *val),
            ev.tsfm_preds(model, days, *test),
        )
        runs.append(
            {
                "seed": seed,
                "stages": rows,
                "weights_sha256": h,
                "params": model.n_params(),
                "minutes": round(sum(float(r["seconds"]) for r in rows) / 60, 2),
                **cmp,
            }
        )
        if weights_out is not None and seed == seeds[0]:
            weights_out.parent.mkdir(parents=True, exist_ok=True)
            torch.save(model.state_dict(), weights_out)
    return {"runs": runs, "depth": depth}


def to_lab_result(
    st: Mapping[str, Any],
    *,
    created_at: str,
    prereg_sha256: str,
    data_sha256: str,
    days_left_out: int,
) -> LabResult:
    """The result file: headline seed in the main rows, the other seeds as stability rows."""
    head = st["runs"][0]
    m = dict(head["metrics"])
    m["tsfm_own / size"] = {
        "params": head["params"],
        "train_minutes": head["minutes"],
        "n": head["test_days"],
    }
    for r in st["runs"][1:]:
        m[f"seed {r['seed']} / profile"] = r["metrics"]["profile / tsfm_own"]
        for k, v in r["metrics"].items():
            if k.endswith("tsfm_own minus lightgbm"):
                m[f"seed {r['seed']} / {k}"] = v
    ratio = ev.pinball_ratio(head["metrics"])
    notes = [
        "EVALUATION, not the live record (I4). Same splits as decision-value-r1; the test year "
        "was scored once.",
        f"Test days both arms can forecast: {head['test_days']} (the transformer needs 21 complete "
        f"days of context); {days_left_out} days with 23 or 25 hours are left out.",
        f"H-TS1 (pinball within 5% of LightGBM): ratio {ratio:.3f}, "
        + ("met." if ratio <= 1.05 else "not met."),
        "Stages: pretrain, mid-train, post-train; checkpoints chosen on validation days only. "
        "The corpus is one series (German hourly day-ahead prices), so pretraining is "
        "self-supervised next-day prediction on the train split, not a multi-source corpus.",
        "Weights sha256 (headline seed): " + head["weights_sha256"],
    ]
    return LabResult(
        experiment="tsfm-own-r1",
        title="Our own small transformer for day-ahead prices vs LightGBM (evaluation)",
        created_at=created_at,
        why=(
            "a model written and trained from scratch (nanoGPT-style, CPU only) shows what a "
            "gradient-boosting model is measured against; judged in pinball loss and in euros"
        ),
        prereg_sha256=prereg_sha256,
        dataset_sha256={"smard_4169_days": data_sha256, "weights": head["weights_sha256"]},
        metrics=m,
        notes=notes,
        limits=[
            "One series, one market, one test year; seeds are reported, not averaged away.",
            "A small model trained on CPU; no claim against established foundation models.",
            "Spot energy only, illustrative device parameters (see decision-value-r1).",
        ],
        card="docs/lab/tsfm-own-r1.md",
    )


def sha(path: Path) -> str:
    """sha256 of a file."""
    return hashlib.sha256(path.read_bytes()).hexdigest()
