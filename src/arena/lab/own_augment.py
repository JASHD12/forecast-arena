"""Threshold augmentation of the `llm_own` training rows (T444c).

Each replayed "big move" question (crypto and currencies: |log return| > threshold) can be asked at
other thresholds the same morning. The extra thresholds are drawn from the `ml` model's own
distribution (published as `dist`, T431), never from the outcome, and with a seed, so the set is
reproducible and not chosen with hindsight. The outcome is repriced from the value the day actually
had; the `ml` probability at the new threshold comes from the same distribution formula the site
uses (`arena.lab.estimates`). Synthetic rows keep the batch day of their source, so the whole-day
splits and leak guards apply to them unchanged. Topics without a plain threshold in the question
text (power, weather) and items without a distribution or a realised value are skipped and counted
(I6), never filled in. Training data only: nothing here is a forecast of record (I1, I4).
"""

from __future__ import annotations

import zlib
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Any

from scipy.stats import t as student_t

from arena.evals.golden import GoldenItem
from arena.lab.estimates import prob_abs_move
from arena.lab.estimates_eval import realised
from arena.lab.own_dataset import threshold_levels

#: the two-sided "|log return| > threshold" template of each topic
TEMPLATES = {"crypto": "bigmove", "markets": "absmove_gt"}
#: exceedance probabilities of |return|: the grid the thresholds are drawn from
EXCEEDANCE = (0.9, 0.8, 0.7, 0.6, 0.5, 0.4, 0.3, 0.2, 0.1, 0.05)
SUFFIX = "~t"


@dataclass(frozen=True)
class Augmented:
    """The synthetic items, their `ml` probabilities and what was skipped (and why)."""

    items: list[GoldenItem]
    p_ml: dict[str, float]
    skipped: dict[str, int]


def dist_quantile(dist: Mapping[str, Any], exceedance: float) -> float:
    """The |return| threshold with P(|r| > x) = `exceedance` under the Student-t return model."""
    if dist.get("kind") != "student_t_return":
        raise ValueError("only a return distribution has an absolute-move quantile")
    if not 0.0 < exceedance < 1.0:
        raise ValueError("exceedance must be in (0, 1)")
    return float(dist["scale"]) * float(student_t.ppf(1.0 - exceedance / 2.0, float(dist["dof"])))


def _round_for(domain: str, x: float) -> float:
    """Crypto thresholds are rounded to 0.001 as in the question, currencies to 4 decimals."""
    return round(x, 3 if domain == "crypto" else 4)


def retext(domain: str, text: str, old: float, new: float) -> str | None:
    """The question text with the threshold replaced, or None if the old one is not found."""
    if domain == "crypto":
        a, b = f"{old * 100:.1f} %", f"{new * 100:.1f} %"
    else:
        a, b = f"{old:.4f}", f"{new:.4f}"
    return text.replace(a, b) if a in text and a != b else None


def thresholds(
    question_id: str, dist: Mapping[str, Any], domain: str, seed: int, k: int
) -> list[float]:
    """Up to `k` thresholds from the model's own distribution; no outcome is an input."""
    cand = [_round_for(domain, dist_quantile(dist, e)) for e in EXCEEDANCE]
    cand = [x for x in cand if x > 0]
    return threshold_levels(cand, zlib.crc32(question_id.encode()) ^ seed, k)


def augment(
    items: Sequence[GoldenItem],
    dists: Mapping[str, Mapping[str, Any]],
    *,
    seed: int = 0,
    k: int = 3,
) -> Augmented:
    """Extra-threshold copies of big-move items with a distribution and a realised value."""
    out: list[GoldenItem] = []
    probs: dict[str, float] = {}
    skipped = {"other_template": 0, "no_dist": 0, "no_realised": 0, "no_text_match": 0}
    for it in items:
        q = it.question
        if TEMPLATES.get(q.domain) != q.template or q.threshold is None:
            skipped["other_template"] += 1
            continue
        dist = dists.get(q.question_id)
        if dist is None or dist.get("kind") != "student_t_return":
            skipped["no_dist"] += 1
            continue
        value = None if it.resolution is None else realised(q, dist, it.resolution)
        if value is None:
            skipped["no_realised"] += 1
            continue
        for j, x in enumerate(thresholds(q.question_id, dist, q.domain, seed, k)):
            if x == q.threshold:
                continue  # the original row already asks it
            text = retext(q.domain, q.text, q.threshold, x)
            if text is None:
                skipped["no_text_match"] += 1
                continue
            qid = f"{q.question_id}{SUFFIX}{j}"
            # model_copy skips validation on purpose: the id is a derived row key, not a ledger id
            syn = q.model_copy(update={"question_id": qid, "threshold": x, "text": text})
            out.append(replace(it, question=syn, outcome=int(abs(value) > x), base_rate=None))
            probs[qid] = float(prob_abs_move(dist, x))
    return Augmented(out, probs, skipped)


def make_hook(
    dists: Mapping[str, Mapping[str, Any]], *, seed: int = 0, k: int = 3
) -> Callable[[Sequence[GoldenItem]], Augmented]:
    """The callable `own_export.build_export` takes as `augment`."""
    return lambda items: augment(items, dists, seed=seed, k=k)
