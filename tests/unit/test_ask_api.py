"""T467-T468: the Ask API Lambda with fakes and moto's DynamoDB (no AWS account, no network, S8).

The model-free parts (guard, retrieval, grounding) run everywhere; the meter against DynamoDB runs
where boto3 and moto are installed (the CI job `cloud`, or `.venv-cloud` locally).
"""

import io
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "apps" / "ask_api"))

import handler
from guard import refusal
from meter import LimitReached, Meter

from arena.llm.client import FakeLLM

PACK = {
    "docs": [
        {
            "id": "methods#1",
            "path": "docs/METHODS.md",
            "text": "The Brier score is the mean squared error of probabilities.",
        },
        {"id": "other#1", "path": "docs/OTHER.md", "text": "Unrelated text about cooking."},
    ],
    "questions": [
        {
            "id": "q1",
            "title": "Will German electricity peak above 265 EUR/MWh?",
            "text": "",
            "state": "resolved",
            "outcome": 1,
        }
    ],
}
NOW = datetime(2026, 12, 4, 10, 0, tzinfo=UTC)


class FakeS3:
    def get_object(self, Bucket, Key):
        return {"Body": io.BytesIO(json.dumps(PACK).encode())}


class FakeMeter:
    def __init__(self, fail=False):
        self.fail, self.reserved, self.settled = fail, [], []

    def reserve(self, now, est):
        if self.fail:
            raise LimitReached("day")
        self.reserved.append(est)

    def settle(self, now, reserved, actual):
        self.settled.append((reserved, actual))
        return actual


@pytest.fixture(autouse=True)
def env(monkeypatch):
    monkeypatch.setenv("PACK_BUCKET", "b")
    monkeypatch.setattr(handler, "_pack", None)


def _call(question, llm=None, meter=None):
    deps = {
        "s3": FakeS3(),
        "meter": meter or FakeMeter(),
        "llm": llm or FakeLLM(["The Brier score is a mean squared error."]),
    }
    return handler.handle(
        {"body": json.dumps({"question": question, "consent": True})}, deps, NOW
    ), deps


@pytest.mark.parametrize(
    "q",
    [
        "Should I buy Bitcoin now?",
        "Is Tesla stock going up?",
        "What is my email address?",
        "Who is John Smith?",
        "Which ETF?",
    ],
)
def test_guard_refusals_never_reach_the_model(q):
    assert refusal(q) is not None
    r, deps = _call(q, llm=FakeLLM([]))
    body = json.loads(r["body"])
    assert body["tier"] == "guard" and not deps["llm"].calls and not deps["meter"].reserved


def test_a_grounded_answer_is_returned_with_label_and_sources():
    r, deps = _call("How is the Brier score computed?")
    body = json.loads(r["body"])
    assert (
        r["statusCode"] == 200
        and body["tier"] == "3"
        and "AI answer" in body["label"]
        and "EU" in body["label"]
    )
    assert body["sources"] and deps["meter"].settled


def test_an_answer_with_a_number_outside_the_facts_falls_back_to_the_facts():
    r, _ = _call(
        "How is the Brier score computed?", llm=FakeLLM(["The Brier score is 0.42 for everyone."])
    )
    body = json.loads(r["body"])
    assert body["tier"] == "facts" and "0.42" not in body["answer"]


def test_meter_refusal_costs_nothing_and_skips_the_model():
    llm = FakeLLM([])
    r, _ = _call("How is the Brier score computed?", llm=llm, meter=FakeMeter(fail=True))
    assert r["statusCode"] == 429 and not llm.calls


def test_model_failure_falls_back_and_settles_to_zero():
    from arena.llm.client import LLMError

    meter = FakeMeter()
    r, _ = _call("How is the Brier score computed?", llm=FakeLLM([LLMError("boom")]), meter=meter)
    assert json.loads(r["body"])["tier"] == "facts" and meter.settled[0][1] == 0


def test_bad_requests_and_no_matching_fact():
    deps = {"s3": FakeS3(), "meter": FakeMeter(), "llm": FakeLLM([])}
    ok = {"consent": True}
    assert handler.handle({"body": "not json"}, deps, NOW)["statusCode"] == 400
    too_long = json.dumps({"question": "x" * 301, **ok})
    assert handler.handle({"body": too_long}, deps, NOW)["statusCode"] == 400
    r = handler.handle({"body": json.dumps({"question": "zzz qqq", **ok})}, deps, NOW)
    assert json.loads(r["body"])["tier"] == "none" and not deps["llm"].calls


def test_logs_never_contain_the_question(capsys):
    _call("How is the Brier score computed?")
    assert "Brier" not in capsys.readouterr().out


def test_meter_limits_with_dynamodb():
    boto3 = pytest.importorskip("boto3")
    moto = pytest.importorskip("moto")
    with moto.mock_aws():
        ddb = boto3.resource("dynamodb", region_name="eu-north-1")
        t = ddb.create_table(
            TableName="m",
            KeySchema=[{"AttributeName": "pk", "KeyType": "HASH"}],
            AttributeDefinitions=[{"AttributeName": "pk", "AttributeType": "S"}],
            BillingMode="PAY_PER_REQUEST",
        )
        m = Meter(t, daily_calls=2, monthly_usd=0.001)  # 1,000 micro-dollars
        m.reserve(NOW, 400)
        m.reserve(NOW, 400)
        with pytest.raises(LimitReached):
            m.reserve(NOW, 100)  # third call of the day
        m2 = Meter(t, daily_calls=10, monthly_usd=0.001)
        with pytest.raises(LimitReached):
            m2.reserve(NOW, 300)  # 800 + 300 > 1,000 micro-dollars
        assert m2.settle(NOW, 400, 100) == 500  # reservation replaced by the real cost
        m2.reserve(
            datetime(2026, 12, 5, 10, tzinfo=UTC), 300
        )  # new day, same month: counter resets, money does not


def test_nothing_is_processed_without_explicit_consent():
    llm = FakeLLM([])
    deps = {"s3": FakeS3(), "meter": FakeMeter(), "llm": llm}
    for body in (
        {"question": "How is the Brier score computed?"},
        {"question": "x", "consent": "yes"},
    ):
        r = handler.handle({"body": json.dumps(body)}, deps, NOW)
        assert r["statusCode"] == 400 and "consent" in json.loads(r["body"])["error"]
    assert not llm.calls and not deps["meter"].reserved


@pytest.mark.parametrize(
    "model", ["global.amazon.ergo-1.0", "us.amazon.ergo-1.0", "amazon.ergo-1.0", ""]
)
def test_only_an_eu_inference_profile_is_accepted(model):
    with pytest.raises(handler.ConfigError):
        handler.require_eu_model(model)
    assert handler.require_eu_model("eu.amazon.nova-lite-v1:0").startswith("eu.")
