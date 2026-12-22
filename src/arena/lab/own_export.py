"""The training files of `llm_own` (T444b): corpus, SFT, RL, validation and the frozen test file.

Built from replayed items (`GoldenItem`) and the `ml` probability each one would have had on its
morning. Every guard is a function from `own_dataset`, so the tests and the export share it: whole
batch days per split, no frozen-test day in train or validation, nothing on or after a cut. An item
without an `ml` probability is dropped and counted, never given a stand-in value (I6).
"""

from __future__ import annotations

import gzip
import hashlib
import json
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

from arena.evals.golden import GoldenItem
from arena.forecasters.own import own_features as feat
from arena.lab import own_corpus
from arena.lab.own_dataset import Example, assert_no_leak, hard_case_weight, split_by_days

FILES = ("corpus", "sft", "val", "rl", "test")


@dataclass(frozen=True)
class Export:
    """The rows of each file and what was dropped, ready to write."""

    rows: dict[str, list[dict[str, Any]]]
    dropped: dict[str, int]
    windows: dict[str, Any]


def _estimate(item: GoldenItem) -> dict[str, Any] | None:
    from arena.agent.quant import numeric_estimate

    try:
        return numeric_estimate(item.question, item.context)
    except (ValueError, KeyError, IndexError, TypeError):
        return None  # no reference estimate for this topic or template


def row_of(item: GoldenItem, p_ml: float, features: feat.Features) -> dict[str, Any]:
    """One example: the prompt the live forecaster will see, the outcome and its sample weight."""
    q = item.question
    prompt = feat.build_prompt(
        q,
        item.context,
        item.asof,
        p_ml=p_ml,
        base_rate=item.base_rate,
        estimate=_estimate(item),
        features=features,
    )
    return {
        "id": q.question_id,
        "domain": q.domain,
        "template": q.template,
        "batch_date": q.batch_date.isoformat(),
        "prompt": prompt,
        "outcome": item.outcome,
        "p_ml": round(p_ml, 6),
        "base_rate": item.base_rate,
        "weight": hard_case_weight(p_ml, item.outcome),
    }


def build_export(  # noqa: PLR0913
    history: Sequence[GoldenItem],
    frozen_test: Sequence[GoldenItem],
    p_ml: Mapping[str, float],
    *,
    val_start: date,
    test_start: date,
    docs: Sequence[Path] = (),
    features: feat.Features = feat.TRAIN_FEATURES,
    excluded_days: frozenset[date] = frozenset(),
    augment: Callable[[Sequence[GoldenItem]], Any] | None = None,
) -> Export:
    """Split the history by whole days and write the five files' rows.

    `frozen_test` are the comparison sets of all agents: scored once, never trained on, and their
    days (plus `excluded_days`, the days of the unsampled rest of those files) are removed from
    train and validation. History on or after `test_start` is not used.
    """
    test_ids = {i.question.question_id for i in frozen_test}
    test_days = frozenset(i.question.batch_date for i in frozen_test) | excluded_days
    pool = [
        i
        for i in history
        if i.question.batch_date < test_start and i.question.question_id not in test_ids
    ]
    have = [i for i in pool if i.question.question_id in p_ml]
    extra = augment(have) if augment is not None else None
    if extra is not None:
        p_ml = {**p_ml, **extra.p_ml}
        have = have + extra.items
    by_id = {i.question.question_id: i for i in have}
    examples = [
        Example(
            i.question.question_id,
            i.question.domain,
            i.question.template,
            i.question.batch_date,
            i.outcome,
            p_ml[i.question.question_id],
            i.base_rate,
        )
        for i in have
    ]
    splits = split_by_days(
        examples, val_start=val_start, test_start=test_start, test_days_excluded=test_days
    )
    assert_no_leak(splits)

    def rows(part: Sequence[Example]) -> list[dict[str, Any]]:
        return [
            row_of(by_id[e.question_id], e.p_ml, features)
            for e in sorted(part, key=lambda e: (e.batch_date, e.question_id))
        ]

    sft = rows(splits.train)
    corpus_items = sorted(
        (by_id[e.question_id] for e in splits.train),
        key=lambda i: (i.question.batch_date, i.question.question_id),
    )
    texts = own_corpus.build_corpus(corpus_items, val_start, docs)
    test_rows = [
        row_of(i, p_ml[i.question.question_id], features)
        for i in sorted(frozen_test, key=lambda i: (i.question.batch_date, i.question.question_id))
        if i.question.question_id in p_ml
    ]
    out = {
        "corpus": [{"text": t} for t in texts],
        "sft": sft,
        "val": rows(splits.val),
        "rl": [r for r in sft if r["weight"] > 1.0],
        "test": test_rows,
    }
    dropped = {
        "history_without_ml": len(pool) - len(have),
        "test_without_ml": len(frozen_test) - len(test_rows),
    }
    if extra is not None:
        dropped["history_without_ml"] = len(pool) - len(have) + len(extra.items)
        dropped["augmented_rows"] = len(extra.items)
        dropped.update({f"augment_skipped_{k}": v for k, v in extra.skipped.items()})
    windows = {
        "val_start": val_start.isoformat(),
        "test_start": test_start.isoformat(),
        "train_days": len({e.batch_date for e in splits.train}),
        "val_days": len({e.batch_date for e in splits.val}),
        "test_days_excluded": len(test_days),
    }
    return Export(out, dropped, windows)


def write_all(
    exp: Export, out_dir: Path, features: feat.Features = feat.TRAIN_FEATURES
) -> dict[str, Any]:
    """Write `<name>.jsonl.gz` (deterministic) and `manifest.json` atomically; return it."""
    out_dir.mkdir(parents=True, exist_ok=True)
    files: dict[str, Any] = {}
    for name in FILES:
        body = "".join(
            json.dumps(r, sort_keys=True, ensure_ascii=False) + "\n" for r in exp.rows[name]
        ).encode()
        path = out_dir / f"{name}.jsonl.gz"
        tmp = path.with_suffix(".tmp")
        tmp.write_bytes(gzip.compress(body, 9, mtime=0))
        tmp.replace(path)
        files[name] = {"rows": len(exp.rows[name]), "sha256": hashlib.sha256(body).hexdigest()}
    manifest = {
        "features_revision": feat.FEATURES_REVISION,
        "features": features.__dict__,
        "files": files,
        "dropped": exp.dropped,
        "windows": exp.windows,
        "note": "replay and frozen test sets: evaluation data, never a live score (I4)",
    }
    tmp = out_dir / "manifest.tmp"
    tmp.write_text(json.dumps(manifest, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    tmp.replace(out_dir / "manifest.json")
    return manifest


def read_rows(path: Path) -> list[dict[str, Any]]:
    """Read one of the files back (what the notebooks do)."""
    text = gzip.decompress(path.read_bytes()).decode("utf-8")
    return [json.loads(line) for line in text.splitlines() if line.strip()]
