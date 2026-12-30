"""T653: an experiment page reads its verdict, names and tables from the result file."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from arena.lab.results import LabResult, lab_cards, load_lab_results
from arena.site.diffchart import diff_svg
from arena.site.lab_view import experiment_view, tables
from arena.site.plain import arm_name, plain_note

RESULTS = load_lab_results(Path(__file__).resolve().parents[2] / "evals" / "results")


def _row(diff: float, lo: float, hi: float) -> dict[str, object]:
    return {"label": "A against B", "diff": diff, "lo": lo, "hi": hi, "n": 40}


@pytest.mark.parametrize("r", RESULTS, ids=lambda r: r.experiment)
def test_every_committed_experiment_has_a_view_with_all_its_rows(r: LabResult) -> None:
    view = experiment_view(lab_cards([r])[0], {})
    assert sum(len(t["rows"]) for t in view["tables"]) == len(r.metrics)
    assert sum(len(g["rows"]) for g in view["groups"]) == len(view["pairs"])
    assert len(view["pairs"]) == sum("lo" in p for p in r.paired)
    for t in view["tables"]:
        assert all("_" not in row["name"] for row in t["rows"]), t
        assert t["columns"] and all(len(row["cells"]) == len(t["columns"]) for row in t["rows"])
    if view["pairs"]:  # the sentence and the word come from the same interval
        p = view["pairs"][0]
        word = "better" if p["hi"] < 0 else "worse" if p["lo"] > 0 else "no clear difference"
        assert view["verdict"]["chip"] == word


def test_an_interval_that_crosses_zero_is_never_drawn_as_a_win() -> None:
    rows = [_row(-0.02, -0.03, -0.01), _row(-0.01, -0.03, 0.01), _row(0.02, 0.01, 0.03)]
    svg = str(diff_svg(rows, "t"))
    assert re.findall(r"diff-(\w+)", svg) == ["better", "none", "worse"] * 2  # wide and phone


def test_the_best_value_needs_the_same_questions() -> None:
    same = {"a": {"n": 9, "brier": 0.2}, "b": {"n": 9, "brier": 0.3}}
    other = {"a": {"n": 9, "brier": 0.2}, "b": {"n": 5, "brier": 0.3}}
    for metrics, best in ((same, ["0.200"]), (other, [])):
        cells = [c for row in tables(metrics, [], "")[0]["rows"] for c in row["cells"]]
        assert [c["text"] for c in cells if c["best"]] == best


def test_names_and_notes() -> None:
    assert arm_name("qlora_1_5b") == "QLoRA 1.5B"
    assert arm_name("agent_skills") == "AI agent with skills"
    note = str(plain_note("`ml` beats agent_quant, see docs/lab/x_y.md <b>"))
    assert note.startswith("ML model beats AI agent with a calculator, see ")
    assert note.endswith("<code>docs/lab/x_y.md</code> &lt;b&gt;")
