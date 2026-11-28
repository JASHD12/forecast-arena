"""LLM client protocol, a scripted `FakeLLM`, and usage accounting (SPEC 9.1).

Conversations use a small provider-neutral shape so the agent loop is written once:
`UserText`, `AssistantTurn` (a previous response, re-sent as the provider returned it) and
`ToolResults`. Adapters translate to each provider's wire format. Usage is always taken
from the provider's own usage fields.
"""

from __future__ import annotations

import base64
import hashlib
import math
import struct
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import Any, Protocol


class LLMError(Exception):
    """A failed provider call, carrying reported usage when it is known."""

    def __init__(self, message: str, *, usage: Usage | None = None) -> None:
        super().__init__(message)
        self.usage = usage


class LLMRefusal(LLMError):
    """The model declined to answer (e.g. Anthropic `stop_reason: "refusal"`)."""


class ModalityUnsupported(LLMError):
    """The provider or model cannot take the input kind (for example an image).

    The forecaster records the skip `modality_unsupported`; it never answers from the text
    part alone under an image forecaster's id (I6)."""


#: Visual tokens of one image are at most this many on the high-resolution tier (SOURCES, 2026-11-28).
IMAGE_TOKEN_CAP = 4784
#: One visual token covers a patch of this many pixels per side.
IMAGE_PATCH_PX = 28


@dataclass(frozen=True)
class ImageBlock:
    """One image sent to the model (PNG). Bytes are never stored in the ledger or in traces."""

    data: bytes
    sha256: str
    width: int
    height: int
    media_type: str = "image/png"

    @classmethod
    def from_png(cls, data: bytes) -> ImageBlock:
        """Read size from the PNG header and hash the bytes."""
        if data[:8] != b"\x89PNG\r\n\x1a\n":
            raise ValueError("not a PNG")
        width, height = struct.unpack(">II", data[16:24])
        return cls(data, hashlib.sha256(data).hexdigest(), width, height)

    def tokens(self) -> int:
        """Estimated visual tokens: ceil(w/28) x ceil(h/28), capped at the high-resolution limit."""
        n = math.ceil(self.width / IMAGE_PATCH_PX) * math.ceil(self.height / IMAGE_PATCH_PX)
        return min(n, IMAGE_TOKEN_CAP)

    def wire(self) -> dict[str, Any]:
        """The Messages API `image` content block (base64)."""
        return {
            "type": "image",
            "source": {
                "type": "base64",
                "media_type": self.media_type,
                "data": base64.standard_b64encode(self.data).decode("ascii"),
            },
        }

    def meta(self) -> dict[str, Any]:
        """What the forecast records about the image (no bytes)."""
        return {"sha256": self.sha256, "w": self.width, "h": self.height}


@dataclass(frozen=True)
class ToolSpec:
    """A read-only tool offered to the model."""

    name: str
    description: str
    input_schema: dict[str, Any]


@dataclass(frozen=True)
class ToolCall:
    """A tool call requested by the model."""

    id: str
    name: str
    input: dict[str, Any]


@dataclass(frozen=True)
class Usage:
    """Tokens and requests as reported by the provider."""

    requests: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    #: T190: prompt-cache reads and writes, reported separately by providers that cache.
    cache_read_tokens: int = 0
    cache_write_tokens: int = 0
    # Conservative token reservations for attempts without provider-reported usage.
    reserved_tokens: int = 0
    unreported_requests: int = 0

    @property
    def total_tokens(self) -> int:
        """Every token processed (what the daily cap counts). Cached tokens are counted
        in full, so caching can only make the cap more conservative, never less."""
        return (
            self.input_tokens
            + self.output_tokens
            + self.cache_read_tokens
            + self.cache_write_tokens
            + self.reserved_tokens
        )

    def __add__(self, other: Usage) -> Usage:
        return Usage(
            self.requests + other.requests,
            self.input_tokens + other.input_tokens,
            self.output_tokens + other.output_tokens,
            self.cache_read_tokens + other.cache_read_tokens,
            self.cache_write_tokens + other.cache_write_tokens,
            self.reserved_tokens + other.reserved_tokens,
            self.unreported_requests + other.unreported_requests,
        )

    def as_dict(self) -> dict[str, int]:
        """For run manifests (cache fields only when a cache was used)."""
        out = {
            "requests": self.requests,
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
        }
        if self.cache_read_tokens or self.cache_write_tokens:
            out["cache_read_tokens"] = self.cache_read_tokens
            out["cache_write_tokens"] = self.cache_write_tokens
        if self.reserved_tokens or self.unreported_requests:
            out["reserved_tokens"] = self.reserved_tokens
            out["unreported_requests"] = self.unreported_requests
        return out


@dataclass(frozen=True)
class LLMResponse:
    """One model turn."""

    text: str
    tool_calls: tuple[ToolCall, ...]
    stop_reason: str
    model: str
    usage: Usage
    raw: Any = None  # provider-native assistant content, re-sent in tool loops


@dataclass(frozen=True)
class UserText:
    """A user message, optionally with images (sent before the text)."""

    text: str
    images: tuple[ImageBlock, ...] = ()


@dataclass(frozen=True)
class AssistantTurn:
    """An earlier response of the model."""

    response: LLMResponse


@dataclass(frozen=True)
class ToolResults:
    """Results for the tool calls of the previous assistant turn."""

    results: tuple[tuple[str, str, bool], ...]  # (tool_call_id, content, is_error)
    #: images returned by tools, as (tool_call_id, images); the text result stays a string
    images: tuple[tuple[str, tuple[ImageBlock, ...]], ...] = ()


Turn = UserText | AssistantTurn | ToolResults


class LLMClient(Protocol):
    """What forecasters need from a provider."""

    provider: str
    model: str

    def sampling(self) -> dict[str, Any]:
        """Sampling settings actually sent (recorded on every forecast)."""
        ...

    def complete(
        self, system: str, turns: Sequence[Turn], *, max_tokens: int, tools: Sequence[ToolSpec] = ()
    ) -> LLMResponse:
        """One request. Raises LLMError/LLMRefusal on failure."""
        ...


Script = Callable[[str, Sequence[Turn], Sequence[ToolSpec]], LLMResponse | str | Exception]


@dataclass
class FakeLLM:
    """Scripted client for tests: a list of replies (strings, responses or exceptions)
    consumed in order, or a function of (system, turns, tools)."""

    replies: list[LLMResponse | str | Exception] | Script = field(default_factory=list)
    model: str = "fake-model-1"
    provider: str = "fake"
    tokens_per_call: tuple[int, int] = (100, 20)
    calls: list[tuple[str, list[Turn], list[ToolSpec]]] = field(default_factory=list)

    def sampling(self) -> dict[str, Any]:
        """See `LLMClient.sampling`."""
        return {"temperature": 0.0}

    def complete(
        self, system: str, turns: Sequence[Turn], *, max_tokens: int, tools: Sequence[ToolSpec] = ()
    ) -> LLMResponse:
        """See `LLMClient.complete`."""
        self.calls.append((system, list(turns), list(tools)))
        if callable(self.replies):
            reply = self.replies(system, turns, tools)
        else:
            if not self.replies:
                raise LLMError("FakeLLM has no scripted reply left")
            reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        if isinstance(reply, LLMResponse):
            return reply
        i, o = self.tokens_per_call
        return LLMResponse(reply, (), "end_turn", self.model, Usage(1, i, o))


def tool_reply(*calls: ToolCall, model: str = "fake-model-1", text: str = "") -> LLMResponse:
    """A scripted response that requests tool calls (for FakeLLM scripts)."""
    return LLMResponse(text, tuple(calls), "tool_use", model, Usage(1, 100, 20))
