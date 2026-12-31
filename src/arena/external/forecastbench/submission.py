"""The three files uploaded for one round, and the check that they will be accepted.

Rules (https://github.com/forecastingresearch/forecastbench/wiki/How-to-submit-to-ForecastBench,
read 2026-12-30): at most three files per round, one of them under the organisation's own name
and the others under its anonymous name; at least 95% of the market and of the dataset
forecasts, or the entry is left off the leaderboard; the model name cannot change later.
"""

from __future__ import annotations

import json
import math
import re
from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from arena.external.forecastbench.classical import clip, predict
from arena.external.forecastbench.llm import ARMS, MODEL_NAMES, Answer
from arena.external.forecastbench.questions import Key, Kind, QuestionSet

MIN_COVERAGE = 0.95
Forecasts = dict[tuple[Key, str | None], float]


def model_names(models: Mapping[Kind, str]) -> dict[str, str]:
    """Names on the leaderboard, from the models that answered (lab/prereg/forecastbench-r1.md).

    They cannot change after the first upload."""
    data, markets = MODEL_NAMES[models["dataset"]], MODEL_NAMES[models["market"]]
    both = data if data == markets else f"{data} and {markets}"
    return {
        "ensemble": f"ensemble (base rates, market price, {both})",
        "classical": "base rates and market price, no language model",
        "llm": f"{data} (data) and {markets} with web search (markets)",
    }


def models_used(answers: Mapping[Key, Answer]) -> dict[Kind, str]:
    """The one model behind each kind of question; refuses a mix, which no name could describe."""
    out: dict[Kind, str] = {}
    for kind, arm in ARMS.items():
        seen = {a.model for a in answers.values() if a.kind == kind and not a.skip}
        if len(seen) > 1:
            raise ValueError(f"{kind} answers come from several models: {sorted(seen)}")
        out[kind] = seen.pop() if seen else arm.model
    return out


@dataclass(frozen=True)
class Built:
    """The forecasts of the three sets, and what the language model did not answer."""

    sets: dict[str, Forecasts]
    missing: dict[str, int]
    reasons: dict[str, int]
    asked: dict[str, int]
    names: dict[str, str]

    def llm_share(self, kind: str) -> float:
        """Share of the questions of one kind that the language model itself answered."""
        n = self.asked[kind]
        return 1.0 if n == 0 else 1.0 - self.missing[kind] / n


def average(a: float, b: float) -> float:
    """Equal-weight average of two probabilities in log-odds."""
    odds = [math.log(clip(p) / (1.0 - clip(p))) for p in (a, b)]
    return 1.0 / (1.0 + math.exp(-sum(odds) / 2))


def build(qs: QuestionSet, table: dict[str, Any], answers: Mapping[Key, Answer]) -> Built:
    """All three sets. Where Claude gave no answer its set takes the classical value; counted."""
    sets: dict[str, Forecasts] = {"ensemble": {}, "classical": {}, "llm": {}}
    missing = {"market": 0, "dataset": 0}
    reasons: Counter[str] = Counter()
    for q in qs.questions:
        base = predict(table, q, qs.due)
        answer = answers.get(q.key)
        usable = answer is not None and not answer.skip
        if not usable:
            missing[q.kind] += 1
            reasons[answer.skip.split(":")[0] if answer else "not_asked"] += 1
        for day, p in base.items():
            said = answer.probabilities[day or "final"] if answer and usable else p
            sets["classical"][(q.key, day)] = clip(p)
            sets["llm"][(q.key, day)] = clip(said)
            sets["ensemble"][(q.key, day)] = clip(average(p, said))
    asked = {k: len(qs.of_kind(k)) for k in ("market", "dataset")}
    names = model_names(models_used({k: a for k, a in answers.items() if k in expected_keys(qs)}))
    return Built(sets, missing, dict(sorted(reasons.items())), asked, names)


def expected_keys(qs: QuestionSet) -> set[Key]:
    """Source and id of every question of the round."""
    return {q.key for q in qs.questions}


def document(
    qs: QuestionSet, model: str, forecasts: Forecasts, organization: str
) -> dict[str, Any]:
    """One forecast set in the format of the wiki."""
    return {
        "organization": organization,
        "model": model,
        "model_organization": organization,
        "question_set": qs.name,
        "forecasts": [
            {
                "id": qid,
                "source": source,
                "forecast": round(p, 6),
                "resolution_date": day,
                "reasoning": None,
            }
            for ((source, qid), day), p in forecasts.items()
        ],
    }


def expected(qs: QuestionSet) -> dict[tuple[str, str, str | None], str]:
    """Every forecast the round asks for, with the kind of its question."""
    return {(q.source, q.id, day): q.kind for q in qs.questions for day in (q.dates or (None,))}


def check(doc: Mapping[str, Any], qs: QuestionSet) -> list[str]:
    """Problems that would keep a file off the leaderboard. Empty means it can be uploaded."""
    problems = [
        f"`{k}` is missing"
        for k in ("organization", "model", "model_organization", "question_set", "forecasts")
        if not doc.get(k)
    ]
    if doc.get("question_set") != qs.name:
        problems.append(f"question_set is {doc.get('question_set')!r}, not {qs.name!r}")
    want = expected(qs)
    seen: Counter[tuple[str, str, str | None]] = Counter()
    for f in doc.get("forecasts") or []:
        key = (f.get("source"), f.get("id"), f.get("resolution_date"))
        p = f.get("forecast")
        if isinstance(p, bool) or not isinstance(p, int | float) or not 0.0 <= p <= 1.0:
            problems.append(f"{key}: forecast {p!r} is not between 0 and 1")
        seen[key] += 1
    problems += [f"{k}: {n} forecasts" for k, n in seen.items() if n > 1]
    problems += [f"{k}: not asked for" for k in seen if k not in want]
    for kind in ("market", "dataset"):
        keys = [k for k, v in want.items() if v == kind]
        share = sum(k in seen for k in keys) / len(keys) if keys else 1.0
        if share < MIN_COVERAGE:
            problems.append(f"{kind}: only {share:.1%} of {len(keys)} forecasts present")
    return problems


def file_name(qs: QuestionSet, organization: str, number: int) -> str:
    """`<due date>.<organisation>.<N>.json`, as the wiki asks."""
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 _-]*", organization):
        raise ValueError(f"organisation name {organization!r} would break the file name")
    # "Anonymous 7" is written "anonymous-7" in a file name, but not inside the file.
    if re.fullmatch(r"Anonymous \d+", organization):
        organization = organization.lower().replace(" ", "-")
    return f"{qs.due.isoformat()}.{organization}.{number}.json"


def write(
    qs: QuestionSet, built: Built, organization: str, anonymous: str, out: Path
) -> dict[str, Path]:
    """Write and check the files; raises on the first file with a problem.

    The set of the language model is left out when it did not answer enough questions itself:
    a file named after Claude must hold Claude's forecasts."""
    out.mkdir(parents=True, exist_ok=True)
    plan = [("ensemble", organization, 1), ("classical", anonymous, 2), ("llm", anonymous, 3)]
    complete = all(built.llm_share(k) >= MIN_COVERAGE for k in ("market", "dataset"))
    paths: dict[str, Path] = {}
    for name, org, number in plan:
        if name != "classical" and not complete:
            continue
        doc = document(qs, built.names[name], built.sets[name], org)
        problems = check(doc, qs)
        if problems:
            raise ValueError(f"{name}: " + "; ".join(problems[:5]))
        path = out / file_name(qs, org, number)
        path.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        paths[name] = path
    return paths
