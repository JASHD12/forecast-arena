# ruff: noqa: E501
"""T497: the agent improvement loop (feedback, proposal checks, gate, round, CLI), all with fakes."""

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from click.testing import CliRunner

from arena.agent.forecaster import AgentForecaster
from arena.cli import main
from arena.lab import improve_loop as il
from arena.llm import prompts

PROMPT = (
    "You forecast. Use at most {max_calls} calls.\nBe calibrated.\n\n"
    "When you are done, answer with exactly one JSON object:\n"
    '{"probability": <number>, "rationale": "<text>", "key_factors": []}\n'
)


def _row(qid: str, day: str, p: float | None, y: int, skip: str | None = None) -> dict[str, Any]:
    return {
        "question_id": qid,
        "day": day,
        "outcome": y,
        "probability": p,
        "skip": skip,
        "detail": None,
    }


def _out(rows: list[dict[str, Any]], tokens: int = 100, cost: float = 0.0) -> il.EvalOutput:
    return il.EvalOutput(
        rows,
        {},
        {"n": len(rows), "input_tokens": tokens * len(rows), "output_tokens": 0},
        "v",
        cost,
    )


def _days(ps: list[float], ys: list[int]) -> list[dict[str, Any]]:
    return [
        _row(f"q{i}", f"2026-11-{1 + i % 10:02d}", p, y)
        for i, (p, y) in enumerate(zip(ps, ys, strict=True))
    ]


def test_export_and_feedback_numbers() -> None:
    rows = [
        _row("a", "d1", 0.9, 0),
        _row("b", "d1", 0.1, 0),
        _row("c", "d2", None, 1, "parse_failure"),
    ]
    traces = {
        "a": {
            "tool_calls": [
                {"tool": "search_news", "args": {}, "ok": False, "error": "x"},
                {"tool": "estimate_probability", "args": {}, "ok": False, "error": "y"},
            ]
        },
        "b": {"tool_calls": []},
    }
    recs = il.export_traces(rows, traces)
    assert (
        recs[0]["schema"] == 1
        and recs[0]["brier"] == pytest.approx(0.81)
        and recs[2]["brier"] is None
    )
    fb = il.feedback(recs)
    assert fb["answered"] == 2 and fb["parse_failures"] == 1 and fb["no_tool_questions"] == 2
    assert fb["brier"] == pytest.approx((0.81 + 0.01) / 2)
    assert [m["question_id"] for m in fb["confident_misses"]] == ["a"]
    assert fb["unavailable_in_replay"] == {"search_news": 1}  # not counted as an agent fault
    assert fb["tool_errors"] == {"estimate_probability": 1}
    assert fb["worst"][0]["question_id"] == "a"


def _proposal(text: str) -> str:
    return json.dumps(
        {
            "diagnosis": ["d"],
            "edit": {"file": "agent_system", "new_text": text},
            "expected_effect": "e",
        }
    )


def test_proposal_checks() -> None:
    ok = PROMPT.replace("Be calibrated.", "Be calibrated and check the weekday pattern.")
    assert isinstance(il.parse_proposal(_proposal(ok), PROMPT), il.Proposal)
    assert "no JSON" in str(il.parse_proposal("sorry", PROMPT))
    assert "not the expected" in str(il.parse_proposal("{}", PROMPT))
    assert "placeholder" in str(
        il.parse_proposal(_proposal(ok.replace("{max_calls}", "4")), PROMPT)
    )
    assert "answer-format" in str(
        il.parse_proposal(_proposal(ok.replace("exactly one JSON object", "some text")), PROMPT)
    )
    assert "length" in str(il.parse_proposal(_proposal(ok + "x" * 400), PROMPT))
    assert "equals" in str(il.parse_proposal(_proposal(PROMPT), PROMPT))
    bad = json.dumps({"edit": {"file": "agent_user", "new_text": ok}})
    assert "agent_system only" in str(il.parse_proposal(bad, PROMPT))


def test_candidate_files_are_never_overwritten(tmp_path: Path) -> None:
    (tmp_path / "agent_system_v1.md").write_text("old")
    (tmp_path / "agent_system_v9.md").write_text("old")
    assert il.next_version(tmp_path) == "v10"
    assert il.write_candidate(tmp_path, "a") == "v10"
    assert il.write_candidate(tmp_path, "b") == "v11"
    assert (tmp_path / "agent_system_v9.md").read_text() == "old"
    with pytest.raises(FileExistsError):  # noqa: PT012
        (tmp_path / "agent_system_v12.md").write_text("x")
        with (tmp_path / "agent_system_v12.md").open("x"):
            pass


def test_gate_accepts_a_clear_gain_and_rejects_the_rest() -> None:
    ys = [1, 0] * 20
    cur = _out(_days([0.5] * 40, ys))
    good = _out(_days([0.9 if y else 0.1 for y in ys], ys))
    g = il.gate(cur, good)
    assert g.accepted and g.diff is not None and g.diff < -0.005 and g.n == 40
    worse = il.gate(cur, _out(_days([0.1 if y else 0.9 for y in ys], ys)))
    assert not worse.accepted and any("difference" in r for r in worse.reasons)
    same = il.gate(cur, _out(_days([0.5] * 40, ys)))
    assert not same.accepted
    broken = _out(
        [
            *good.rows[:30],
            *[_row(f"z{i}", "2026-11-01", None, 1, "parse_failure") for i in range(10)],
        ]
    )
    assert any("parse rate" in r for r in il.gate(cur, broken).reasons)
    heavy = il.gate(cur, _out(good.rows, tokens=200))
    assert any("tokens" in r for r in heavy.reasons)
    assert not il.gate(_out([]), _out([])).accepted


def _items(n: int) -> list[Any]:
    return [object()] * n


def _evaluator(
    win: bool, cost: float = 0.0, log: list[tuple[str, str | None]] | None = None
) -> il.Evaluator:
    ys = [1, 0] * 20

    def evaluate(split: str, items: Any, version: str | None) -> il.EvalOutput:
        if log is not None:
            log.append((split, version))
        ps = [0.9 if y else 0.1 for y in ys] if (win and version) else [0.5] * 40
        return _out(_days(ps, ys), cost=cost)

    return evaluate


def _review(reply: str, cost: float = 0.0) -> il.Reviewer:
    return lambda system, user: (reply, cost)


def _round(
    tmp_path: Path, evaluate: il.Evaluator, review: il.Reviewer, **kw: Any
) -> il.RoundResult:
    return il.run_round(
        evaluate=evaluate, review=review, train=_items(3), validation=_items(3), test=_items(3),
        current_prompt=PROMPT, reviewer_system="sys", prompt_dir=tmp_path, **kw,
    )  # fmt: skip


def test_round_accepts_confirms_on_test_and_keeps_only_the_accepted_file(tmp_path: Path) -> None:
    (tmp_path / "agent_system_v9.md").write_text("old")
    good = _proposal(PROMPT.replace("Be calibrated.", "Be calibrated, use the data."))
    log: list[tuple[str, str | None]] = []
    r = _round(tmp_path, _evaluator(True, log=log), _review(good))
    assert r.accepted_version == "v10" and r.test_gate is not None and r.test_gate.accepted
    assert (tmp_path / "agent_system_v10.md").exists()
    assert ("test", "v10") in log and ("test", None) in log
    assert "confirmed" in il.verdict(r)
    assert "agent_system_v10.md" in il.handoff(r, round_id="r1")


def test_round_rejects_and_never_touches_the_test_set(tmp_path: Path) -> None:
    good = _proposal(PROMPT.replace("Be calibrated.", "Be calibrated, use the data."))
    log: list[tuple[str, str | None]] = []
    r = _round(tmp_path, _evaluator(False, log=log), _review(good))
    assert r.accepted_version is None and len(r.iterations) == 3
    assert all(s != "test" for s, _ in log)
    assert not list(tmp_path.glob("*.md")), "rejected candidates are removed again"
    assert "test set was not used" in il.verdict(r)


def test_invalid_proposals_are_recorded_and_fed_back(tmp_path: Path) -> None:
    seen: list[str] = []

    def review(system: str, user: str) -> tuple[str, float]:
        seen.append(user)
        return "not json", 0.0

    r = _round(tmp_path, _evaluator(True), review, max_iter=2)
    assert [i.status for i in r.iterations] == ["invalid_proposal"] * 2
    assert "proposal 1 was invalid" in seen[1]


def test_budget_stop_is_recorded(tmp_path: Path) -> None:
    good = _proposal(PROMPT.replace("Be calibrated.", "Be calibrated, use the data."))
    r = _round(tmp_path, _evaluator(False, cost=0.5), _review(good), max_usd=0.9)
    assert "budget stop" in r.stop_reason and len(r.iterations) < 3


def test_keep_accepted_false_removes_the_file(tmp_path: Path) -> None:
    good = _proposal(PROMPT.replace("Be calibrated.", "Be calibrated, use the data."))
    r = _round(tmp_path, _evaluator(True), _review(good), keep_accepted=False)
    assert r.accepted_version == "v1" and not list(tmp_path.glob("*.md"))


def test_result_is_a_valid_lab_result(tmp_path: Path) -> None:

    good = _proposal(PROMPT.replace("Be calibrated.", "Be calibrated, use the data."))
    r = _round(tmp_path, _evaluator(True), _review(good))
    lab = il.to_lab_result(
        r,
        created_at=datetime(2026, 12, 5, tzinfo=UTC),
        prereg_text="p",
        datasets={"a": "b"},
        versions={"current": "v"},
    )
    assert lab.experiment == "agent-improve-r1" and lab.kind == "evaluation"
    assert lab.metrics["test_candidate"]["n"] == 40 and any(
        p["split"] == "test" for p in lab.paired
    )


def test_prompt_override_changes_the_version_and_not_the_live_class() -> None:
    from arena.clock import FixedClock
    from arena.evals.golden import load
    from arena.evals.run import run
    from arena.llm.client import FakeLLM

    items, sha = load(Path("evals/golden/power-2026-11a.jsonl"))
    answer = json.dumps({"probability": 0.5, "rationale": "x", "key_factors": []})
    before = AgentForecaster(None).version()
    out: list[dict[str, Any]] = []
    for ap in (None, {"agent_system": "v2"}):
        sink: dict[str, Any] = {}
        res = run(items[:2], {"agent": FakeLLM(lambda s, t, tools: answer)}, FixedClock(datetime(2026, 12, 5, tzinfo=UTC)),
                  golden="g", golden_sha256=sha, agent_prompts=ap, trace_sink=sink)  # fmt: skip
        out.append(res)
        assert set(sink["agent"]) == {r["question_id"] for r in res["rows"]}
    assert out[0]["versions"]["agent"] != out[1]["versions"]["agent"]
    assert AgentForecaster.prompt_versions == {} and AgentForecaster(None).version() == before
    assert prompts.fingerprint(AgentForecaster.prompt_files, "v1") in before


def test_dry_run_command_writes_result_traces_and_handoff(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)  # CI sets it; the refusal is what is tested
    g = "evals/golden/"
    res = CliRunner().invoke(
        main,
        ["lab", "improve-loop", "--train", g + "power-2026-10.jsonl", "--validation", g + "power-2026-11a.jsonl",
         "--test", g + "replay-weather-attention-2026-11-25.jsonl", "--out", str(tmp_path), "--dry-run"],
    )  # fmt: skip
    assert res.exit_code == 0, res.output
    assert (tmp_path / "traces.jsonl").exists() and (tmp_path / "handoff.md").exists()
    doc = json.loads((tmp_path / "dry-agent-improve-r1.json").read_text())
    assert doc["experiment"] == "agent-improve-r1" and doc["cost_usd"] == 0.0
    assert not list(Path("src/arena/llm/prompts").glob("agent_system_v10.md"))
    live = CliRunner().invoke(
        main,
        ["lab", "improve-loop", "--train", g + "power-2026-10.jsonl", "--validation", g + "power-2026-11a.jsonl",
         "--test", g + "replay-weather-attention-2026-11-25.jsonl", "--out", str(tmp_path)],
    )  # fmt: skip
    assert live.exit_code == 2 and "GitHub Actions" in live.output


def test_workflow_is_manual_dry_by_default_and_spends_only_when_unticked() -> None:
    import yaml

    doc = yaml.safe_load(Path(".github/workflows/agent-improve.yml").read_text("utf-8"))
    on = doc.get("on", doc.get(True))
    assert list(on) == ["workflow_dispatch"]
    assert on["workflow_dispatch"]["inputs"]["dry_run"]["default"] is True
    assert doc["permissions"] == {"contents": "read"}
    text = Path(".github/workflows/agent-improve.yml").read_text("utf-8")
    assert "git push" not in text and "ledger" not in text.replace("no ledger", "")
