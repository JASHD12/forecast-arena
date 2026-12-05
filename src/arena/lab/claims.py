# ruff: noqa: E501
"""Claim-level evidence check of stored rationales, electricity only (T502, `lab/prereg/claims-r1.md`).

A claim is (date, metric, number) found in one clause of a rationale or key factor; it is compared with
the `daily` table of the stored morning context, the data the forecaster actually saw. The checker is a
small deterministic grammar, not a model; until a human has labelled a sample its precision is unknown.
"""

from __future__ import annotations

import csv
import gzip
import io
import json
import random
import re
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

from arena.lab.grounding import is_trivial
from arena.lab.results import LabResult

EXPERIMENT = "claims-r1"
MONTHS = {
    m: i
    for i, m in enumerate(
        ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"), 1
    )
}
_MON = r"(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*"
_DATE = re.compile(
    rf"(?:\b(\d{{1,2}})(?:st|nd|rd|th)?\s+{_MON}\b|\b{_MON}\s+(\d{{1,2}})(?:st|nd|rd|th)?\b)", re.I
)
_NUM = re.compile(r"(?<![\w.])-?\d[\d,]*(?:\.\d+)?")
_SPLIT = re.compile(r"[.;,]\s|\sand\s|[.;]$")
#: Metric words in priority order (the first present wins).
METRICS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("evening", ("evening",)),
    ("spread", ("spread",)),
    ("min", ("minimum", "minima", "min", "low")),
    ("max", ("maximum", "maxima", "max", "peak", "hit", "reached")),
    ("mean", ("mean", "average")),
)


@dataclass(frozen=True)
class Claim:
    """One parsed claim and its verdict."""

    forecaster_id: str
    question_id: str
    text: str
    day: str
    metric: str
    value: float
    stored: float | None
    verdict: str  # supported | contradicted | unverifiable


def _metric(clause: str) -> str | None:
    low = clause.lower()
    for name, words in METRICS:
        if any(re.search(rf"\b{w}\b", low) for w in words):
            return name
    return None


def parse_clause(clause: str, year: int) -> tuple[date, str, float] | None:
    """(date, metric, number) when the clause has exactly one date, one non-trivial number and a metric."""
    dates = list(_DATE.finditer(clause))
    if len(dates) != 1:
        return None
    m = dates[0]
    day, mon = (m.group(1), m.group(2)) if m.group(1) else (m.group(4), m.group(3))
    rest = clause[: m.start()] + " " + clause[m.end() :]
    nums = []
    for n in _NUM.finditer(rest):
        raw = n.group(0).replace(",", "")
        try:
            v = float(raw)
        except ValueError:
            continue
        if not is_trivial(v, len(raw.split(".")[1]) if "." in raw else 0):
            nums.append(v)
    metric = _metric(clause)
    if len(nums) != 1 or metric is None:
        return None
    try:
        return date(year, MONTHS[mon[:3].lower()], int(day)), metric, nums[0]
    except ValueError:
        return None


def check(value: float, stored: float | None) -> str:
    """supported / contradicted / unverifiable for one number against the stored value."""
    if stored is None:
        return "unverifiable"
    return "supported" if abs(value - stored) <= max(0.5, 0.005 * abs(stored)) else "contradicted"


def claims_of(
    forecaster_id: str, question_id: str, text: str, ctx: dict[str, Any], year: int
) -> list[Claim]:
    """Every claim in `text`, checked against the `daily` table of `ctx`."""
    daily = {r.get("day"): r for r in ctx.get("daily", []) if isinstance(r, dict)}
    out = []
    for clause in (c.strip() for c in _SPLIT.split(text)):
        p = parse_clause(clause, year)
        if p is None:
            continue
        d, metric, v = p
        row = daily.get(d.isoformat())
        stored = row.get(metric) if row else None
        out.append(
            Claim(
                forecaster_id,
                question_id,
                clause,
                d.isoformat(),
                metric,
                v,
                stored if isinstance(stored, int | float) else None,
                check(v, stored if isinstance(stored, int | float) else None),
            )
        )
    return out


def collect(ledger: Any, rec: Any) -> tuple[list[Claim], dict[tuple[str, str], int]]:
    """All claims of power forecasts with a stored context, and per (forecaster, question) the number of contradicted ones."""
    from arena.ledger import layout

    snaps: dict[date, dict[str, Any]] = {}
    out: list[Claim] = []
    for f in rec.forecasts:
        q = rec.questions.get(f.question_id)
        if q is None or q.domain != "power" or not f.rationale:
            continue
        if q.batch_date not in snaps:
            rel = f"{layout.snapshot_dir(q.domain, q.batch_date)}/morning_context.json.gz"
            snaps[q.batch_date] = (
                json.loads(gzip.decompress(ledger.read_bytes(rel))) if ledger.exists(rel) else {}
            )
        ctx = snaps[q.batch_date].get(q.question_id)
        if ctx is None:
            continue
        text = f.rationale + ". " + ". ".join(map(str, f.meta.get("key_factors") or []))
        out += claims_of(f.forecaster_id, f.question_id, text, ctx, q.batch_date.year)
    bad: dict[tuple[str, str], int] = Counter()
    for c in out:
        if c.verdict == "contradicted":
            bad[(c.forecaster_id, c.question_id)] += 1
    return out, dict(bad)


def sheet(claims: Sequence[Claim], n: int = 30, seed: int = 0) -> str:
    """A CSV of a seeded sample for the owner to label (column `owner_label`: correct / wrong / unclear)."""
    rng = random.Random(seed)
    pick = sorted(
        rng.sample(list(claims), min(n, len(claims))),
        key=lambda c: (c.question_id, c.forecaster_id, c.text),
    )
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(
        [
            "claim_id",
            "forecaster",
            "question_id",
            "clause",
            "parsed_day",
            "parsed_metric",
            "parsed_value",
            "stored_value",
            "checker_verdict",
            "owner_label",
        ]
    )
    for i, c in enumerate(pick, 1):
        w.writerow(
            [
                i,
                c.forecaster_id,
                c.question_id,
                c.text,
                c.day,
                c.metric,
                c.value,
                c.stored,
                c.verdict,
                "",
            ]
        )
    return buf.getvalue()


def to_lab_result(
    claims: Sequence[Claim],
    bad: dict[tuple[str, str], int],
    rec: Any,
    created_at: datetime,
    prereg_text: str = "",
) -> LabResult:
    """Per forecaster: counts, contradiction rate and the Brier of forecasts with and without a contradicted claim."""
    import hashlib

    scored = {
        (s.forecaster_id, s.question_id): (s.probability - s.outcome) ** 2 for s in rec.scored
    }
    metrics: dict[str, dict[str, float | int | str | None]] = {}
    for fid in sorted({c.forecaster_id for c in claims}):
        mine = [c for c in claims if c.forecaster_id == fid]
        v = Counter(c.verdict for c in mine)
        checkable = v["supported"] + v["contradicted"]
        qs = {c.question_id for c in mine}
        with_bad = [scored[(fid, q)] for q in qs if bad.get((fid, q)) and (fid, q) in scored]
        without = [scored[(fid, q)] for q in qs if not bad.get((fid, q)) and (fid, q) in scored]
        metrics[fid] = {
            "n": len(mine), "supported": v["supported"], "contradicted": v["contradicted"], "unverifiable": v["unverifiable"],
            "contradiction_rate_pct": round(100 * v["contradicted"] / checkable, 2) if checkable else None,
            "brier_with_contradiction": round(sum(with_bad) / len(with_bad), 4) if with_bad else None,
            "n_with_contradiction": len(with_bad),
            "brier_without": round(sum(without) / len(without), 4) if without else None,
            "n_without": len(without),
        }  # fmt: skip
    return LabResult(
        experiment=EXPERIMENT,
        title="Are the factual claims in stored rationales true?",
        created_at=created_at.isoformat(),
        why="Evidence-grounded review checks each claim against deterministic data before any model judges the answer. (openai-cookbook-evidence-review)",
        prereg_sha256=hashlib.sha256(prereg_text.encode("utf-8")).hexdigest()
        if prereg_text
        else None,
        metrics=metrics,
        notes=[
            f"{len(claims)} claims (electricity, date + metric + number in one clause) in {len({(c.forecaster_id, c.question_id) for c in claims})} forecasts.",
            "Parser precision: unknown until the owner labels the 30-claim sample (`arena lab claims --sheet`); rates are rates of what the checker flagged.",
        ],
        limits=[
            "Electricity only; weekday-only dates are not parsed; a claim about another metric than the parser inferred counts as contradicted.",
            "Brier of forecasts with and without a contradicted claim is descriptive; no inference below 30 forecasts in the smaller group.",
        ],
        card="docs/lab/claims-r1.md",
    )
