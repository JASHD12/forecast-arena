"""The forecast set without a language model: base rates and market prices.

- Market questions: the price or community forecast printed in the question file.
- Dataset questions: how often questions of the same kind came true in earlier rounds, for the
  two sources where that beat 50% on older rounds (ACLED conflict counts, SerpApi prices and
  flight delays). Every other source gets 0.5: on the rounds up to August 2026 base rates did
  not beat 0.5 by a useful amount for FRED, DBnomics and stock questions, because the answers
  of one round move together.

One round counts as one observation. A rate starts from two rounds' worth of 50% (`PRIOR`), so
a kind of question seen in few rounds stays close to the middle.
"""

from __future__ import annotations

import json
import math
from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

from arena.external.forecastbench.questions import FBQuestion, QuestionFileError, parse

VERSION = "classical-r1"
PRIOR = 2.0
CLIP = (0.01, 0.99)
#: upper ends, in days after the due date, of the horizon groups
HORIZONS = (10, 40, 100)
#: upper ends of the groups of ACLED's 30-day average (the question's reference value)
ACLED_LEVELS = (0.0, 0.5, 2.0, 10.0)


@dataclass(frozen=True)
class Outcome:
    """One resolved forecast date of a past question."""

    due: date
    resolved_on: date
    question: FBQuestion
    value: float


def clip(p: float) -> float:
    """Keep a probability away from 0 and 1."""
    return min(CLIP[1], max(CLIP[0], p))


def _number(text: str) -> float | None:
    try:
        value = float(text)
    except ValueError:
        return None
    return value if math.isfinite(value) else None


def _bin(value: float, ends: Sequence[float]) -> int:
    return sum(value > e for e in ends)


def group(q: FBQuestion) -> str | None:
    """The kind of question whose past rate is used, or None for 0.5."""
    if q.source == "acled":
        form = "ten_times" if "ten times" in q.question else "above_average"
        level = _number(q.freeze_value)
        return f"acled|{form}|{'unknown' if level is None else _bin(level, ACLED_LEVELS)}"
    if q.source == "serpapi":
        text = q.question.lower()
        if "flight" in text:
            return "serpapi|flight_delay"
        if "listed price" in text:
            return "serpapi|price_new_item" if "for a new" in text else "serpapi|price_store"
    return None


def load_outcomes(datasets: Path) -> list[Outcome]:
    """Every resolved outcome in a checkout of `forecastbench-datasets` (its `datasets/`)."""
    out: list[Outcome] = []
    for path in sorted((datasets / "question_sets").glob("20*-llm.json")):
        answers = datasets / "resolution_sets" / f"{path.name[:10]}_resolution_set.json"
        if not answers.is_file():
            continue
        try:
            questions = parse(path.read_bytes())
        except QuestionFileError:
            continue  # a round without single questions has nothing to learn from
        for r in json.loads(answers.read_bytes())["resolutions"]:
            if isinstance(r["id"], list) or not r.get("resolved") or r["resolved_to"] is None:
                continue
            q = questions.by_key.get((str(r["source"]), str(r["id"])))
            if q is not None:
                on = date.fromisoformat(str(r["resolution_date"])[:10])
                out.append(Outcome(questions.due, on, q, float(r["resolved_to"])))
    return out


def _shrunk(rounds: Iterable[list[float]], prior: float) -> tuple[int, float]:
    means = [sum(v) / len(v) for v in rounds]
    return len(means), (sum(means) + PRIOR * prior) / (len(means) + PRIOR)


def build_table(outcomes: Iterable[Outcome], asof: date) -> dict[str, Any]:
    """Rates from answers dated before `asof` only (no answer from the future, I3)."""
    cells: dict[str, dict[date, list[float]]] = defaultdict(lambda: defaultdict(list))
    used = 0
    for o in outcomes:
        g = group(o.question)
        if g is None or o.resolved_on >= asof:
            continue
        used += 1
        days = (o.resolved_on - o.due).days
        cells[g][o.due].append(o.value)
        cells[f"{g}|h{_bin(days, HORIZONS)}"][o.due].append(o.value)
    rates: dict[str, dict[str, float | int]] = {}
    for name in sorted(cells, key=lambda n: ("|h" in n, n)):  # groups before their horizons
        parent = name.rpartition("|h")[0] if "|h" in name else ""
        prior = float(rates[parent]["p"]) if parent else 0.5
        rounds, p = _shrunk(cells[name].values(), prior)
        rates[name] = {
            "rounds": rounds,
            "answers": sum(len(v) for v in cells[name].values()),
            "p": round(p, 4),
        }
    return {
        "version": VERSION,
        "asof": asof.isoformat(),
        "prior_rounds": PRIOR,
        "answers_used": used,
        "source": "ForecastBench datasets, CC BY-SA 4.0 "
        "(https://github.com/forecastingresearch/forecastbench-datasets)",
        "rates": rates,
    }


def predict(table: dict[str, Any], q: FBQuestion, due: date) -> dict[str | None, float]:
    """Probability per resolution date (`None` is the one forecast of a market question)."""
    if q.kind == "market":
        price = _number(q.freeze_value)
        return {None: clip(price) if price is not None and 0 <= price <= 1 else 0.5}
    g = group(q)
    rates = table["rates"]
    out: dict[str | None, float] = {}
    for d in q.dates:
        h = _bin((date.fromisoformat(d) - due).days, HORIZONS)
        cell = rates.get(f"{g}|h{h}") or rates.get(g) if g else None
        out[d] = clip(float(cell["p"])) if cell else 0.5
    return out


def backtest(outcomes: Sequence[Outcome], first: date, last: date) -> dict[str, dict[str, float]]:
    """Walk forward over past rounds: each round is forecast from earlier answers only.

    Brier score per source, next to always saying 0.5 on the same answers."""
    loss: dict[str, list[tuple[float, float]]] = defaultdict(list)
    for due in sorted({o.due for o in outcomes if first <= o.due <= last}):
        table = build_table(outcomes, due)
        for o in outcomes:
            if o.due != due:
                continue
            if o.question.kind == "market":
                p = predict(table, o.question, due)[None]
            else:
                p = predict(table, o.question, due).get(o.resolved_on.isoformat(), 0.5)
            pair = ((p - o.value) ** 2, (0.5 - o.value) ** 2)
            for name in (o.question.source, f"all {o.question.kind}"):
                loss[name].append(pair)
    return {
        name: {
            "answers": len(v),
            "brier": round(sum(a for a, _ in v) / len(v), 4),
            "always_half": round(sum(b for _, b in v) / len(v), 4),
        }
        for name, v in sorted(loss.items())
    }
