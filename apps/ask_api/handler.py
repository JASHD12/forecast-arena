"""AWS Lambda handler of the opt-in Ask API (T467-T468; SPEC 17.y, owner decision H68).

It answers a typed question about the published record in at most three sentences, using only
facts it selects itself from `chat/pack.json` (read from the site bucket). It never forecasts,
never answers what the site's guard refuses, stores no question text, and stops by itself at the
meter's limits. Every number in the model's reply must be in the facts or the question; if not,
the reply is replaced by the facts themselves (the same rule as the in-browser Tier 2).
"""

from __future__ import annotations

import json
import os
import re
from datetime import UTC, datetime
from typing import Any

from guard import refusal
from meter import LimitReached, Meter, cost_micro

DEFAULT_PRICES = (1.00, 3.00)  # US$ per 1M tokens; the Lambda gets the real ones from its env
MAX_QUESTION_CHARS = 300
SYSTEM = (
    "You answer questions about a public research project that publishes daily yes/no forecasts. "
    "Use ONLY the FACTS below. Answer in at most three sentences. Never give a forecast, "
    "a probability of your own, or advice of any kind. "
    "If the facts do not answer the question, say so. Quote numbers "
    "exactly as they appear in the facts."
)
TOKEN = re.compile(r"[a-z0-9]+")
NUMBER = re.compile(r"\d+(?:[.,]\d+)?")

_pack: dict[str, Any] | None = None


class ConfigError(RuntimeError):
    """The deployment would break an EU data rule or leave the cost meter blind."""


def require_eu_model(model_id: str) -> str:
    """Only a geographic EU inference profile is allowed: `global.` and `us.` may leave the EU."""
    if not model_id.startswith("eu."):
        raise ConfigError(
            "MODEL_ID must be an EU inference profile (eu.*), see DECISIONS 2026-12-04"
        )
    return model_id


def prices() -> tuple[float, float]:
    """(input, output) US$ per 1M tokens of the configured model."""
    try:
        return (
            float(os.environ["MODEL_PRICE_IN_USD_PER_M"]),
            float(os.environ["MODEL_PRICE_OUT_USD_PER_M"]),
        )
    except KeyError:
        return DEFAULT_PRICES


def _json(status: int, body: dict[str, Any]) -> dict[str, Any]:
    return {
        "statusCode": status,
        "headers": {"content-type": "application/json"},
        "body": json.dumps(body, ensure_ascii=False),
    }


def _metric(name: str, value: float) -> None:
    """CloudWatch embedded-metric-format line (no question text, ever)."""
    print(  # noqa: T201
        json.dumps(
            {
                "_aws": {
                    "Timestamp": int(datetime.now(UTC).timestamp() * 1000),
                    "CloudWatchMetrics": [
                        {
                            "Namespace": "ForecastArena",
                            "Dimensions": [[]],
                            "Metrics": [{"Name": name, "Unit": "Count"}],
                        }
                    ],
                },
                name: value,
            }
        )
    )


def pick_facts(question: str, pack: dict[str, Any], k: int = 4) -> list[dict[str, str]]:
    """The k pack passages (documents, published questions) sharing most words with the question."""
    q = set(TOKEN.findall(question.lower()))
    scored: list[tuple[int, str, str, str]] = []
    for d in pack.get("docs", []):
        words = set(TOKEN.findall(d.get("text", "").lower()))
        scored.append((len(q & words), d["id"], d.get("text", "")[:700], d.get("path", d["id"])))
    for x in pack.get("questions", []):
        words = set(TOKEN.findall((x.get("title", "") + " " + x.get("text", "")).lower()))
        state = (
            "resolved " + ("YES" if x.get("outcome") == 1 else "NO")
            if x.get("state") == "resolved"
            else "open"
        )
        scored.append((len(q & words), x["id"], f"{x.get('title', '')} ({state})", x["id"]))
    scored.sort(key=lambda t: (-t[0], t[1]))
    return [{"id": i, "text": t, "source": s} for n, i, t, s in scored[:k] if n > 0]


def grounded(answer: str, allowed_text: str) -> bool:
    """Every number of the answer occurs in the facts or the question."""
    have = {n.replace(",", ".") for n in NUMBER.findall(allowed_text)}
    return all(n.replace(",", ".") in have for n in NUMBER.findall(answer))


def build_deps() -> dict[str, Any]:
    """Real AWS clients (kept out of module import so tests need none)."""
    import boto3

    from arena.llm.bedrock_converse import (
        BedrockConverseLLM,  # shipped in the zip (build_ask_api.sh)
    )

    if (
        "MODEL_PRICE_IN_USD_PER_M" not in os.environ
        or "MODEL_PRICE_OUT_USD_PER_M" not in os.environ
    ):
        raise ConfigError("set MODEL_PRICE_IN_USD_PER_M and MODEL_PRICE_OUT_USD_PER_M")
    ddb = boto3.resource("dynamodb")
    return {
        "s3": boto3.client("s3"),
        "meter": Meter(
            ddb.Table(os.environ["METER_TABLE"]),
            int(os.environ["DAILY_CALL_LIMIT"]),
            float(os.environ["MONTHLY_USD_LIMIT"]),
        ),
        "llm": BedrockConverseLLM(
            require_eu_model(os.environ["MODEL_ID"]),
            region=os.environ.get("BEDROCK_REGION") or os.environ.get("AWS_REGION", "eu-north-1"),
            guardrail=(os.environ["GUARDRAIL_ID"], os.environ["GUARDRAIL_VERSION"]),
        ),
    }


def handle(
    event: dict[str, Any], deps: dict[str, Any], now: datetime | None = None
) -> dict[str, Any]:
    """The request -> response logic with injected clients (unit-tested)."""
    global _pack
    now = now or datetime.now(UTC)
    try:
        body = json.loads(event.get("body") or "{}")
        question = str(body.get("question", "")).strip()
        consent = body.get("consent") is True
    except (ValueError, AttributeError):
        return _json(400, {"error": 'send JSON: {"question": "...", "consent": true}'})
    if not consent:  # GDPR: nothing is processed without the visitor's explicit opt-in
        return _json(400, {"error": "consent is required: send consent=true after the opt-in"})
    if not question or len(question) > MAX_QUESTION_CHARS:
        return _json(400, {"error": f"the question must be 1 to {MAX_QUESTION_CHARS} characters"})
    refused = refusal(question)
    if refused:
        _metric("AskRefusals", 1)
        return _json(200, {"answer": refused[1], "tier": "guard", "refused": refused[0]})
    if _pack is None:
        obj = deps["s3"].get_object(Bucket=os.environ["PACK_BUCKET"], Key="chat/pack.json")
        _pack = json.loads(obj["Body"].read())
    facts = pick_facts(question, _pack)
    if not facts:
        return _json(200, {"answer": "No published fact matches that question.", "tier": "none"})
    facts_text = "\n".join(f"- [{f['source']}] {f['text']}" for f in facts)
    max_tokens = int(os.environ.get("MAX_TOKENS", "300"))
    in_price, out_price = prices()
    est = cost_micro(len(facts_text + question) // 3 + 120, max_tokens, in_price, out_price)
    meter: Meter = deps["meter"]
    try:
        meter.reserve(now, est)
    except LimitReached:
        _metric("AskRefusals", 1)
        return _json(429, {"error": "the daily or monthly limit of the Ask API is used up"})
    from arena.llm.client import UserText  # imported here: only the Lambda zip carries `arena.llm`

    try:
        r = deps["llm"].complete(
            SYSTEM,
            [UserText(f"FACTS:\n{facts_text}\n\nQUESTION: {question}")],
            max_tokens=max_tokens,
        )
    # LLMError, LLMRefusal: settle the reservation to nothing and fall back
    except Exception:  # noqa: BLE001
        meter.settle(now, est, 0)
        _metric("AskRefusals", 1)
        return _json(
            200,
            {"answer": facts[0]["text"], "tier": "facts", "sources": [f["source"] for f in facts]},
        )
    actual = cost_micro(r.usage.input_tokens, r.usage.output_tokens, in_price, out_price)
    month = meter.settle(now, est, actual)
    _metric("AskCalls", 1)
    _metric("AskSpendUsdMonth", month / 1_000_000)
    ok = grounded(r.text, facts_text + " " + question)
    return _json(
        200,
        {
            "answer": r.text if ok else facts[0]["text"],
            "tier": "3" if ok else "facts",
            "sources": [f["source"] for f in facts],
            "label": (
                "AI answer: reworded by a language model on Amazon Bedrock (EU Regions) from "
                "the published record. Not a forecast, not advice."
            ),
        },
    )


def lambda_handler(event: dict[str, Any], context: Any = None) -> dict[str, Any]:
    """AWS entry point."""
    return handle(event, build_deps())
