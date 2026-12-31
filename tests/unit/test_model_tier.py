"""T664: the model comparison (lab/prereg/model-tier-r1.md). No network, no model call."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
import yaml
from click.testing import CliRunner

from arena.cli import main
from arena.evals.from_ledger import LedgerBuild, keep
from arena.evals.golden import load
from arena.lab import model_tier as mt
from arena.lab.results import LabResult, card_markdown, lab_cards
from arena.llm.client import FakeLLM
from arena.site.lab_view import experiment_view

ROOT = Path(__file__).parents[2]
ITEMS, SHA = load(ROOT / mt.GOLDEN)
ML = json.loads((ROOT / mt.ML_PROBS).read_text(encoding="utf-8"))


def _run(arm: str, skill: float, *, miss: int = 0, n: str = "1") -> dict[str, Any]:
    """An eval run whose probabilities sit `skill` away from one half, on the right side."""
    rows = [
        {
            "variant": mt.VARIANT,
            "question_id": i.question.question_id,
            "probability": None if k < miss else 0.5 + (skill if i.outcome else -skill),
        }
        for k, i in enumerate(ITEMS)
    ]
    m = {"model": mt.ARMS[arm], "n": len(ITEMS), "answered": len(ITEMS) - miss}
    return {
        "run_id": f"eval-{arm}-{n}",
        "created_at": f"2027-01-0{n}T00:00:00+00:00",
        "golden_sha256": SHA,
        "n_items": len(ITEMS),
        "versions": {mt.VARIANT: "v"},
        "metrics": {mt.VARIANT: {**m, "cost_usd": 0.42, "output_tokens": 42000}},
        "rows": rows,
    }


def _build(*runs: dict[str, Any]) -> LabResult:
    return mt.build(runs, ML, golden_path=ROOT / mt.GOLDEN, prereg_path=ROOT / mt.PREREG)


def _pair(r: LabResult, a: str, b: str) -> dict[str, Any]:
    return next(p for p in r.paired if (p["a"], p["b"]) == (a, b))


def test_the_frozen_questions_are_those_of_the_read_out() -> None:
    data = json.loads((ROOT / "docs/report/readout.json").read_text(encoding="utf-8"))
    r1 = data["readout"]["r1"]
    days = sorted(i.question.batch_date.isoformat() for i in ITEMS)
    assert (len(ITEMS), days[0], days[-1]) == (
        r1["common_questions"], r1["first_day"], r1["last_day"],
    )  # fmt: skip
    assert ML["golden_sha256"] == SHA and len(ML["probabilities"]) == len(ITEMS)
    # rebuilt from the frozen files, `ml` and the base rate score what the read-out published
    metrics = _build(_run("haiku-5.5", 0.1)).metrics
    published = next(p for p in r1["overall"] if p["b"] == "base_rate")
    assert metrics["ml / all"]["brier"] == pytest.approx(published["brier_a"], abs=1e-4)
    assert metrics["base_rate / all"]["brier"] == pytest.approx(published["brier_b"], abs=1e-4)


def test_a_clearly_better_model_is_called_better_and_an_equal_one_is_not() -> None:
    r = _build(_run("haiku-5.5", 0.1), _run("sonnet-5.6", 0.1), _run("opus-5.6", 0.4))
    assert _pair(r, "opus-5.6", "haiku-5.5")["label"] == "supported: opus-5.6 is better"
    assert _pair(r, "sonnet-5.6", "haiku-5.5")["label"] == "no difference shown"
    assert r.metrics["opus-5.6 / cost"]["cost_usd_per_1k"] == 1.0
    assert r.cost_usd == pytest.approx(3 * 0.42)
    assert any("fable-5.2" in n for n in r.notes)  # an arm that did not run is named


def test_an_arm_that_did_not_run_does_not_help_the_others() -> None:
    row = {"a": "x", "b": "y", "diff": -0.1, "lo": -0.2, "hi": -0.01, "p_value": 0.02}
    assert mt._family([dict(row)], 1)[0]["label"].startswith("supported")
    alone = mt._family([dict(row)], 3)[0]
    assert alone["p_holm"] == pytest.approx(0.06) and alone["label"] == "no difference shown"


def test_an_arm_with_many_gaps_is_reported_but_not_compared() -> None:
    r = _build(_run("haiku-5.5", 0.1), _run("opus-5.6", 0.4, miss=30))
    assert not [p for p in r.paired if p["a"] == "opus-5.6"]
    assert r.metrics["opus-5.6 / cost"]["n"] == len(ITEMS) - 30
    with pytest.raises(ValueError, match="nothing to compare with"):
        _build(_run("haiku-5.5", 0.1, miss=30))


def test_a_repeat_measures_the_movement_between_identical_runs() -> None:
    r = _build(_run("haiku-5.5", 0.1), _run("opus-5.6", 0.2), _run("opus-5.6", 0.3, n="2"))
    row = r.metrics["opus-5.6 / repeats"]
    assert (row["runs"], row["mean_change_between_runs"]) == (2, 0.1)
    assert _pair(r, "opus-5.6, average of 2 runs", "opus-5.6")["diff"] < 0
    assert r.metrics["opus-5.6 / all"]["brier"] == pytest.approx(0.09)  # the first run counts


def test_what_does_not_belong_is_refused() -> None:
    good = _run("haiku-5.5", 0.1)
    for bad, words in (
        ({**good, "golden_sha256": "x"}, "another question file"),
        ({**good, "n_items": 20}, "pilot"),
        ({**good, "metrics": {mt.VARIANT: {"model": "claude-opus-5-5"}}}, "not an arm"),
    ):
        with pytest.raises(ValueError, match=words):
            _build(bad)
    with pytest.raises(ValueError, match="is missing"):
        _build(_run("opus-5.6", 0.1))


def test_a_question_that_cannot_be_rebuilt_stops_the_freeze() -> None:
    build, wanted = LedgerBuild(items=list(ITEMS[:3])), ITEMS[0].question.question_id
    kept = keep(build, {wanted}, "r1")
    assert len(kept.items) == 1 and kept.dropped == {"not compared in read-out r1": 2}
    with pytest.raises(ValueError, match="cannot be rebuilt"):
        keep(build, {wanted, "gone"}, "r1")


def test_the_workflow_changes_no_live_setting_and_needs_a_dollar_cap() -> None:
    text = (ROOT / ".github/workflows/llm-eval.yml").read_text(encoding="utf-8")
    doc = yaml.safe_load(text)
    inputs = doc.get("on", doc.get(True))["workflow_dispatch"]["inputs"]
    assert set(inputs["model"]["options"]) == {"configured", *mt.ARMS.values()}
    assert inputs["model"]["default"] == "configured"
    assert mt.GOLDEN.name in inputs["golden"]["options"]
    assert "a chosen model needs max_usd" in text and "gh variable" not in text


def test_the_dollar_cap_stops_a_run_and_leaves_recorded_skips(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    class Priced(FakeLLM):
        provider = "anthropic"

        def __init__(self) -> None:
            super().__init__(lambda *_: '{"probability": 0.6, "rationale": "r", "key_factors": []}')
            self.model = "claude-opus-5-6"

    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setattr("arena.llm.factory.client_from_settings", lambda _: Priced())
    args = ["eval", "run", "--golden", str(ROOT / mt.GOLDEN), "--variant", mt.VARIANT]
    args += ["--limit", "10", "--max-tokens", "3000000", "--out", str(tmp_path)]
    # one worst case (two attempts) fits under the first cap, all ten under the second
    for cap, all_answered in (("0.0001", False), ("5", True)):
        got = CliRunner().invoke(main, [*args, "--max-usd", cap])
        assert got.exit_code == 0, got.output
        res = json.loads(max(tmp_path.glob("eval-*.json")).read_text(encoding="utf-8"))
        m = res["metrics"][mt.VARIANT]
        assert m["answered"] == (10 if all_answered else 0)
        assert m["skips"] == ({} if all_answered else {"budget_exhausted": 10})
        for f in tmp_path.glob("eval-*.json"):
            f.unlink()


def test_card_and_page_follow_the_registered_reading_not_the_interval_alone() -> None:
    path = ROOT / "evals" / "results" / "lab-model-tier-r1.json"
    r = LabResult.model_validate(json.loads(path.read_text(encoding="utf-8")))
    pair = _pair(r, "opus-5.6", "ml")
    assert pair["hi"] < 0 and pair["label"] == "no difference shown"  # Holm-adjusted p above 0.05
    line = next(x for x in card_markdown(r).splitlines() if "opus-5.6 minus ml" in x)
    assert "Holm-adjusted p 0.093: no difference shown" in line
    view = experiment_view(lab_cards([r])[0], {})
    kinds = {p["label"]: p["kind"] for p in view["pairs"]}
    assert kinds["Opus 5.6 against ML model"] == "none"
    assert kinds["Opus 5.6 against Haiku 5.5"] == "better"
    text = mt.summary(r)
    assert "Shown better than Haiku 5.5: Fable 5.2 and Opus 5.6." in text
    assert "Shown better than the classical model: none of the models." in text
