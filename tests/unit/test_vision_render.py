"""T411: the chart renderer is deterministic, shows only as-of data and stays small."""

import io
from datetime import date

import pytest
from factories import question
from PIL import Image

from arena.vision.render import HEIGHT, MAX_PNG_BYTES, WIDTH, render_charts, renderer_version

DAYS = [f"2026-11-{d:02d}" for d in range(5, 12)]
ASOF = date(2026, 11, 12)


def q_for(domain: str, template: str, **params):
    q = question(template=template)
    return q.model_copy(
        update={
            "domain": domain,
            "params": {**q.params, **params},
            "target_date": date(2026, 11, 13),
        }
    )


ROWS = [{"day": d, "tmax": 10 + i, "precip": 0.0, "tmin": 2.0} for i, d in enumerate(DAYS)]
CASES = {
    "power": (
        q_for("power", "max_gt", stat="max"),
        {"daily": [{"day": d, "mean": 80 + i, "max": 120 + i} for i, d in enumerate(DAYS)]},
    ),
    "weather": (q_for("weather", "tmax_gt"), {"observed_daily": ROWS, "station": "X"}),
    "weather_duel": (
        q_for("weather", "warmer_than", city_a="Berlin", city_b="Munich"),
        {"city_a": {"observed_daily": ROWS}, "city_b": {"observed_daily": ROWS}},
    ),
    "attention": (
        q_for("attention", "views_gt"),
        {"daily_views": [{"day": d, "views": 1000 + 10 * i} for i, d in enumerate(DAYS)]},
    ),
    "markets": (
        q_for("markets", "up_vs_today"),
        {"fixings": [{"day": d, "rate": 1.05 + i / 100} for i, d in enumerate(DAYS)]},
    ),
    "crypto": (
        q_for("crypto", "up_vs_today"),
        {"daily_usd_00utc": [{"day": d, "price": 90000 + 100 * i} for i, d in enumerate(DAYS)]},
    ),
}


@pytest.mark.parametrize("name", CASES)
def test_renders_a_valid_small_png_with_the_same_bytes_each_time(name):
    q, ctx = CASES[name]
    first = render_charts(q, ctx)
    second = render_charts(q, ctx)
    assert len(first) == 1
    img = first[0].block
    assert img.sha256 == second[0].block.sha256 and img.data == second[0].block.data
    assert (img.width, img.height) == (WIDTH, HEIGHT) and len(img.data) <= MAX_PNG_BYTES
    assert Image.open(io.BytesIO(img.data)).size == (WIDTH, HEIGHT)


@pytest.mark.parametrize("name", CASES)
def test_no_day_after_the_context_is_drawn(name):
    q, ctx = CASES[name]
    chart = render_charts(q, ctx)[0]
    assert chart.last_day == DAYS[-1]
    assert date.fromisoformat(chart.last_day) < ASOF


def test_different_data_gives_different_bytes():
    q, ctx = CASES["power"]
    other = {"daily": [{**r, "max": r["max"] + 7 * (i % 2)} for i, r in enumerate(ctx["daily"])]}
    assert render_charts(q, ctx)[0].block.sha256 != render_charts(q, other)[0].block.sha256


def test_no_chart_without_a_series():
    q, _ = CASES["power"]
    assert render_charts(q, {"daily": []}) == ()
    assert render_charts(q, {"daily": [{"day": DAYS[0], "max": 1.0}]}) == ()


def test_meta_has_no_bytes_and_names_the_renderer():
    q, ctx = CASES["crypto"]
    meta = render_charts(q, ctx)[0].meta()
    assert set(meta) == {"sha256", "w", "h", "renderer"} and meta["renderer"] == renderer_version()
