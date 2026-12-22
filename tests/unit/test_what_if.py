"""T626: another threshold for an electricity question, and what breaks first under load."""

from __future__ import annotations

import json
import shutil
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from factories import B, forecast, question

from arena.config import Settings
from arena.lab.estimates import prob_above
from arena.ledger import Ledger, layout
from arena.models import RunManifest
from arena.scoring.core import load
from arena.site.what_if import PAGES_LIMIT_BYTES, _nice, load_table, threshold_tool

ROOT = Path(__file__).resolve().parents[2]
WHAT_IF_JS = ROOT / "src/arena/site/static/what_if.js"
DIST: dict[str, Any] = {
    "kind": "quantiles",
    "levels": [0.1, 0.3, 0.5, 0.7, 0.9],
    "values": [60.0, 72.0, 80.0, 91.0, 110.0],
    "platt": {"coef": 0.52, "intercept": 0.12},
}


def _ml(p: float | None = None, dist: dict[str, Any] | None = DIST) -> tuple[Any, list[Any]]:
    q = question()
    published = prob_above(DIST, q.threshold) if p is None else p
    meta = {} if dist is None else {"dist": dist}
    return q, [forecast(q, "ml", published).model_copy(update={"meta": meta})]


def test_the_table_gives_the_published_number_at_the_real_threshold() -> None:
    q, fs = _ml()
    tool = threshold_tool(q, fs, {})
    assert tool is not None and len(tool["rows"]) == 5
    (real,) = [r for r in tool["rows"] if r["real"]]
    assert real["threshold"] == q.threshold
    assert real["p"] == pytest.approx(fs[0].probability, abs=0.001)
    ps = [r["p"] for r in tool["rows"]]
    assert ps == sorted(ps, reverse=True)
    script = tool["script"]
    assert q.threshold + script["from"] * script["step"] <= 60
    assert q.threshold + script["to"] * script["step"] >= 110


def test_no_section_without_a_distribution_or_when_it_disagrees() -> None:
    q, fs = _ml(dist=None)
    assert threshold_tool(q, fs, {}) is None
    q, fs = _ml(p=0.9)  # not what the distribution says
    assert threshold_tool(q, fs, {}) is None
    assert threshold_tool(q, [], {}) is None


def test_the_section_closes_when_the_check_of_estimates_failed() -> None:
    q, fs = _ml()
    assert threshold_tool(q, fs, {"power": "not met"}) == {"closed": True}
    assert (threshold_tool(q, fs, {"power": "met"}) or {})["closed"] is False


@pytest.mark.parametrize(("x", "want"), [(0.07, 0.05), (1, 1), (4.9, 2), (5, 5), (99, 50)])
def test_step_sizes_are_round(x: float, want: float) -> None:
    assert _nice(x) == pytest.approx(want)


def _run(job: str, start: str, end: str, usage: dict[str, int]) -> RunManifest:
    day = "2026-11-12T"
    return RunManifest(
        run_id=f"{B}-{job}-{start[:2]}",
        job=job,
        batch_date=B,
        status="ok",
        code_sha="x",
        started_at=datetime.fromisoformat(f"{day}{start}:00+00:00"),
        ended_at=datetime.fromisoformat(f"{day}{end}:00+00:00"),
        llm_usage=usage,
    )


def test_every_factor_can_be_recomputed_from_its_source(tmp_path: Path) -> None:
    led = Ledger(tmp_path)
    q = question()
    led.append(layout.questions_path(B), [q])
    results = ROOT / "evals" / "results"
    assert load_table(led, load(led), 1, results, ROOT) is None  # no run with an LLM yet
    used = {"requests": 9, "input_tokens": 400_000, "output_tokens": 100_000}
    led.write_json(layout.run_path(B, "morning", 1), _run("morning", "01:30", "02:00", used))
    led.write_json(layout.run_path(B, "morning", 2), _run("morning", "03:00", "03:10", {}))
    table = load_table(led, load(led), 250_000_000, results, ROOT)
    assert table is not None and table["questions"] == 1
    got = {r["name"]: r["factor"] for r in table["rows"]}
    cap = Settings.model_fields["llm_max_tokens_per_day"].default
    timing = json.loads((results / "ledger-timing-r1.json").read_text())
    cells = json.loads((results / "serve-load-r1.json").read_text())["cells"]
    one = next(c for c in cells if (c["mode"], c["clients"]) == ("single", 1))["calls_per_s"]
    scale = 1 / timing["ledger"]["questions"]
    lock_minutes = (q.lock_time - datetime(2026, 11, 12, 1, 30, tzinfo=UTC)).total_seconds() / 60
    want = {
        "Daily token cap": cap / 500_000,
        f"The {q.lock_time:%H:%M} UTC lock": lock_minutes / 30,
        "Time limit of the morning job": 90 / 30,
        "Size of the published site": PAGES_LIMIT_BYTES / 250_000_000,
        "Building the site": 45 * 60 / (timing["seconds"]["site_build"] * scale),
        "Checking the whole ledger": 45 * 60 / (timing["seconds"]["verify_chain"] * scale),
        "Prediction API, one process": 86_400 * one,
    }
    assert got == pytest.approx(want)
    factors = [r["factor"] for r in table["rows"]]
    assert factors == sorted(factors)


def test_rows_whose_source_is_missing_are_left_out(tmp_path: Path) -> None:
    led = Ledger(tmp_path / "l")
    led.append(layout.questions_path(B), [question()])
    run = _run("morning", "01:30", "02:00", {"requests": 1, "input_tokens": 10})
    led.write_json(layout.run_path(B, "morning", 1), run)
    table = load_table(led, load(led), 1000, tmp_path, tmp_path)
    assert table is not None and len(table["rows"]) == 3


@pytest.mark.skipif(shutil.which("node") is None, reason="needs Node")
def test_the_sliders_compute_what_the_tables_show() -> None:
    q, fs = _ml()
    tool = threshold_tool(q, fs, {})
    assert tool is not None
    script = json.dumps(tool["script"])
    code = f"const m=require({json.dumps(str(WHAT_IF_JS))}),t={script};console.log(JSON.stringify(["
    code += f"{json.dumps([r['threshold'] for r in tool['rows']])}.map(x=>m.chance(t,x)),"
    code += "m.thresholdAt({threshold:0.1,step:0.2},1),[0,100,200,300,30].map(m.factorAt),"
    code += "[m.used(1,1.84),m.used(10,1.84),m.used(1,5000)]]))"
    out = subprocess.run(["node", "-e", code], capture_output=True, text=True, check=True)
    chances, dust, factors, used = json.loads(out.stdout)
    assert chances == pytest.approx([r["p"] for r in tool["rows"]], abs=1e-9)
    assert dust == 0.3
    assert factors == [1, 10, 100, 1000, 2]
    assert used == ["54%", "✗ 543%", "<1%"]
