"""The knowledge pack of "Ask the Arena" (T311): published ledger data and documents, as JSON.

The chat page runs in the visitor's browser and reads only this file. Nothing is computed here
that the site does not already show: forecasts, outcomes and boards come from the ledger and
the same board code as the leaderboard page; documents are the project's written record. Only
published data goes in (no rationales, no private data), and the size is capped (I5).
"""

from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path
from typing import Any

from arena.lab.docs_assistant import DOC_PATHS, Chunk, load_chunks
from arena.naming import DOMAIN_NAMES, FORECASTER_NAMES, plain_title
from arena.scoring.boards import Board
from arena.scoring.core import Record, clip, excluded
from arena.site.by_question import ByQuestion

PACK_VERSION = 2
MAX_BYTES = 1_500_000
RECENT_BATCH_DAYS = 14
#: Lab cards read by the document search, besides the explainers and the SPEC.
LAB_GLOB = "docs/lab/*.md"
DISCLAIMER = (
    "Ask the Arena answers only from the published forecasts, results and documents of this "
    "research project. It makes no new predictions and gives no advice of any kind."
)


ESTIMATE_LABEL = (
    "Estimate from this morning's model, not a locked forecast, not part of the record. "
    "Research project, not advice."
)
SELECTOR_RESULT = "evals/results/lab-selector-r1.json"
ESTIMATES_RESULT = "evals/results/lab-estimates-r1.json"


def _json(path: Path) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    return data if isinstance(data, dict) else None


def _estimates(rec: Record) -> list[dict[str, Any]]:
    """The distribution each `ml` forecast of one batch published (T431), one per quantity.

    The batch is the newest one whose `ml` forecasts carry `meta["dist"]` (T616): the questions of
    the next batch are published hours before their forecasts. Nothing is recomputed here (I5)."""
    days = {
        rec.questions[f.question_id].batch_date
        for f in rec.forecasts
        if f.forecaster_id == "ml"
        and f.question_id in rec.questions
        and isinstance(f.meta.get("dist"), dict)
    }
    if not days:
        return []
    latest = max(days)
    seen: set[tuple[str, str, str]] = set()
    out: list[dict[str, Any]] = []
    for f in sorted(rec.forecasts, key=lambda f: f.question_id):
        q = rec.questions.get(f.question_id)
        dist = f.meta.get("dist")
        if (
            f.forecaster_id != "ml"
            or q is None
            or q.batch_date != latest
            or not isinstance(dist, dict)
        ):
            continue
        variable = str(dist.get("variable") or dist.get("stat") or q.template)
        key = (q.domain, q.entity, variable)
        if key in seen:
            continue
        seen.add(key)
        out.append(
            {
                "domain": q.domain,
                "entity": q.entity,
                "variable": variable,
                "target": q.target_date.isoformat(),
                "batch": q.batch_date.isoformat(),
                "lock": q.lock_time.strftime("%Y-%m-%d %H:%M UTC"),
                "unit": q.unit,
                "model": "ml",
                "dist": dist,
            }
        )
    return out


def _estimate_gate(results: Path) -> dict[str, str]:
    """Per topic: `met`, `not met` or `not yet measured` (H-EST1 of lab/prereg/selector-r1.md)."""
    data = _json(results / "lab-estimates-r1.json")
    gate: dict[str, str] = {}
    for dom, m in ((data or {}).get("metrics") or {}).items():
        if isinstance(m, dict) and m.get("h_est1"):
            gate[dom] = str(m["h_est1"])
    return gate


def _horizon_gate(results: Path) -> dict[str, dict[str, str]]:
    """Per topic and lead (steps from the spot): `met`, `not met` or `not yet measured` (H-HOR1 of
    lab/prereg/horizon-r1.md). The browser answers a lead only where it is `met`."""
    data = _json(results / "lab-horizon-r1.json")
    gate: dict[str, dict[str, str]] = {}
    for key, m in ((data or {}).get("metrics") or {}).items():
        topic, _, lead = str(key).partition(" lead ")
        if lead.isdigit() and isinstance(m, dict) and m.get("h_hor1"):
            gate.setdefault(topic, {})[lead] = str(m["h_hor1"])
    return gate


def _selector(rec: Record, today: date, results: Path) -> dict[str, Any]:
    """The cell rankings fitted for today, and which pre-registered hypotheses were met."""
    from arena.lab import selector as sel

    table = sel.current_table(sel.observations(rec), today)
    data = _json(results / "lab-selector-r1.json")
    notes = " ".join((data or {}).get("notes") or [])
    verdict = {
        h: ("met" if f"{h}: met" in notes else "not met" if f"{h}: not met" in notes else None)
        for h in ("H-SEL1", "H-SEL2", "H-SEL3", "H-SEL4")
    }
    lead = "selector" if verdict["H-SEL1"] == "met" and verdict["H-SEL4"] == "met" else "ml"
    return {
        **table,
        "verdicts": verdict,
        "lead": lead,  # who leads a locked question: the selector only if H-SEL1 and H-SEL4 hold
        "p2": "selector" if verdict["H-SEL3"] == "met" else "ml",
        "card": "docs/lab/selector-r1.md",
    }


def _router(root: Path, results: Path) -> dict[str, Any]:
    """The router block: which path decides (rules or the classifier) per `router-r1`, and the model
    only when the pre-registered rule chose the classifier (otherwise it would be dead weight)."""
    data = _json(results / "lab-router-r1.json")
    notes = " ".join((data or {}).get("notes") or [])
    use = "classifier" if "the page routes with classifier" in notes else "rules"
    verdicts = {
        h: ("met" if f"{h} met" in notes else "not met" if f"{h} not met" in notes else None)
        for h in ("H-RT1", "H-RT2", "H-RT3", "H-RT4")
    }
    model = (
        _json(root / "lab" / "artefacts" / "ask-router-r1.json") if use == "classifier" else None
    )
    return {"use": use, "model": model, "verdicts": verdicts, "card": "docs/lab/router-r1.md"}


_ALIAS_KEYS = ("coin", "coin_name", "currency", "station_name", "city_a", "city_b")


def _entities(rec: Record, batches: set[date]) -> list[dict[str, Any]]:
    """The published entities with their units and the words a visitor may use for them."""
    out: dict[tuple[str, str], dict[str, Any]] = {}
    for q in rec.questions.values():
        if q.batch_date not in batches:
            continue
        e = out.setdefault(
            (q.domain, q.entity),
            {"domain": q.domain, "entity": q.entity, "unit": q.unit, "aliases": set()},
        )
        words = {q.entity.lower().replace("_", " "), q.entity.lower().replace("_", "/")}
        for k in _ALIAS_KEYS:
            v = (q.params or {}).get(k)
            if isinstance(v, str):
                words.add(v.lower())
        e["aliases"] |= words
    return [
        {**e, "aliases": sorted(e["aliases"])} for _, e in sorted(out.items(), key=lambda kv: kv[0])
    ]


def _doc_paths(root: Path) -> list[str]:
    # the lab's README is a list of links and generated tables, not an answer (T617)
    cards = (p for p in root.glob(LAB_GLOB) if p.name != "README.md")
    extra = sorted(str(p.relative_to(root)) for p in cards)
    return [p for p in [*DOC_PATHS, *extra] if (root / p).exists()]


_COMMENT = re.compile(r"<!--.*?(?:-->|$)", re.S)
_FENCE = re.compile(r"^```.*?(?:^```\s*$|\Z)", re.S | re.M)
_TAG = re.compile(r"</?[a-z][^<>\n]*>", re.I)
_MD_LINK = re.compile(r"!?\[([^\]\n]*)\]\([^)\n]*\)")
_RULE = re.compile(r"^\s*\|?[\s|:-]*-{3,}[\s|:-]*$", re.M)


def plain(text: str) -> str:
    """A document chunk as a visitor should read it: no comments, tags, code blocks, link targets
    or table rules (T617)."""
    for pattern, by in (
        (_COMMENT, " "),
        (_FENCE, " "),
        (_MD_LINK, r"\1"),
        (_TAG, ""),
        (_RULE, ""),
    ):
        text = pattern.sub(by, text)
    text = re.sub(r"[ \t]*\n[ \t]*", "\n", re.sub(r"[ \t]{2,}", " ", text))
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def _docs(chunks: list[Chunk]) -> list[dict[str, str]]:
    """The chunks that still say something once the markup is gone; ids stay as they were."""
    rows = [(c, plain(c.text)) for c in chunks]
    return [
        {"id": c.chunk_id, "path": c.path, "heading": plain(c.heading), "text": text}
        for c, text in rows
        if len(text) > len(c.heading) + 20
    ]


def _question(rec: Record, q: Any, rows: ByQuestion) -> dict[str, Any]:
    qid = q.question_id
    res = rec.resolutions.get(qid)
    voided = qid in rec.voids or excluded(rec, qid)
    state = "void" if voided else ("resolved" if res is not None else "open")
    outcome = res.outcome if res is not None and not voided else None
    forecasts: dict[str, list[float | None]] = {}
    for f in rows.forecasts.get(qid, []):
        brier = None if outcome is None else round((clip(f.probability) - outcome) ** 2, 4)
        forecasts[f.forecaster_id] = [round(f.probability, 4), brier]
    return {
        "id": qid,
        "domain": q.domain,
        "template": q.template,
        "entity": q.entity,
        "title": plain_title(q),
        "text": q.text,
        "target": q.target_date.isoformat(),
        "batch": q.batch_date.isoformat(),
        "lock": q.lock_time.strftime("%Y-%m-%d %H:%M UTC"),
        "threshold": q.threshold,
        "unit": q.unit,
        "state": state,
        "outcome": outcome,
        "f": forecasts,
    }


def _board(b: Board) -> dict[str, Any]:
    return {
        "kind": b.kind,
        "domain": b.domain,
        "questions": b.questions,
        "days": b.days,
        "label": b.label,
        "rows": [
            {
                "f": r.forecaster_id,
                "n": r.n,
                "brier": round(r.brier.estimate, 4),
                "verdict": r.verdict,
            }
            for r in b.rows
        ],
    }


def build_pack(
    rec: Record,
    boards: list[Board],
    status: str,
    root: Path,
    today: date,
    results_dir: Path | None = None,
    faq: list[dict[str, Any]] | None = None,
    repo_url: str = "",
) -> dict[str, Any]:
    """The pack as a plain dict: recent questions with every locked forecast, boards, documents
    and the short answers (`arena.site.faq`)."""
    batches = sorted({q.batch_date for q in rec.questions.values()})
    keep = set(batches[-RECENT_BATCH_DAYS:])
    grouped = ByQuestion.of(rec)
    questions = [
        _question(rec, q, grouped)
        for q in sorted(rec.questions.values(), key=lambda q: (q.batch_date, q.question_id))
        if q.batch_date in keep
    ]
    chunks: list[Chunk] = load_chunks(root, _doc_paths(root))
    fids = sorted({f for q in questions for f in q["f"]})
    results = results_dir if results_dir is not None else root / "evals" / "results"
    return {
        "version": PACK_VERSION,
        "built": today.isoformat(),
        "status": status,
        "disclaimer": DISCLAIMER,
        "forecasters": {f: FORECASTER_NAMES.get(f, f) for f in fids},
        "domains": {d: DOMAIN_NAMES.get(d, d) for d in sorted({q["domain"] for q in questions})},
        "questions": questions,
        "boards": [_board(b) for b in boards],
        # v2 (T431/T432): estimates for any threshold, the trained selector, the published entities
        "estimate_label": ESTIMATE_LABEL,
        "estimates": _estimates(rec),
        "estimate_gate": _estimate_gate(results),
        "horizon_gate": _horizon_gate(results),
        "selector": _selector(rec, today, results),
        "entities": _entities(rec, keep),
        "router": _router(root, results),
        "faq": [{k: e[k] for k in ("q", "also", "a", "href", "label")} for e in faq or []],
        "repo": repo_url,
        "docs": _docs(chunks),
    }


def write_pack(pack: dict[str, Any], out_dir: Path) -> int:
    """Write `chat/pack.json`; refuse a pack over the size budget. Returns the byte size."""
    text = json.dumps(pack, ensure_ascii=False, separators=(",", ":"))
    size = len(text.encode("utf-8"))
    if size > MAX_BYTES:
        raise ValueError(f"chat pack is {size} bytes, over the budget of {MAX_BYTES}")
    target = out_dir / "chat"
    target.mkdir(parents=True, exist_ok=True)
    (target / "pack.json").write_text(text, encoding="utf-8")
    return size
