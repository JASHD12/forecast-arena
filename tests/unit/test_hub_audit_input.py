"""T602: the Hub dataset turns into the input of `examples/forecast-audit/`, the tool runs on it,
and the cards carry the audit command and a citation whose numbers come from the files."""

from __future__ import annotations

import ast
import csv
import json
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

import pytest
from click.testing import CliRunner

from arena.analytics.sql import COLUMN_DOCS
from arena.config import Settings
from arena.hub import audit_input as ai
from arena.hub.cards import AUDIT_PAIR, audit_commands, citation, dataset_card
from arena.hub.dataset import build_dataset
from arena.ledger import Ledger
from arena.scoring.core import CLIP_HIGH, CLIP_LOW, load

ROOT = Path(__file__).resolve().parents[2]
TOOL = ROOT / "examples" / "forecast-audit" / "report.py"
SPACE_README = ROOT / "apps" / "hf_space" / "README.md"


@pytest.fixture(scope="module")
def e2e(tmp_path_factory: pytest.TempPathFactory) -> Ledger:
    sys.path.insert(0, str(ROOT / "tests" / "e2e"))
    from test_e2e import run_schedule

    return run_schedule(tmp_path_factory.mktemp("audit") / "ledger")


@pytest.fixture(scope="module")
def built(e2e: Ledger, tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, dict]:
    out = tmp_path_factory.mktemp("auditds") / "ds"
    m = build_dataset(e2e, out, results_dir=ROOT / "evals" / "results", namespace="Jash700")
    return out, m


@pytest.fixture(scope="module")
def written(built: tuple[Path, dict], tmp_path_factory: pytest.TempPathFactory) -> Path:
    out, _ = built
    dest = tmp_path_factory.mktemp("auditin")
    res = CliRunner().invoke(
        __import__("arena.cli", fromlist=["main"]).main,
        ["hub", "audit-input", "--data", str(out / "data"), "--out", str(dest)],
    )
    assert res.exit_code == 0, res.output
    assert "cases" in res.output
    return dest


def _csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def test_lock_rule_is_the_ledgers(e2e: Ledger, written: Path) -> None:
    """The adapter's lock time equals every question's recorded lock time and the docs."""
    assert Settings.model_fields["lock_time_utc"].default == ai.LOCK_UTC
    assert "09:30 UTC" in COLUMN_DOCS["questions"]["batch_date"]
    rec = load(e2e)
    cases = {r["case_id"]: r for r in _csv(written / "cases.csv")}
    assert set(cases) == set(rec.questions)
    for qid, q in rec.questions.items():
        assert cases[qid]["lock_at"] == q.lock_time.isoformat(), qid
        assert cases[qid]["group_day"] == q.target_date.isoformat()


def test_rows_match_the_ledger(e2e: Ledger, written: Path) -> None:
    rec = load(e2e)
    cases = _csv(written / "cases.csv")
    resolved = {r["case_id"]: int(r["outcome"]) for r in cases if r["outcome_state"] == "resolved"}
    assert resolved == {s.question_id: s.outcome for s in rec.scored}
    assert all(r["outcome"] == "" for r in cases if r["outcome_state"] == "pending")
    preds = _csv(written / "predictions.csv")
    forecasts = [p for p in preds if p["status"] == "forecast"]
    skips = [p for p in preds if p["status"] == "skipped"]
    assert len(forecasts) == len(rec.forecasts) and len(skips) == len(rec.skips)
    assert all(p["reason"] for p in skips)
    by_pair = {(f.question_id, f.forecaster_id): f for f in rec.forecasts}
    for p in forecasts:
        f = by_pair[(p["case_id"], p["model_id"])]
        assert float(p["probability"]) == f.probability
        assert p["issued_at"] == f.created_at.isoformat()
    assert len({(p["case_id"], p["model_id"]) for p in preds}) == len(preds)


def test_filters_keep_the_asked_rows(built: tuple[Path, dict], e2e: Ledger) -> None:
    out, _ = built
    rec = load(e2e)
    days = sorted({q.batch_date for q in rec.questions.values()})
    since = days[len(days) // 2]
    got = ai.audit_input(f"{out}/data/", since=since, forecasters=["ml"])
    assert {c["case_id"] for c in got.cases} == {
        q.question_id for q in rec.questions.values() if q.batch_date >= since
    }
    assert got.predictions and {p["model_id"] for p in got.predictions} == {"ml"}


def test_the_tool_runs_on_the_adapters_output(written: Path, e2e: Ledger, tmp_path: Path) -> None:
    """CI runs adapter and tool together; the tool's Brier equals the project's arithmetic.

    The offline fixture has no `ml` forecaster, so the pair here is `agent` against the base
    rate (the card names `ml`, which the live record has)."""
    cand, base = "agent", AUDIT_PAIR[1]
    report = tmp_path / "report"
    args = ["--cases", str(written / "cases.csv")]
    args += ["--predictions", str(written / "predictions.csv")]
    args += ["--candidate", cand, "--baseline", base, "--false-alert-cost", "1", "--miss-cost", "4"]
    args += ["--on-missing", "no-alert", "--out", str(report)]
    run = subprocess.run(
        [sys.executable, "-I", str(TOOL), *args], capture_output=True, text=True, check=False
    )
    assert run.returncode == 0, run.stdout + run.stderr
    quality = json.loads((report / "report.json").read_text())["quality"]
    by = {(s.question_id, s.forecaster_id): s for s in load(e2e).scored}
    shared = sorted({q for (q, f) in by if f == cand} & {q for (q, f) in by if f == base})
    assert shared and quality["shared_cases"] == len(shared)
    for fid in (cand, base):
        terms = [(by[(q, fid)].probability - by[(q, fid)].outcome) ** 2 for q in shared]
        clipped = [
            (min(max(by[(q, fid)].probability, CLIP_LOW), CLIP_HIGH) - by[(q, fid)].outcome) ** 2
            for q in shared
        ]
        got = quality["models"][fid]
        assert got["brier"] == pytest.approx(sum(terms) / len(terms), abs=1e-12)
        assert got["brier_clipped"] == pytest.approx(sum(clipped) / len(clipped), abs=1e-12)


def test_dataset_card_shows_the_audit_command_and_citation(built: tuple[Path, dict]) -> None:
    out, m = built
    card = (out / "README.md").read_text()
    summary = json.loads((out / "standings" / "summary.json").read_text())
    assert card == dataset_card(m, summary)
    repo = "Jash700/forecast-arena"
    assert audit_commands(repo, m.get("official_start")) in card
    assert citation(repo, str(m["last_sealed_day"])[:4]) in card
    assert "## Citation" in card and "## Columns" in card and "license: cc-by-4.0" in card
    # the command names the adapter that exists and options it really has
    from arena.cli import main

    cmd = main.commands["hub"].commands["audit-input"]  # type: ignore[attr-defined]
    opts = {o for p in cmd.params for o in p.opts}
    for flag in re.findall(r"--[a-z-]+", audit_commands(repo, "2026-11-23").split("\n")[0]):
        assert flag in opts, flag


def test_readme_command_uses_the_real_flags() -> None:
    readme = (ROOT / "docs" / "USAGE.md").read_text()
    line = next(x for x in readme.splitlines() if "hub audit-input" in x)
    from arena.cli import main

    cmd = main.commands["hub"].commands["audit-input"]  # type: ignore[attr-defined]
    opts = {o for p in cmd.params for o in p.opts}
    assert set(re.findall(r"--[a-z-]+", line)) <= opts


def test_space_card_numbers_and_citation() -> None:
    """Every number on the Space card is checked: tools, tables, licence, year, namespace."""
    text = SPACE_README.read_text()
    tree = ast.parse((ROOT / "apps" / "hf_space" / "app.py").read_text())
    tools = next(
        ast.literal_eval(n.value)
        for n in tree.body
        if isinstance(n, ast.Assign) and any(getattr(t, "id", "") == "TOOLS" for t in n.targets)
    )
    assert len(tools) == 5 and "five read-only tools" in text
    tables = ("forecasts", "questions", "resolutions", "skips")
    assert set(tables) == set(COLUMN_DOCS) and "four tables" in text
    assert all(f"`{t}`" in text for t in tables)
    assert "license: mit" in text and (ROOT / "LICENSE").read_text().startswith("MIT License")
    assert citation("Jash700/forecast-arena", "2026") in text
    root_readme = (ROOT / "README.md").read_text()
    assert "huggingface.co/datasets/Jash700/forecast-arena" in root_readme
    years = set(re.findall(r"\b(20\d\d)\b", text))
    assert years == {str(date(2026, 1, 1).year)}
