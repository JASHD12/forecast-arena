"""T412: llm_vision and llm_vision_only (FakeLLM only; no network)."""

import json
from datetime import UTC, datetime

from test_vision_render import CASES

from arena.clock import FixedClock
from arena.forecasters.vision import VISION_REVISION, LLMVision, LLMVisionOnly
from arena.llm.client import FakeLLM, ModalityUnsupported, UserText
from arena.models import Forecast, Skip

ASOF = datetime(2026, 11, 12, 6, 0, tzinfo=UTC)
ANSWER = json.dumps({"probability": 0.7, "rationale": "chart rises", "key_factors": ["trend"]})


def run(cls, name="power", client=None, **kw):
    q, ctx = CASES[name]
    f = cls(client if client is not None else FakeLLM([ANSWER]), 3, **kw)
    return f, q, f.forecast(q, ctx, ASOF)


def test_llm_vision_sends_the_chart_before_the_text_and_records_hashes():
    fake = FakeLLM([ANSWER])
    _, _, out = run(LLMVision, client=fake)
    assert isinstance(out, Forecast) and out.probability == 0.7
    sent = fake.calls[0][1][0]
    assert isinstance(sent, UserText) and len(sent.images) == 1
    assert '"max"' in sent.text  # the JSON numbers are still in the prompt
    meta = out.meta
    assert meta["images"][0]["sha256"] == sent.images[0].sha256
    assert set(meta["images"][0]) == {"sha256", "w", "h", "renderer"}
    assert meta["vision"] == VISION_REVISION
    assert "data" not in json.dumps(meta)


def test_llm_vision_only_has_no_numbers():
    fake = FakeLLM([ANSWER])
    _, _, out = run(LLMVisionOnly, client=fake)
    assert isinstance(out, Forecast)
    sent = fake.calls[0][1][0]
    assert sent.images and '"max"' not in sent.text and "{context}" not in sent.text
    assert "no numbers besides the chart" in sent.text


def test_version_carries_the_vision_revision_and_renderer():
    v = LLMVision(FakeLLM([]), 3).version()
    assert VISION_REVISION in v and "render-chart-r1-pillow" in v
    assert LLMVision(FakeLLM([]), 3).version() != LLMVisionOnly(FakeLLM([]), 3).version()


def test_no_chart_is_a_recorded_skip_not_a_text_answer():
    f = LLMVision(FakeLLM([ANSWER]), 3)
    q, _ = CASES["power"]
    out = f.forecast(q, {"daily": []}, ASOF)
    assert isinstance(out, Skip) and out.reason_code == "error" and "no_chart" in out.detail
    assert f.client.calls == []


def test_a_client_without_image_support_is_a_recorded_skip():
    class NoImages(FakeLLM):
        def complete(self, system, turns, *, max_tokens, tools=()):
            raise ModalityUnsupported("no images here")

    _, _, out = run(LLMVision, client=NoImages([]))
    assert isinstance(out, Skip) and out.reason_code == "error"
    assert "ModalityUnsupported" in out.detail


def test_model_missing_and_not_sampled_keep_their_codes():
    q, ctx = CASES["power"]
    assert LLMVision(None, 3).forecast(q, ctx, ASOF).reason_code == "model_missing"
    f = LLMVision(FakeLLM([ANSWER]), 3)
    f.sample = set()
    assert f.forecast(q, ctx, ASOF).reason_code == "not_sampled"


def test_the_repair_retry_resends_the_chart():
    fake = FakeLLM(["not json", ANSWER])
    _, _, out = run(LLMVision, client=fake)
    assert isinstance(out, Forecast)
    assert fake.calls[1][1][0].images  # the first turn, with the chart, is sent again


def test_the_vision_arms_are_eval_variants_and_run_offline_on_a_golden_set():
    from pathlib import Path

    from arena.evals.golden import load
    from arena.evals.run import VARIANTS, EvalCaps, run

    assert VARIANTS["llm_vision"] is LLMVision and VARIANTS["llm_vision_only"] is LLMVisionOnly
    items, sha = load(Path("evals/golden/power-2026-11a.jsonl"))
    clients = {v: FakeLLM([ANSWER] * 8) for v in ("llm_vision", "llm_vision_only")}
    res = run(
        items[:4],
        clients,
        FixedClock(ASOF),
        golden="g",
        golden_sha256=sha,
        caps=EvalCaps(max_requests=20, max_tokens=100_000),
    )
    assert all(res["metrics"][v]["answered"] == 4 for v in clients)
