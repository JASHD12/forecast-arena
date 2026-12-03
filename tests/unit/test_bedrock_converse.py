"""T463: the Bedrock Converse adapter against botocore's Stubber (no AWS account, no network, S8).

Runs only where boto3 is installed (the CI job `cloud`, or `.venv-cloud` locally).
"""

import pytest

pytest.importorskip("boto3")

import boto3
from botocore.stub import Stubber

from arena.llm.bedrock_converse import BedrockConverseLLM
from arena.llm.client import (
    AssistantTurn,
    ImageBlock,
    LLMError,
    LLMRefusal,
    ModalityUnsupported,
    ToolResults,
    ToolSpec,
    UserText,
)
from arena.site.llm_obs import price_for

MODEL = "global.amazon.ergo-1.0"


def _client():
    c = boto3.client(
        "bedrock-runtime",
        region_name="eu-north-1",
        aws_access_key_id="test",
        aws_secret_access_key="test",
    )
    return c, Stubber(c)


def _reply(content, stop="end_turn", usage=None):
    return {
        "output": {"message": {"role": "assistant", "content": content}},
        "stopReason": stop,
        "usage": usage or {"inputTokens": 120, "outputTokens": 30, "totalTokens": 150},
        "metrics": {"latencyMs": 5},
    }


def test_request_and_text_response():
    c, st = _client()
    expected = {
        "modelId": MODEL,
        "messages": [{"role": "user", "content": [{"text": "Q?"}]}],
        "system": [{"text": "SYS"}],
        "inferenceConfig": {"maxTokens": 400, "temperature": 0.0},
        "outputConfig": {"effort": "low"},
    }
    st.add_response("converse", _reply([{"text": '{"p": 0.3}'}]), expected)
    with st:
        r = BedrockConverseLLM(MODEL, effort="low", client=c).complete(
            "SYS", [UserText("Q?")], max_tokens=400
        )
    assert r.text == '{"p": 0.3}' and r.stop_reason == "end_turn" and r.model == MODEL
    assert (r.usage.input_tokens, r.usage.output_tokens, r.usage.requests) == (120, 30, 1)


def test_tool_use_loop_shapes():
    c, st = _client()
    spec = ToolSpec("get_series", "a series", {"type": "object", "properties": {}})
    tool_use = {"toolUse": {"toolUseId": "t1", "name": "get_series", "input": {"id": "x"}}}
    st.add_response(
        "converse",
        _reply([tool_use], stop="tool_use"),
        {
            "modelId": MODEL,
            "messages": [{"role": "user", "content": [{"text": "Q?"}]}],
            "system": [{"text": "S"}],
            "inferenceConfig": {"maxTokens": 50, "temperature": 0.0},
            "toolConfig": {
                "tools": [
                    {
                        "toolSpec": {
                            "name": "get_series",
                            "description": "a series",
                            "inputSchema": {"json": {"type": "object", "properties": {}}},
                        }
                    }
                ]
            },
        },
    )
    llm = BedrockConverseLLM(MODEL, client=c)
    with st:
        first = llm.complete("S", [UserText("Q?")], max_tokens=50, tools=[spec])
    assert [(t.id, t.name, t.input) for t in first.tool_calls] == [
        ("t1", "get_series", {"id": "x"})
    ]
    msgs = llm.to_messages(
        [
            UserText("Q?"),
            AssistantTurn(first),
            ToolResults((("t1", "42", False), ("t2", "bad", True))),
        ]
    )
    assert msgs[1] == {"role": "assistant", "content": [tool_use]}
    assert msgs[2]["content"][0] == {
        "toolResult": {"toolUseId": "t1", "content": [{"text": "42"}], "status": "success"}
    }
    assert msgs[2]["content"][1]["toolResult"]["status"] == "error"


def test_cache_tokens_counted():
    c, st = _client()
    u = {
        "inputTokens": 10,
        "outputTokens": 5,
        "totalTokens": 15,
        "cacheReadInputTokens": 100,
        "cacheWriteInputTokens": 20,
    }
    st.add_response("converse", _reply([{"text": "ok"}], usage=u))
    with st:
        r = BedrockConverseLLM(MODEL, client=c).complete("S", [UserText("Q")], max_tokens=10)
    assert (r.usage.cache_read_tokens, r.usage.cache_write_tokens) == (100, 20)
    assert r.usage.total_tokens == 135


def test_guardrail_stop_is_a_refusal_not_an_answer():
    c, st = _client()
    st.add_response("converse", _reply([{"text": ""}], stop="guardrail_intervened"))
    with st, pytest.raises(LLMRefusal):
        BedrockConverseLLM(MODEL, client=c).complete("S", [UserText("Q")], max_tokens=10)


def test_service_errors_become_llm_error_with_reported_attempt():
    c, st = _client()
    st.add_client_error("converse", service_error_code="ThrottlingException", http_status_code=429)
    with st, pytest.raises(LLMError) as e:
        BedrockConverseLLM(MODEL, client=c).complete("S", [UserText("Q")], max_tokens=10)
    assert "ThrottlingException" in str(e.value) and e.value.usage.requests == 1


def test_images_are_refused_never_dropped():
    png = (
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"
        + (28).to_bytes(4, "big") * 2
        + b"\x08\x02\x00\x00\x00"
    )
    with pytest.raises(ModalityUnsupported):
        BedrockConverseLLM.to_messages([UserText("Q", (ImageBlock.from_png(png),))])


def test_malformed_response_is_an_error():
    c, st = _client()
    st.add_response("converse", _reply([{"text": "x"}], stop="end_turn"))
    llm = BedrockConverseLLM(MODEL, client=c)
    with pytest.raises(LLMError):
        llm._parse({"output": {}})


def test_effort_validated_and_price_row():
    with pytest.raises(ValueError):
        BedrockConverseLLM(MODEL, effort="none", client=object())
    assert price_for("bedrock", MODEL) == (1.00, 3.00)
    assert price_for("bedrock", "us.amazon.ergo-1.0") == (1.10, 3.30)


def test_guardrail_config_is_sent():
    c, st = _client()
    st.add_response(
        "converse",
        _reply([{"text": "ok"}]),
        {
            "modelId": MODEL,
            "messages": [{"role": "user", "content": [{"text": "Q"}]}],
            "system": [{"text": "S"}],
            "inferenceConfig": {"maxTokens": 10, "temperature": 0.0},
            "guardrailConfig": {"guardrailIdentifier": "gr-1", "guardrailVersion": "DRAFT"},
        },
    )
    with st:
        BedrockConverseLLM(MODEL, guardrail=("gr-1", "DRAFT"), client=c).complete(
            "S", [UserText("Q")], max_tokens=10
        )


def test_factory_builds_bedrock_without_an_api_key(monkeypatch):
    from arena.config import Settings
    from arena.llm.factory import client_from_settings

    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "test")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "test")
    s = Settings(llm_provider="bedrock", llm_model=MODEL, aws_region="eu-north-1")
    client = client_from_settings(s)
    assert client is not None and client.provider == "bedrock" and client.model == MODEL
