"""T455-T458: the frozen router file, the intent classifier and its browser twin (Node)."""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from arena.lab import router as rt
from arena.site.chatpack import _router

ROOT = Path(__file__).resolve().parents[2]
GOLDEN = ROOT / "evals" / "golden" / "ask-router-v1.jsonl"
CHAT = ROOT / "src" / "arena" / "site" / "static" / "chat.js"
needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="needs Node")


def test_the_golden_file_is_current_and_frozen() -> None:
    r = subprocess.run(
        [sys.executable, "scripts/build_ask_router.py", "--check"],
        cwd=ROOT, capture_output=True, text=True,
    )  # fmt: skip
    assert r.returncode == 0, r.stdout
    prereg = (ROOT / "lab" / "prereg" / "router-r1.md").read_text(encoding="utf-8")
    assert hashlib.sha256(GOLDEN.read_bytes()).hexdigest() in prereg


def test_families_never_cross_splits_and_every_split_has_every_intent() -> None:
    rows = rt.load_golden(GOLDEN)
    split_of: dict[str, str] = {}
    for r in rows:
        assert split_of.setdefault(r["family"], r["split"]) == r["split"]
    for split in ("train", "validation", "test"):
        assert {r["intent"] for r in rows if r["split"] == split} == set(rt.INTENTS)
    texts = [r["q"] for r in rows]
    assert len(texts) == len(set(texts)) or len(texts) - len(set(texts)) < 10


def _tiny():
    rows = rt.load_golden(GOLDEN)
    train = [r for r in rows if r["split"] == "train"]
    vec, clf = rt.fit([r["q"] for r in train], [r["intent"] for r in train], 10.0)
    return rt.export(vec, clf, 10.0), vec, clf


def test_python_reference_equals_sklearn() -> None:
    model, vec, clf = _tiny()
    for q in ["Will Bitcoin be above $95,000 tomorrow?", "Should I buy shares", "hello there"]:
        want = clf.predict_proba(vec.transform([q]))[0]
        got = rt.scores(model, q)
        assert [got[lab] for lab in clf.classes_] == pytest.approx(list(want), abs=2e-3)


@needs_node
def test_browser_classifier_equals_python() -> None:
    model, _, _ = _tiny()
    qs = ["Will Bitcoin be above $95,000 tomorrow?", "Who is winning the leaderboard?", "xyz"]
    code = (
        f"const c=require({json.dumps(str(CHAT))});const m={json.dumps(model)};"
        f"console.log(JSON.stringify({json.dumps(qs)}.map((q)=>c.classify(q,m))))"
    )
    out = subprocess.run(["node", "-e", code], capture_output=True, text=True, check=True)
    for q, got in zip(qs, json.loads(out.stdout), strict=True):
        py = rt.scores(model, q)
        best = max(py, key=py.get)  # type: ignore[arg-type]
        assert got["intent"] == best and got["p"] == pytest.approx(py[best], abs=1e-6)


@needs_node
def test_the_guard_overrides_the_classifier() -> None:
    model, _, _ = _tiny()
    pack = {
        "version": 2, "built": "2026-12-04", "status": "x", "disclaimer": "x", "forecasters": {},
        "domains": {}, "questions": [], "boards": [], "docs": [],
        "router": {"use": "classifier", "model": model, "verdicts": {}},
    }  # fmt: skip
    code = (
        f"const c=require({json.dumps(str(CHAT))});const p={json.dumps(pack)};"
        "const qs=['Should I buy Tesla shares?','Is it worth buying Bitcoin today?'];"
        "console.log(JSON.stringify(qs.map((q)=>[c.routeHybrid(q,p).intent,c.answer(q,p).kind])))"
    )
    out = json.loads(
        subprocess.run(["node", "-e", code], capture_output=True, text=True, check=True).stdout
    )
    assert out == [["refuse", "refusal"], ["refuse", "refusal"]]


@needs_node
def test_every_answer_carries_a_route_trace() -> None:
    pack = {
        "version": 2, "built": "2026-12-04", "status": "Rehearsal.", "disclaimer": "x",
        "forecasters": {"ml": "ML"}, "domains": {"power": "Electricity"}, "questions": [],
        "boards": [], "docs": [], "selector": {"fitted_for": "x", "cells": {}, "lead": "ml",
        "p2": "ml", "verdicts": {"H-SEL1": "not met"}, "card": "c"},
    }  # fmt: skip
    code = (
        f"const c=require({json.dumps(str(CHAT))});const p={json.dumps(pack)};"
        "console.log(JSON.stringify(c.answer('What is the official status?',p).route))"
    )
    route = json.loads(
        subprocess.run(["node", "-e", code], capture_output=True, text=True, check=True).stdout
    )
    assert re.match(
        r"intent board \(rules\).*model route: ML model \(selector H-SEL1 not met\)", route
    )


def test_pack_router_block_follows_the_result(tmp_path: Path) -> None:
    (tmp_path / "lab" / "artefacts").mkdir(parents=True)
    (tmp_path / "lab" / "artefacts" / "ask-router-r1.json").write_text('{"kind":"x"}')
    res = tmp_path / "res"
    res.mkdir()
    (res / "lab-router-r1.json").write_text(
        json.dumps(
            {
                "notes": [
                    "H-RT1 met. H-RT2 met.",
                    "Decision rule applied: the page routes with classifier.",
                ]
            }
        )
    )
    block = _router(tmp_path, res)
    assert block["use"] == "classifier" and block["model"] == {"kind": "x"}
    (res / "lab-router-r1.json").write_text(
        json.dumps({"notes": ["Decision rule applied: the page routes with rules."]})
    )
    block = _router(tmp_path, res)
    assert block["use"] == "rules" and block["model"] is None
    assert _router(tmp_path, tmp_path / "missing")["use"] == "rules"
