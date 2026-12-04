"""Retrain the LightGBM power model on a cloud worker and write a versioned registry entry (T491).

Evaluation only (SPEC 17, I4, I8): the job trains a challenger and the live-family champion on the
same cut, scores both on the same held-out window, and writes the artefact, the metrics and a card
under `models/ml_power/<train_end>/`. It never promotes anything and never touches the ledger.
The verdict in the metrics file is a record, not an action.
"""

from __future__ import annotations

import hashlib
import io
import json
import time
from collections.abc import Callable
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Protocol

import joblib
import numpy as np

from arena.domains.power import PowerDomain
from arena.forecasters import ml_power
from arena.forecasters.ml_power import CONTEXT_DAYS, QUANTILES, PowerModel, training_rows
from arena.forecasters.ml_power_lgbm import pinball_loss, train_lgbm

PREFIX = "models/ml_power"
SEED = 0


class ObjectStore(Protocol):
    """Where the registry entry goes (a folder locally, an S3 prefix in the cloud)."""

    def put(self, key: str, data: bytes) -> None: ...


class LocalStore:
    """Writes under a folder; used by tests and by `--out DIR`."""

    def __init__(self, root: Path) -> None:
        self.root = root

    def put(self, key: str, data: bytes) -> None:
        """Write `data` at `root/key`."""
        path = self.root / key
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)


class S3Store:
    """Writes under one bucket (boto3 comes from the runtime or the image)."""

    def __init__(self, bucket: str, client: Any | None = None) -> None:
        if client is None:
            import boto3

            client = boto3.client("s3")
        self.bucket, self.client = bucket, client

    def put(self, key: str, data: bytes) -> None:
        """Upload `data` to `key`."""
        self.client.put_object(Bucket=self.bucket, Key=key, Body=data)


def holdout_loss(
    model: PowerModel, daily: dict[date, list[float]], first: date, last: date
) -> float:
    """Mean pinball loss of the daily-mean quantiles over every target day in [first, last]."""
    x, ys, targets = training_rows(daily, first, last)
    if not targets:
        raise ValueError("empty held-out window")
    losses = [
        pinball_loss(ys["mean"], np.asarray([m.predict(x)]).reshape(-1), q)
        for q, m in zip(QUANTILES, model.models["mean"], strict=True)
    ]
    return float(np.mean(losses))


def retrain(
    domain: PowerDomain,
    train_end: date,
    *,
    holdout_days: int = 28,
    n_trials: int = 10,
    seed: int = SEED,
    timer: Callable[[], float] = time.perf_counter,
) -> tuple[PowerModel, dict[str, Any]]:
    """Fit the challenger and the champion on data before the held-out window; score both on it.

    Returns the challenger and a metrics dict (versions, window, losses, seconds, verdict).
    """
    cut = train_end - timedelta(days=holdout_days)
    first = cut + timedelta(days=1)
    daily = {d: v for d, v in domain.all_days().items() if d <= train_end}
    t0 = timer()
    cand = train_lgbm(domain, cut, n_trials=n_trials, folds=1, seed=seed)
    seconds = round(timer() - t0, 3)
    champ = ml_power.train(domain, cut, folds=1)
    lc = holdout_loss(cand, daily, first, train_end)
    lh = holdout_loss(champ, daily, first, train_end)
    metrics = {
        "kind": "aws-retrain",
        "label": "evaluation, not a live score",
        "candidate_version": cand.version,
        "champion_version": champ.version,
        "train_cut": cut.isoformat(),
        "holdout_first": first.isoformat(),
        "holdout_last": train_end.isoformat(),
        "context_days": CONTEXT_DAYS,
        "n_train": cand.n_train,
        "n_holdout": len(training_rows(daily, first, train_end)[2]),
        "pinball_candidate": round(lc, 6),
        "pinball_champion": round(lh, 6),
        "candidate_not_worse": bool(lc <= lh),
        "train_seconds": seconds,
        "seed": seed,
        "n_trials": n_trials,
        "promoted": False,
    }
    return cand, metrics


def write_entry(
    store: ObjectStore, model: PowerModel, metrics: dict[str, Any], *, prefix: str = PREFIX
) -> str:
    """Store the artefact, metrics and card under `prefix/<train_end>/`; returns the key folder."""
    folder = f"{prefix}/{metrics['holdout_last']}"
    buf = io.BytesIO()
    joblib.dump(model, buf, compress=("xz", 9))
    blob = buf.getvalue()
    metrics = {
        **metrics,
        "artefact_sha256": hashlib.sha256(blob).hexdigest(),
        "artefact_bytes": len(blob),
    }
    card = (
        f"# {metrics['candidate_version']} (evaluation, not a live score)\n\n"
        f"Held-out window {metrics['holdout_first']} to {metrics['holdout_last']}, "
        f"{metrics['n_holdout']} target days. Mean pinball loss: candidate "
        f"{metrics['pinball_candidate']}, champion {metrics['pinball_champion']}. "
        "Recorded only; nothing was promoted.\n"
    )
    store.put(f"{folder}/model.joblib", blob)
    store.put(
        f"{folder}/metrics.json", (json.dumps(metrics, indent=2, sort_keys=True) + "\n").encode()
    )
    store.put(f"{folder}/card.md", card.encode())
    return folder
