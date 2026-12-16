"""T560: the Space's core answers what the MCP server answers, from the Hub copy alone."""

from __future__ import annotations

import gzip
import json
import math
import shutil
import sys
from pathlib import Path
from typing import Any

import pytest

from arena.hub import policy
from arena.hub.dataset import build_dataset
from arena.hub.reader import EstimateRefused, HubBenchmark
from arena.hub.replay import (
    LABEL,
    NotCalibrated,
    Row,
    calibration_record,
    load_rows,
    platt_from_scores,
    recorded,
    replay,
    runtime_maps,
)
from arena.ledger import Ledger
from arena.mcp_server import Benchmark, SqlRefused
from arena.scoring.core import excluded

ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / "evals" / "results"


@pytest.fixture(scope="module")
def e2e(tmp_path_factory: pytest.TempPathFactory) -> Ledger:
    sys.path.insert(0, str(ROOT / "tests" / "e2e"))
    from test_e2e import run_schedule

    return run_schedule(tmp_path_factory.mktemp("space") / "ledger")


@pytest.fixture(scope="module")
def pair(e2e: Ledger, tmp_path_factory: pytest.TempPathFactory) -> tuple[Benchmark, HubBenchmark]:
    out = tmp_path_factory.mktemp("spaceds") / "ds"
    build_dataset(e2e, out, results_dir=RESULTS, namespace="ns")
    return Benchmark(e2e), HubBenchmark(out)


def test_list_questions_agree(pair: tuple[Benchmark, HubBenchmark]) -> None:
    local, hub = pair
    domains = {q["domain"] for q in hub.questions}
    for domain in [None, *sorted(domains)]:
        for status in ("all", "open", "resolved"):
            assert hub.list_questions(domain, status, 200) == local.list_questions(
                domain, status, 200
            )  # type: ignore[arg-type]
    assert len(hub.list_questions(limit=5)) == 5


def test_get_question_agrees(pair: tuple[Benchmark, HubBenchmark]) -> None:
    local, hub = pair
    for qid in hub.by_id:
        a, b = local.get_question(qid), hub.get_question(qid)
        if excluded(local.rec, qid) or not policy.keeps_values(a["domain"]):
            # the copy keeps eligible first resolutions only and redacts denied values
            a.pop("observed_value")
            assert b.pop("observed_value") is None
        assert a == b, qid
    with pytest.raises(ValueError):
        hub.get_question("no-such-question")


def test_leaderboards_agree(pair: tuple[Benchmark, HubBenchmark]) -> None:
    local, hub = pair
    for domain in [None, *sorted({q["domain"] for q in hub.questions})]:
        assert hub.leaderboard(domain) == local.leaderboard(domain)
    assert hub.leaderboard("unknown")["rows"] == local.leaderboard("unknown")["rows"] == []


def test_sql_agrees_and_stays_read_only(pair: tuple[Benchmark, HubBenchmark]) -> None:
    local, hub = pair
    for query in (
        "SELECT forecaster_id, count(*) AS n FROM forecasts GROUP BY ALL ORDER BY ALL",
        "SELECT * FROM questions ORDER BY question_id",
        "SELECT * FROM forecasts ORDER BY ALL",
        "WITH r AS (SELECT * FROM resolutions) SELECT count(*) FROM r",
    ):
        a, b = local.run_sql(query), hub.run_sql(query)
        if "resolutions" not in query:
            assert a == b, query
    for bad in (
        "DROP TABLE forecasts",
        "SELECT 1; SELECT 2",
        "COPY forecasts TO 'x.csv'",
        "INSERT INTO skips VALUES ('a','b','c')",
    ):
        with pytest.raises(SqlRefused):
            hub.run_sql(bad)
    with pytest.raises(Exception, match=r"(?i)external|disabled|permission"):
        hub.run_sql("SELECT * FROM read_csv('/etc/hostname')")
    assert hub.run_sql("SELECT * FROM range(1000)")["truncated"] is True


def test_stamp_names_the_seal(pair: tuple[Benchmark, HubBenchmark]) -> None:
    _, hub = pair
    s = hub.stamp()
    assert s["chain_sha256"] and s["last_sealed_day"] == "2026-10-25"


# ----- estimates -----------------------------------------------------------------------------

DIST = {"kind": "normal", "mean": 100.0, "sd": 10.0}


@pytest.fixture
def with_estimates(pair: tuple[Benchmark, HubBenchmark], tmp_path: Path) -> HubBenchmark:
    _, hub = pair
    folder = tmp_path / "ds"
    shutil.copytree(hub.folder, folder)
    est = {
        "label": "Estimate from this morning's model, not a locked forecast.",
        "gate": {"power": "met", "weather": "not met", "markets": "not yet measured"},
        "estimates": [
            {
                "domain": "power",
                "entity": "DE_LU",
                "variable": "mean",
                "target": "2026-10-26",
                "batch": "2026-10-25",
                "unit": "EUR/MWh",
                "dist": DIST,
            },
            {
                "domain": "markets",
                "entity": "EURUSD",
                "variable": "close",
                "target": "2026-10-26",
                "batch": "2026-10-25",
                "unit": None,
                "dist": DIST,
            },
        ],
    }
    (folder / "derived" / "estimates.json").write_text(json.dumps(est))
    return HubBenchmark(folder)


def test_estimate_uses_the_published_distribution(with_estimates: HubBenchmark) -> None:
    from arena.lab.estimates import prob_above, prob_below

    r = with_estimates.estimate_probability("power", "DE_LU", "mean", 110.0, "above")
    assert r["probability"] == round(prob_above(DIST, 110.0), 4)
    assert r["calibration"] == "check passed for this topic"
    assert "not a locked forecast" in r["label"]
    b = with_estimates.estimate_probability("markets", "EURUSD", "close", 90.0, "below")
    assert b["probability"] == round(prob_below(DIST, 90.0), 4)
    assert b["calibration"] == "not yet measured for this topic"
    assert {
        "domain": "power",
        "entity": "DE_LU",
        "variable": "mean",
        "target": "2026-10-26",
        "unit": "EUR/MWh",
    } in with_estimates.estimate_options()


def test_closed_topic_is_refused_with_its_measured_reason(with_estimates: HubBenchmark) -> None:
    with pytest.raises(EstimateRefused, match=r"H-EST1.*not met"):
        with_estimates.estimate_probability("weather", "Berlin", "tmax", 20.0)
    with pytest.raises(EstimateRefused, match="not redistributed"):
        with_estimates.estimate_probability("crypto", "bitcoin", "close", 1.0)
    with pytest.raises(EstimateRefused, match="no distribution"):
        with_estimates.estimate_probability("power", "FR", "mean", 1.0)


# ----- replay ----------------------------------------------------------------------------------


class FakeScorer:
    def __init__(self, margins: dict[str, float] | Exception, model: str = "fake") -> None:
        self.margins, self.model = margins, model
        self.calls: list[str] = []

    def margin(self, system: str, user: str) -> float:
        self.calls.append(user)
        if isinstance(self.margins, Exception):
            raise self.margins
        return self.margins.get(user, 0.0)


def _sig(x: float) -> float:
    return 1 / (1 + math.exp(-x))


def _scores() -> list[dict[str, Any]]:
    out = []
    for variant, (a, b) in {"base_1_5b": (0.1, -0.2), "qlora_1_5b": (2.0, 0.5)}.items():
        for i, m in enumerate((-1.0, 0.0, 0.5, 1.0)):
            out.append(
                {
                    "id": f"v{i}",
                    "split": "val",
                    "variant": variant,
                    "margin": m,
                    "p": _sig(a * m + b),
                    "outcome": 1,
                }
            )
        out.append(
            {
                "id": "q1",
                "split": "test_oct",
                "variant": variant,
                "margin": 0.25,
                "p": _sig(a * 0.25 + b),
                "outcome": 1,
            }
        )
    return out


ROW = Row("q1", "test_oct", "2026-10-01", "mean_gt", "sys", "prompt", 1, 0.6)


def test_platt_maps_are_read_back_not_fitted() -> None:
    scores = _scores()
    a, b = platt_from_scores(scores, "qlora_1_5b")
    assert (round(a, 9), round(b, 9)) == (2.0, 0.5)
    scores.append(
        {"id": "v9", "split": "val", "variant": "qlora_1_5b", "margin": 3.0, "p": 0.6, "outcome": 0}
    )
    with pytest.raises(ValueError, match="not one Platt map"):
        platt_from_scores(scores, "qlora_1_5b")
    with pytest.raises(ValueError, match="no recorded"):
        platt_from_scores(_scores(), "lora_0_5b")


def test_replay_compares_with_the_recorded_row() -> None:
    scores = _scores()
    maps = {v: platt_from_scores(scores, v) for v in ("base_1_5b", "qlora_1_5b")}
    scorers = {
        "base_1_5b": FakeScorer({"prompt": 0.25}),
        "qlora_1_5b": FakeScorer({"prompt": 0.25}),
    }
    out = replay(ROW, scorers, maps, recorded(scores))
    assert out["label"] == LABEL and out["outcome"] == "YES" and not out["edited"]
    for arm in ("base_1_5b", "qlora_1_5b"):
        assert out["arms"][arm]["difference"] == 0.0
        assert out["arms"][arm]["probability"] == out["arms"][arm]["recorded_probability"]
    edited = replay(ROW, scorers, maps, recorded(scores), user="edited prompt")
    assert edited["edited"] and "recorded_probability" not in edited["arms"]["qlora_1_5b"]
    assert scorers["qlora_1_5b"].calls[-1] == "edited prompt"


def test_failed_model_call_is_an_error_never_a_number() -> None:
    scores = _scores()
    maps = {v: platt_from_scores(scores, v) for v in ("base_1_5b", "qlora_1_5b")}
    scorers = {
        "base_1_5b": FakeScorer(RuntimeError("GPU allowance used up")),
        "qlora_1_5b": FakeScorer({"prompt": float("nan")}),
    }
    out = replay(ROW, scorers, maps, recorded(scores))
    for arm in ("base_1_5b", "qlora_1_5b"):
        assert set(out["arms"][arm]) == {"error"}
    assert "GPU allowance used up" in out["arms"]["base_1_5b"]["error"]


def test_rows_load_from_the_hub_layout(tmp_path: Path) -> None:
    (tmp_path / "data").mkdir()
    for split in ("test_oct", "test_nov"):
        src = ROOT / "lab" / "data" / "forecast-sft" / f"{split}.jsonl.gz"
        shutil.copy(src, tmp_path / "data" / f"{split}.jsonl.gz")
    rows = load_rows(tmp_path)
    data = json.loads((ROOT / "lab" / "data" / "forecast-sft" / "manifest.json").read_text())
    assert len(rows) == data["splits"]["test_oct"]["rows"] + data["splits"]["test_nov"]["rows"]
    with gzip.open(tmp_path / "data" / "test_oct.jsonl.gz", "rt") as fh:
        first = json.loads(fh.readline())
    assert rows[0].id == first["id"] and rows[0].user == first["user"]


def _val_row(i: int, outcome: int, split: str = "val") -> Row:
    return Row(f"q{i}", split, "2026-07-01", "t", "sys", f"user {i}", outcome, 0.5)


def test_a_map_belongs_to_its_runtime() -> None:
    """Brief trap 5: the recorded runtime reads its maps back; any other needs its own run."""
    scores = [
        {"id": f"v{i}", "split": "val", "variant": arm, "margin": m, "p": 1 / (1 + math.exp(-m))}
        for arm in ("base_1_5b", "qlora_1_5b")
        for i, m in enumerate((-1.0, 1.0))
    ]
    assert runtime_maps("nf4", scores, None)["qlora_1_5b"] == pytest.approx((1.0, 0.0))
    with pytest.raises(NotCalibrated):
        runtime_maps("fp16", scores, None)
    with pytest.raises(NotCalibrated):  # a map of another runtime is refused
        runtime_maps("fp16", scores, {"runtime": "nf4", "maps": {}})
    own = {"runtime": "fp16", "maps": {"base_1_5b": [1, 2], "qlora_1_5b": [3, 4]}}
    assert runtime_maps("fp16", scores, own) == {"base_1_5b": (1.0, 2.0), "qlora_1_5b": (3.0, 4.0)}


def test_calibration_record_is_fitted_on_validation_rows_only() -> None:
    rows = [_val_row(i, i % 2) for i in range(6)]
    margins = [{"base_1_5b": float(i), "qlora_1_5b": float(-i)} for i in range(6)]
    seen: list[list[float]] = []

    def fit(m: Any, y: Any) -> tuple[float, float]:
        seen.append(list(m))
        assert list(y) == [r.outcome for r in rows]
        return (0.1234567, -2.0)

    rec = calibration_record(rows, margins, fit, {"runtime": "fp16"})
    assert rec["maps"] == {"base_1_5b": [0.123457, -2.0], "qlora_1_5b": [0.123457, -2.0]}
    assert seen == [[float(i) for i in range(6)], [float(-i) for i in range(6)]]
    assert rec["n_rows"] == 6 and rec["rows"][1] == {
        "id": "q1",
        "outcome": 1,
        "base_1_5b": 1.0,
        "qlora_1_5b": -1.0,
    }
    with pytest.raises(ValueError, match="validation only"):
        calibration_record([*rows[:5], _val_row(9, 1, "test_oct")], margins, fit, {})
    bad = [*margins[:5], {"base_1_5b": math.nan, "qlora_1_5b": 0.0}]
    with pytest.raises(ValueError, match="not a number"):
        calibration_record(rows, bad, fit, {})
    with pytest.raises(ValueError, match="one margin pair"):
        calibration_record(rows, margins[:5], fit, {})
    zeros = [{"base_1_5b": 0.0, "qlora_1_5b": float(i)} for i in range(6)]
    with pytest.raises(ValueError, match="degenerate"):  # the all-zero run of 2026-12-16
        calibration_record(rows, zeros, fit, {})
