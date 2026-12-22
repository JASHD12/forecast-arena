"""T623: the fair game. The round depends on question ids only; nothing later than the forecast is
shown before the guess; the personal link is read strictly."""

from __future__ import annotations

import gzip
import json
import shutil
import subprocess
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from factories import B, forecast, question, resolution

from arena.clock import FixedClock
from arena.ledger import Ledger, layout
from arena.models import question_id_for
from arena.scoring.core import load
from arena.site.build import build_site
from arena.site.qchart import ChartData, chart_key
from arena.site.rounds import ROUND_SIZE, choose, rounds

PLAY = Path(__file__).resolve().parents[2] / "src/arena/site/static/play.js"
DOMAINS = ("power", "power", "power", "power", "weather", "attention", "crypto", "markets")
SERIES = {
    "power": ("daily", "day", "mean"),
    "weather": ("observed_daily", "day", "tmax"),
    "attention": ("daily_views", "day", "views"),
    "crypto": ("daily_usd_00utc", "day", "price"),
    "markets": ("fixings", "day", "rate"),
}


def _ledger(path: Path, p: float = 0.3, answer: int | None = None) -> Ledger:
    led = Ledger(path)
    qs = []
    for i, domain in enumerate(DOMAINS):
        q = question(entity=f"E{i}")
        qid = question_id_for(domain, q.template, q.entity, q.target_date, q.template_version)
        qs.append(q.model_copy(update={"domain": domain, "question_id": qid}))
    led.append(layout.questions_path(B), qs)
    led.append(layout.forecasts_path(B), [forecast(q, f, p) for q in qs for f in ("ml", "agent")])
    if answer is not None:
        led.append(layout.resolutions_path(B), [resolution(q, answer) for q in qs])
    for domain, (key, day, value) in SERIES.items():
        ctx = {
            q.question_id: {
                key: [{day: str(B - timedelta(days=k)), value: 50.0 + k} for k in (3, 2, 1)]
            }
            for q in qs[:-1]  # the last question has no data, so it never gets into a round
            if q.domain == domain
        }
        folder = path / layout.snapshot_dir(domain, B)
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "morning_context.json.gz").write_bytes(gzip.compress(json.dumps(ctx).encode()))
    return led


def _round(led: Ledger) -> list[dict]:
    return rounds(led, load(led))[B]["questions"]


def test_the_round_ignores_forecasts_and_answers(tmp_path: Path) -> None:
    plain = [q["id"] for q in _round(_ledger(tmp_path / "a"))]
    assert plain == [q["id"] for q in _round(_ledger(tmp_path / "b", 0.9, 1))]
    assert plain == [q["id"] for q in _round(_ledger(tmp_path / "c", 0.1, 0))]
    assert len(plain) == ROUND_SIZE and not any("-E7-" in i for i in plain)
    # every topic with a chart is there, and the rest is filled up
    assert {i.split("-")[0] for i in plain} == {"power", "weather", "attention", "crypto"}


def test_the_choice_does_not_depend_on_the_order_of_the_questions(tmp_path: Path) -> None:
    qs = list(load(_ledger(tmp_path / "l")).questions.values())
    assert choose(qs) == choose(reversed(qs))


def test_no_chart_point_is_later_than_the_forecast_and_no_answer_is_drawn(tmp_path: Path) -> None:
    for item in _round(_ledger(tmp_path / "l", answer=1)):
        lock_day = item["lock"][:10]
        assert all(day <= lock_day for pts in item["points"].values() for day, _ in pts)
        assert "observed" not in item["chart"].lower().replace("observed tmax", "")
        assert item["outcome"] == 1 and item["state"] == "resolved"
    for item in _round(_ledger(tmp_path / "m")):
        assert item["state"] == "open" and item["outcome"] is None and item["observed"] is None
        assert item["due"] > item["lock"]


def test_a_chart_with_two_lines_names_them() -> None:
    two = ChartData("Highest temperature", "°C", [("berlin", []), ("<b>", [])])
    key = str(chart_key(two))
    assert "Berlin</li>" in key and "&lt;b&gt;</li>" in key
    assert chart_key(ChartData("t", "u", [("one", [])])) == ""


def test_the_page_lists_the_latest_answered_round_and_carries_no_deck(tmp_path: Path) -> None:
    led = _ledger(tmp_path / "l", answer=1)
    clock = FixedClock(datetime(2026, 11, 20, tzinfo=UTC))
    out = build_site(led, tmp_path / "s", clock, tmp_path / "none").out_dir
    page = (out / "play.html").read_text()
    assert "The round of" in page and str(B) in page and "Practice, not part of the record" in page
    assert 'type="application/json" id="game' not in page
    assert json.loads((out / "data" / "play" / f"{B}.json").read_text())["day"] == str(B)
    assert (out / "data" / "game.json").exists()
    assert "Players' leaderboard" not in page


# ---- the browser part, in Node -----------------------------------------------------------------
node = pytest.mark.skipif(shutil.which("node") is None, reason="needs Node")
DAYS = ["2026-12-21", "2026-12-20"]


def _node(expr: str) -> object:
    code = f"const m=require({json.dumps(str(PLAY))});console.log(JSON.stringify({expr}))"
    out = subprocess.run(["node", "-e", code], capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


@node
@pytest.mark.parametrize(
    ("address", "day", "picks"),
    [
        ("", "2026-12-21", None),
        ("#day=2026-12-20", "2026-12-20", None),
        ("#day=2026-12-20&p=60-35-80-50-20", "2026-12-20", [60, 35, 80, 50, 20]),
        ("#p=60-35-80-50-20", "2026-12-21", None),  # numbers without their day mean nothing
        ("#day=2020-01-01&p=60-35-80-50-20", "2026-12-21", None),
        ("#day=2026-12-20&p=60-0-80-50-20", "2026-12-20", None),
        ("#day=2026-12-20&p=60-100-80-50-20", "2026-12-20", None),
        ("#day=2026-12-20&p=60-3.5-80", "2026-12-20", None),
        ("#day=2026-12-20&p=<b>", "2026-12-20", None),
        ("#day=../../x", "2026-12-21", None),
    ],
)
def test_personal_links_are_read_strictly(address: str, day: str, picks: list | None) -> None:
    got = _node(f"m.parsePlace({json.dumps(address)},{json.dumps(DAYS)})")
    assert got == {"day": day, "picks": picks}


@node
def test_a_link_survives_the_round_trip() -> None:
    link = _node("m.formatPlace('2026-12-20',[1,99,50])")
    assert link == "#day=2026-12-20&p=1-99-50"
    assert _node(f"m.parsePlace({json.dumps(link)},{json.dumps(DAYS)}).picks") == [1, 99, 50]


@node
def test_scores_use_shared_answered_questions_only() -> None:
    qs = [
        {"outcome": 1, "state": "resolved", "forecasts": {"ml": 1.0, "agent": 0.5}},
        {"outcome": 0, "state": "resolved", "forecasts": {"ml": 0.2}},
        {"outcome": None, "state": "open", "forecasts": {"ml": 0.9}},
        {"outcome": None, "state": "void", "forecasts": {"ml": 0.9}},
    ]
    rnd = json.dumps({"day": "2026-12-20", "questions": qs})
    assert _node(f"m.mine({rnd},[80,40,1,1])") == {"n": 2, "mean": pytest.approx(0.1)}
    ml, agent = _node(f"m.compare({rnd},[80,40,1,1],['ml','agent'])")  # type: ignore[misc]
    # the forecaster's 100% is clipped to 99%, as in the project's scoring
    assert ml == {"id": "ml", "n": 2, "theirs": pytest.approx((0.0001 + 0.04) / 2), "yours": 0.1}
    assert agent["n"] == 1 and agent["yours"] == pytest.approx(0.04)
    text = str(_node(f"m.resultText({rnd},[80,40,1,1],{{ml:'ML model'}},'LINK')"))
    assert "practice, not part of the record" in text and "1 still open" in text
    assert "ML model: 0.020 against my 0.100 on 2 shared questions" in text
