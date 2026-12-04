"""Amazon Bedrock adapter over the Converse API (T463; lab/prereg/ergo-r1.md).

Request and response shapes were read from the AWS API reference on 2026-12-03 (docs/SOURCES.md):
`bedrock-runtime` `converse(modelId, messages, system, inferenceConfig, toolConfig, outputConfig)`;
a message is `{role, content: [{text} | {toolUse: {toolUseId, name, input}} |
{toolResult: {toolUseId, content: [{text}], status}}]}`; the reply has `output.message.content`,
`stopReason` and `usage` (`inputTokens`, `outputTokens`, `cacheReadInputTokens`,
`cacheWriteInputTokens`). Credentials come from the AWS default chain (GitHub OIDC in Actions),
never from an `ARENA_*` key. The client is injected so tests run against botocore's Stubber (S8).
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from arena.llm.client import (
    AssistantTurn,
    LLMError,
    LLMRefusal,
    LLMResponse,
    ModalityUnsupported,
    ToolCall,
    ToolResults,
    ToolSpec,
    Turn,
    Usage,
    UserText,
)

EFFORTS = ("low", "medium", "high", "xhigh", "max")
#: Converse stop reasons that mean the provider declined to answer.
REFUSALS = ("guardrail_intervened", "content_filtered")
#: Error codes worth no retry: the request itself is wrong.
FATAL_CODES = ("ValidationException", "AccessDeniedException", "ResourceNotFoundException")


class BedrockConverseLLM:
    """`LLMClient` for models served by Amazon Bedrock (for example `global.amazon.ergo-1.0`)."""

    provider = "bedrock"

    def __init__(
        self,
        model: str,
        *,
        region: str = "eu-north-1",
        effort: str | None = None,
        temperature: float = 0.0,
        guardrail: tuple[str, str] | None = None,
        client: Any = None,
    ) -> None:
        if effort is not None and effort not in EFFORTS:
            raise ValueError(f"effort must be one of {EFFORTS}")
        self.model = model
        self.effort = effort
        self.temperature = temperature
        self.guardrail = guardrail  # (guardrail id, version) applied by Bedrock to input and output
        if client is None:
            import boto3  # only the AWS jobs install boto3; make check never imports it

            client = boto3.client("bedrock-runtime", region_name=region)
        self.client = client

    def sampling(self) -> dict[str, Any]:
        """Settings actually sent (recorded on every forecast)."""
        out: dict[str, Any] = {"temperature": self.temperature}
        if self.effort:
            out["effort"] = self.effort
        return out

    @staticmethod
    def to_messages(turns: Sequence[Turn]) -> list[dict[str, Any]]:
        """Neutral turns -> Converse `messages` (images are not sent: text-only model)."""
        out: list[dict[str, Any]] = []
        for t in turns:
            if isinstance(t, UserText | ToolResults) and t.images:
                raise ModalityUnsupported("Amazon Ergo takes text only")
            if isinstance(t, UserText):
                out.append({"role": "user", "content": [{"text": t.text}]})
            elif isinstance(t, AssistantTurn):
                out.append({"role": "assistant", "content": t.response.raw})
            elif isinstance(t, ToolResults):
                blocks = [
                    {
                        "toolResult": {
                            "toolUseId": cid,
                            "content": [{"text": content}],
                            "status": "error" if err else "success",
                        }
                    }
                    for cid, content, err in t.results
                ]
                out.append({"role": "user", "content": blocks})
        return out

    def complete(
        self, system: str, turns: Sequence[Turn], *, max_tokens: int, tools: Sequence[ToolSpec] = ()
    ) -> LLMResponse:
        """See `LLMClient.complete`."""
        kwargs: dict[str, Any] = {
            "modelId": self.model,
            "messages": self.to_messages(turns),
            "system": [{"text": system}],
            "inferenceConfig": {"maxTokens": max_tokens, "temperature": self.temperature},
        }
        if self.effort:
            kwargs["outputConfig"] = {"effort": self.effort}
        if self.guardrail:
            kwargs["guardrailConfig"] = {
                "guardrailIdentifier": self.guardrail[0],
                "guardrailVersion": self.guardrail[1],
            }
        if tools:
            kwargs["toolConfig"] = {
                "tools": [
                    {
                        "toolSpec": {
                            "name": t.name,
                            "description": t.description,
                            "inputSchema": {"json": t.input_schema},
                        }
                    }
                    for t in tools
                ]
            }
        try:
            doc = self.client.converse(**kwargs)
        except Exception as exc:  # botocore ClientError and connection errors
            code = getattr(exc, "response", {}).get("Error", {}).get("Code", type(exc).__name__)
            raise LLMError(
                f"bedrock {code}: {str(exc)[:200]}",
                usage=Usage(requests=1, unreported_requests=1),
            ) from exc
        return self._parse(doc)

    def _parse(self, doc: dict[str, Any]) -> LLMResponse:
        usage = Usage(requests=1, unreported_requests=1)
        try:
            u = doc["usage"]
            usage = Usage(
                1,
                int(u["inputTokens"]),
                int(u["outputTokens"]),
                int(u.get("cacheReadInputTokens", 0)),
                int(u.get("cacheWriteInputTokens", 0)),
            )
            content = doc["output"]["message"]["content"]
            text = "".join(b["text"] for b in content if "text" in b)
            calls = tuple(
                ToolCall(b["toolUse"]["toolUseId"], b["toolUse"]["name"], b["toolUse"]["input"])
                for b in content
                if "toolUse" in b
            )
            stop = str(doc["stopReason"])
        except (KeyError, TypeError, ValueError) as exc:
            raise LLMError(f"malformed Converse response: {exc}", usage=usage) from exc
        if stop in REFUSALS:
            raise LLMRefusal(f"provider declined: {stop}", usage=usage)
        return LLMResponse(text, calls, stop, self.model, usage, content)
