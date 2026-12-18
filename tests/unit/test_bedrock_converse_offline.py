"""T463: the Bedrock Converse adapter with a plain fake client (no boto3, no network, S8).

`test_bedrock_converse.py` checks the same shapes against botocore's Stubber but only runs where
boto3 is installed (the CI job `cloud`). These tests run everywhere, so the `check` job covers the
adapter too.
"""

import sys
import types

import pytest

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

MODEL = "global.amazon.ergo-1.0"


def _reply(content, stop="end_turn", usage=None):
    return {
        "output": {"message": {"role": "assistant", "content": content}},
        "stopReason": stop,
        "usage": usage or {"inputTokens": 120, "outputTokens": 30, "totalTokens": 150},
    }


class FakeClient:
    """Records every `converse` request and returns the queued replies (or raises an error)."""

    def __init__(self, *replies):
        self.replies, self.requests = list(replies), []

    def converse(self, **kwargs):
        self.requests.append(kwargs)
        nxt = self.replies.pop(0)
        if isinstance(nxt, Exception):
            raise nxt
        return nxt


def test_request_and_text_response():
    fake = FakeClient(_reply([{"text": '{"p": 0.3}'}]))
    llm = BedrockConverseLLM(MODEL, effort="low", client=fake)
    r = llm.complete("SYS", [UserText("Q?")], max_tokens=400)
    assert fake.requests == [
        {
            "modelId": MODEL,
            "messages": [{"role": "user", "content": [{"text": "Q?"}]}],
            "system": [{"text": "SYS"}],
            "inferenceConfig": {"maxTokens": 400, "temperature": 0.0},
            "outputConfig": {"effort": "low"},
        }
    ]
    assert r.text == '{"p": 0.3}' and r.stop_reason == "end_turn" and r.model == MODEL
    assert (r.usage.input_tokens, r.usage.output_tokens, r.usage.requests) == (120, 30, 1)
    assert llm.sampling() == {"temperature": 0.0, "effort": "low"}
    assert BedrockConverseLLM(MODEL, client=fake).sampling() == {"temperature": 0.0}


def test_tools_and_the_tool_result_round_trip():
    tool_use = {"toolUse": {"toolUseId": "t1", "name": "get_series", "input": {"id": "x"}}}
    fake = FakeClient(_reply([tool_use], stop="tool_use"))
    spec = ToolSpec("get_series", "a series", {"type": "object", "properties": {}})
    llm = BedrockConverseLLM(MODEL, client=fake)
    first = llm.complete("S", [UserText("Q?")], max_tokens=50, tools=[spec])
    assert fake.requests[0]["toolConfig"]["tools"][0]["toolSpec"] == {
        "name": "get_series",
        "description": "a series",
        "inputSchema": {"json": {"type": "object", "properties": {}}},
    }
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


def test_cache_tokens_are_counted():
    u = {
        "inputTokens": 10,
        "outputTokens": 5,
        "totalTokens": 15,
        "cacheReadInputTokens": 100,
        "cacheWriteInputTokens": 20,
    }
    r = BedrockConverseLLM(MODEL, client=FakeClient(_reply([{"text": "ok"}], usage=u))).complete(
        "S", [UserText("Q")], max_tokens=10
    )
    assert (r.usage.cache_read_tokens, r.usage.cache_write_tokens) == (100, 20)


@pytest.mark.parametrize("stop", ["guardrail_intervened", "content_filtered"])
def test_a_provider_refusal_is_not_an_answer(stop):
    llm = BedrockConverseLLM(MODEL, client=FakeClient(_reply([{"text": ""}], stop=stop)))
    with pytest.raises(LLMRefusal):
        llm.complete("S", [UserText("Q")], max_tokens=10)


def test_service_errors_become_llm_error_with_a_reported_attempt():
    class Boom(Exception):
        def __init__(self, msg):
            super().__init__(msg)
            self.response = {"Error": {"Code": "ThrottlingException"}}

    llm = BedrockConverseLLM(MODEL, client=FakeClient(Boom("slow down")))
    with pytest.raises(LLMError) as e:
        llm.complete("S", [UserText("Q")], max_tokens=10)
    assert "ThrottlingException" in str(e.value) and e.value.usage.requests == 1


def test_images_are_refused_never_dropped():
    png = (
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"
        + (28).to_bytes(4, "big") * 2
        + b"\x08\x02\x00\x00\x00"
    )
    with pytest.raises(ModalityUnsupported):
        BedrockConverseLLM.to_messages([UserText("Q", (ImageBlock.from_png(png),))])


def test_malformed_responses_are_errors():
    llm = BedrockConverseLLM(MODEL, client=FakeClient())
    with pytest.raises(LLMError):
        llm._parse({"output": {}})
    with pytest.raises(LLMError):
        llm._parse({"usage": {"inputTokens": "x"}})


def test_effort_is_validated_and_the_guardrail_is_sent():
    with pytest.raises(ValueError):
        BedrockConverseLLM(MODEL, effort="none", client=object())
    fake = FakeClient(_reply([{"text": "ok"}]))
    BedrockConverseLLM(MODEL, guardrail=("gr-1", "DRAFT"), client=fake).complete(
        "S", [UserText("Q")], max_tokens=10
    )
    assert fake.requests[0]["guardrailConfig"] == {
        "guardrailIdentifier": "gr-1",
        "guardrailVersion": "DRAFT",
    }


def test_the_default_client_comes_from_boto3_and_the_factory_needs_no_api_key(monkeypatch):
    made = []
    fake_boto3 = types.SimpleNamespace(
        client=lambda service, region_name: made.append((service, region_name)) or FakeClient()
    )
    monkeypatch.setitem(sys.modules, "boto3", fake_boto3)
    from arena.config import Settings
    from arena.llm.factory import client_from_settings

    s = Settings(llm_provider="bedrock", llm_model=MODEL, aws_region="eu-north-1")
    client = client_from_settings(s)
    assert client is not None and client.provider == "bedrock" and client.model == MODEL
    assert made == [("bedrock-runtime", "eu-north-1")]
