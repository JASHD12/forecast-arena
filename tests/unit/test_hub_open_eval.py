"""T564: the open-weights arm is fixed before any call, capped, and kept off the lab budget."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

import pytest
from click.testing import CliRunner

from arena.hub import HubError
from arena.hub.open_eval import (
    COMPARATORS,
    MODELS,
    check_hf_budget,
    comparator_ids,
    hf_price,
    hf_spent,
    run_open_eval,
    select_models,
)
from arena.lab.results import check_budget, load_lab_results

ROOT = Path(__file__).resolve().parents[2]


def test_the_written_rule_picks_the_pinned_models() -> None:
    snap = json.loads((ROOT / "lab" / "prereg" / "hf-open-r1-candidates.json").read_text())
    assert select_models(snap["candidates"]) == [m.model for m in MODELS]
    prereg = (ROOT / "lab" / "prereg" / "hf-open-r1.md").read_text()
    by_id = {c["id"]: c for c in snap["candidates"]}
    for m in MODELS:
        c = by_id[m.model]
        assert (c["sha"], c["licence"], c["params"], c["provider"]) == (
            m.hub_sha,
            m.licence,
            m.parameters,
            m.provider,
        )
        assert (c["pricing"]["input"], c["pricing"]["output"]) == m.price
        assert m.model in prereg and m.hub_sha in prereg


def test_comparator_files_are_pinned() -> None:
    assert len(comparator_ids(ROOT, "power-2026-11a.jsonl")) == 90
    assert len(comparator_ids(ROOT, "replay-weather-attention-2026-11-25.jsonl")) == 120


def test_a_changed_comparator_is_refused(tmp_path: Path) -> None:
    rel = COMPARATORS["power-2026-11a.jsonl"][0]
    (tmp_path / rel).parent.mkdir(parents=True)
    shutil.copy(ROOT / rel, tmp_path / rel)
    with (tmp_path / rel).open("a") as fh:
        fh.write("\n")
    with pytest.raises(HubError, match="changed"):
        comparator_ids(tmp_path, "power-2026-11a.jsonl")


def test_prices_only_for_pinned_routes() -> None:
    assert hf_price("openai_compatible", MODELS[0].routed) == MODELS[0].price
    assert hf_price("openai_compatible", MODELS[0].model) is None  # provider must be pinned
    assert hf_price("openai_compatible", "someone/else:cheap") is None


def _write(d: Path, name: str, created: str, cost: float) -> None:
    (d / name).write_text(json.dumps({"created_at": created, "cost_usd": cost}))


def test_hf_credit_is_separate_from_the_lab_budget(tmp_path: Path) -> None:
    _write(tmp_path, "hf-open-r1.json", "2026-12-20T10:00:00+00:00", 0.70)
    _write(tmp_path, "hf-serve-r1.json", "2026-12-21T10:00:00+00:00", 0.90)
    _write(tmp_path, "hf-old.json", "2026-11-20T10:00:00+00:00", 1.90)
    assert hf_spent(tmp_path, "2026-12") == 1.60
    assert check_hf_budget(tmp_path, "2026-12", 0.40) == 1.60
    with pytest.raises(HubError, match=r"monthly 2\.00"):
        check_hf_budget(tmp_path, "2026-12", 0.41)
    # the lab budget never reads hf-*.json
    lab = load_lab_results(ROOT / "evals" / "results")
    assert all(not r.experiment.startswith("hf-") for r in lab)
    check_budget(lab)


class Recorder:
    def __init__(self, cost_tokens: tuple[int, int] = (1000, 60), fail: bool = False) -> None:
        self.bodies: list[dict[str, Any]] = []
        self.tokens, self.fail = cost_tokens, fail

    def __call__(self, url: str, headers: dict[str, str], body: bytes) -> tuple[int, bytes]:
        assert url == "https://router.huggingface.co/v1/chat/completions"
        self.bodies.append(json.loads(body))
        if self.fail:
            return 200, b'{"choices": [{"message": {"role": "assistant", "content": "no idea"}}]}'
        reply = {
            "choices": [
                {
                    "message": {
                        "role": "assistant",
                        "content": json.dumps(
                            {"probability": 0.42, "rationale": "r", "key_factors": []}
                        ),
                    },
                    "finish_reason": "stop",
                }
            ],
            "usage": {"prompt_tokens": self.tokens[0], "completion_tokens": self.tokens[1]},
        }
        return 200, json.dumps(reply).encode()


def _clients(rec: Recorder) -> Any:
    from arena.llm.openai_compatible import OpenAICompatibleLLM

    return lambda m: OpenAICompatibleLLM(
        m.routed,
        "k",
        "https://router.huggingface.co/v1",
        post=rec,
        retries=0,
        extra_body=dict(m.extra),
    )


def test_every_model_answers_the_comparator_questions_with_its_pinned_fields() -> None:
    from arena.clock import FixedClock

    rec = Recorder()
    clock = FixedClock(
        __import__("datetime").datetime(2026, 12, 20, tzinfo=__import__("datetime").UTC)
    )
    runs, spent = run_open_eval(ROOT, ["power-2026-11a.jsonl"], _clients(rec), clock)
    assert [r["open_model"]["model"] for r in runs] == [m.model for m in MODELS]
    for r in runs:
        assert {row["question_id"] for row in r["rows"]} == set(
            comparator_ids(ROOT, "power-2026-11a.jsonl")
        )
        assert all(row["probability"] == 0.42 for row in r["rows"])
    models = [b["model"] for b in rec.bodies]
    assert set(models) == {m.routed for m in MODELS}
    for b in rec.bodies:
        assert b["temperature"] == 0.0 and b["max_completion_tokens"] <= 4096
        assert ("reasoning_effort" in b) == b["model"].startswith("deepseek-ai/")
    expected = sum(90 * (1000 * m.price[0] + 60 * m.price[1]) / 1e6 for m in MODELS)
    assert spent == pytest.approx(expected, abs=1e-6)


def test_the_cap_turns_calls_into_skips_never_numbers() -> None:
    from datetime import UTC, datetime

    from arena.clock import FixedClock

    rec = Recorder()
    runs, spent = run_open_eval(
        ROOT,
        ["power-2026-11a.jsonl"],
        _clients(rec),
        FixedClock(datetime(2026, 12, 20, tzinfo=UTC)),
        cap_usd=0.01,
    )
    rows = [row for r in runs for row in r["rows"]]
    skipped = [row for row in rows if row["probability"] is None]
    assert skipped and all(row["skip"] for row in skipped)
    assert spent <= 0.01 + 1e-9


def test_cli_dry_run_and_refusals(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from arena.cli import main

    monkeypatch.chdir(ROOT)
    res = CliRunner().invoke(main, ["hub", "open-eval", "--fake", "--out", str(tmp_path)])
    assert res.exit_code == 0, res.output
    data = json.loads((tmp_path / "fake-hf-open-r1.json").read_text())
    assert data["kind"] == "fake" and data["cost_usd"] == 0.0 and len(data["runs"]) == 6
    assert not list(tmp_path.glob("hf-*.json"))  # a dry run never counts as spend
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    res = CliRunner().invoke(main, ["hub", "open-eval", "--out", str(tmp_path)])
    assert res.exit_code != 0 and "GitHub Actions" in res.output
    res = CliRunner().invoke(main, ["hub", "open-eval", "--fake", "--max-usd", "0.81"])
    assert res.exit_code != 0 and "0.80" in res.output
