"""The forecaster selector of "Ask any question" (T430; lab/prereg/selector-r1.md).

For each question cell `(domain, template)` it learns, from resolved forecasts only, which
forecaster has the best shrunk Brier record, and either picks that forecaster (`select`) or blends
the answering forecasters with Hedge-style weights (`blend`). It is refitted for every batch day on
questions whose batch day is at least `LAG_DAYS` earlier, so no outcome of the day being answered,
or of a later day, is ever used (I3). Nothing here writes to the ledger.
"""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any

from arena.forecasters.bandit import LAG_DAYS, PRIOR_LOSS, hedge_eta
from arena.scoring.core import Record

K = 10  # shrinkage: pseudo-observations at the forecaster's domain mean
MIN_CELL = 10  # training forecasts a forecaster needs in a cell before the cell speaks for itself
COMBINERS = ("bandit_hedge", "ensemble")  # functions of the other forecasters, never in the pool
FALLBACK = "ml"
REFERENCE = "reference"  # the recomputed reference estimate (P2, power only)
CLIP = 0.01


@dataclass(frozen=True)
class Obs:
    """One resolved forecast of one question, with the cell it belongs to."""

    question_id: str
    forecaster_id: str
    domain: str
    template: str
    batch_date: date
    probability: float
    outcome: int


def observations(rec: Record, pool_exclude: Iterable[str] = COMBINERS) -> list[Obs]:
    """The record's resolved forecasts as observations (combiners left out)."""
    skip = set(pool_exclude)
    out = []
    for s in rec.scored:
        q = rec.questions.get(s.question_id)
        if q is None or s.forecaster_id in skip:
            continue
        out.append(
            Obs(
                s.question_id,
                s.forecaster_id,
                s.domain,
                q.template,
                s.batch_date,
                s.probability,
                s.outcome,
            )
        )
    return out


def _brier(p: float, y: int) -> float:
    p = min(max(p, CLIP), 1 - CLIP)
    return (p - y) ** 2


@dataclass
class Pick:
    """What the selector chose for one question and why."""

    forecaster: str
    probability: float
    level: str  # "cell", "domain" or "fallback"
    n: int
    shrunk_brier: float | None


@dataclass
class SelectorModel:
    """Sums of Brier losses per cell and per domain, fitted from observations."""

    cell: dict[tuple[str, str], dict[str, list[float]]] = field(default_factory=dict)
    domain: dict[str, dict[str, list[float]]] = field(default_factory=dict)
    cell_questions: dict[tuple[str, str], set[str]] = field(default_factory=dict)
    rounds: int = 0

    def shrunk(self, f: str, domain: str, template: str) -> tuple[float, int, str] | None:
        """(shrunk Brier, n, level) for a forecaster in a cell, or None when it has no record."""
        dstat = self.domain.get(domain, {}).get(f)
        if not dstat or dstat[1] == 0:
            return None
        prior = dstat[0] / dstat[1]
        cstat = self.cell.get((domain, template), {}).get(f)
        if cstat and cstat[1] >= MIN_CELL:
            return (cstat[0] + K * prior) / (cstat[1] + K), int(cstat[1]), "cell"
        return (dstat[0] + K * PRIOR_LOSS) / (dstat[1] + K), int(dstat[1]), "domain"

    def ranking(
        self, domain: str, template: str, pool: Sequence[str] | None = None
    ) -> list[dict[str, Any]]:
        """Forecasters of the pool with a record, best (lowest shrunk Brier) first."""
        names = pool if pool is not None else sorted(self.domain.get(domain, {}))
        rows = []
        for f in names:
            sh = self.shrunk(f, domain, template)
            if sh is not None:
                rows.append(
                    {"forecaster": f, "shrunk_brier": round(sh[0], 4), "n": sh[1], "level": sh[2]}
                )
        return sorted(rows, key=lambda r: (r["shrunk_brier"], r["forecaster"]))

    def select(self, domain: str, template: str, answers: Mapping[str, float]) -> Pick | None:
        """The best-recorded forecaster among those that answered; `ml` if none has a record."""
        best: tuple[float, str, int, str] | None = None
        for f in sorted(answers):
            sh = self.shrunk(f, domain, template)
            if sh is not None and (best is None or sh[0] < best[0]):
                best = (sh[0], f, sh[1], sh[2])
        if best is not None:
            return Pick(best[1], answers[best[1]], best[3], best[2], round(best[0], 4))
        if FALLBACK in answers:
            return Pick(FALLBACK, answers[FALLBACK], "fallback", 0, None)
        return None

    def blend(self, domain: str, template: str, answers: Mapping[str, float]) -> float | None:
        """Hedge-weighted mean of the answering forecasters (equal weights with no record)."""
        names = sorted(answers)
        if not names:
            return None
        n_eff = max(len(self.cell_questions.get((domain, template), ())), 1)
        eta = hedge_eta(max(self.rounds, 1), max(len(self.domain.get(domain, {})), 2))
        loss: dict[str, float] = {}
        for f in names:
            sh = self.shrunk(f, domain, template)
            loss[f] = (sh[0] if sh else PRIOR_LOSS) * n_eff
        low = min(loss.values())
        raw = {f: math.exp(-eta * (v - low)) for f, v in loss.items()}
        z = sum(raw.values())
        p = sum(raw[f] / z * answers[f] for f in names)
        return min(1 - CLIP, max(CLIP, p))


def fit(obs: Sequence[Obs], day: date, pool: Sequence[str] | None = None) -> SelectorModel:
    """The model for batch day `day`: only questions of days at most `day - LAG_DAYS` count."""
    cutoff = day - timedelta(days=LAG_DAYS)
    allowed = set(pool) if pool is not None else None
    model = SelectorModel()
    qs: set[str] = set()
    for o in obs:
        if o.batch_date > cutoff or (allowed is not None and o.forecaster_id not in allowed):
            continue
        loss = _brier(o.probability, o.outcome)
        for table, key in ((model.cell, (o.domain, o.template)), (model.domain, o.domain)):
            stat = table.setdefault(key, {}).setdefault(o.forecaster_id, [0.0, 0])  # type: ignore[arg-type]  # a tuple or a str key, fixed by the pair above
            stat[0] += loss
            stat[1] += 1
        model.cell_questions.setdefault((o.domain, o.template), set()).add(o.question_id)
        qs.add(o.question_id)
    model.rounds = len(qs)
    return model


@dataclass
class Replayed:
    """One question answered by the selector, with the comparison arms."""

    question_id: str
    day: date
    domain: str
    template: str
    outcome: int
    arms: dict[str, float]
    pick: Pick | None


def replay(obs: Sequence[Obs], pool: Sequence[str] | None = None) -> list[Replayed]:
    """Walk-forward: answer every question of each batch day from a fit on earlier days only.

    A question is scored when the pool's `ml` answered it (the always-`ml` arm needs it). Arms:
    `select`, `blend`, `ml` (always), `equal_mean` of the answering forecasters, `base_rate`."""
    allowed = set(pool) if pool is not None else None
    by_day: dict[date, dict[str, dict[str, Obs]]] = defaultdict(lambda: defaultdict(dict))
    for o in obs:
        if allowed is None or o.forecaster_id in allowed:
            by_day[o.batch_date][o.question_id][o.forecaster_id] = o
    out: list[Replayed] = []
    for day in sorted(by_day):
        model = fit(obs, day, pool)
        if model.rounds == 0:
            continue
        for qid in sorted(by_day[day]):
            row = by_day[day][qid]
            if FALLBACK not in row:
                continue
            any_o = next(iter(row.values()))
            answers = {f: o.probability for f, o in row.items()}
            pick = model.select(any_o.domain, any_o.template, answers)
            blended = model.blend(any_o.domain, any_o.template, answers)
            if pick is None or blended is None:
                continue
            arms = {
                "select": pick.probability,
                "blend": blended,
                "ml": answers[FALLBACK],
                "equal_mean": sum(answers.values()) / len(answers),
            }
            if "base_rate" in answers:
                arms["base_rate"] = answers["base_rate"]
            out.append(Replayed(qid, day, any_o.domain, any_o.template, any_o.outcome, arms, pick))
    return out


def current_table(
    obs: Sequence[Obs], day: date, pool: Sequence[str] | None = None, top: int = 6
) -> dict[str, Any]:
    """The fit for `day` as a table for the chat pack: per cell the ranking, plus the base rate."""
    model = fit(obs, day, pool)
    cells: dict[str, Any] = {}
    for domain, template in sorted(model.cell):
        rank = model.ranking(domain, template, pool)
        base = model.shrunk("base_rate", domain, template)
        cells[f"{domain}/{template}"] = {
            "ranking": rank[:top],
            "base_rate_brier": round(base[0], 4) if base else None,
            "questions": len(model.cell_questions.get((domain, template), ())),
        }
    return {"fitted_for": day.isoformat(), "lag_days": LAG_DAYS, "k": K, "cells": cells}
