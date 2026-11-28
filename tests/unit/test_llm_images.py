"""T410: image support in the LLM layer (blocks, budget, tracing, unsupported providers)."""

import base64
import struct
import zlib
from datetime import UTC, datetime

import pytest

from arena.clock import FixedClock
from arena.llm.anthropic_adapter import AnthropicLLM
from arena.llm.budget import estimate_input_tokens
from arena.llm.client import (
    FakeLLM,
    ImageBlock,
    ModalityUnsupported,
    ToolResults,
    UserText,
)
from arena.llm.local import LlamaCppLLM
from arena.llm.openai_compatible import OpenAICompatibleLLM
from arena.llm.tracing import Tracer, TracingLLM


def png(width: int, height: int) -> bytes:
    """A valid grey PNG of the given size, built without an image library."""

    def chunk(kind: bytes, body: bytes) -> bytes:
        crc = zlib.crc32(kind + body) & 0xFFFFFFFF
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", crc)

    raw = b"".join(b"\x00" + b"\x80" * width for _ in range(height))
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 0, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", zlib.compress(raw))
        + chunk(b"IEND", b"")
    )


def test_image_block_reads_size_and_hash():
    data = png(800, 450)
    img = ImageBlock.from_png(data)
    assert (img.width, img.height) == (800, 450)
    assert len(img.sha256) == 64
    assert img.meta() == {"sha256": img.sha256, "w": 800, "h": 450}


def test_not_a_png_is_an_error():
    with pytest.raises(ValueError):
        ImageBlock.from_png(b"GIF89a....")


def test_token_estimate_matches_the_documented_formula():
    assert ImageBlock.from_png(png(800, 450)).tokens() == 29 * 17 == 493
    assert ImageBlock.from_png(png(200, 200)).tokens() == 64
    assert ImageBlock(b"", "x", 3840, 2160).tokens() == 4784  # capped


def test_anthropic_block_json_is_exact_and_images_come_first():
    img = ImageBlock.from_png(png(28, 28))
    msgs = AnthropicLLM.to_messages([UserText("question", (img,))])
    assert msgs == [
        {
            "role": "user",
            "content": [
                {
                    "type": "image",
                    "source": {
                        "type": "base64",
                        "media_type": "image/png",
                        "data": base64.standard_b64encode(img.data).decode("ascii"),
                    },
                },
                {"type": "text", "text": "question"},
            ],
        }
    ]


def test_text_only_requests_are_unchanged():
    assert AnthropicLLM.to_messages([UserText("hello")]) == [{"role": "user", "content": "hello"}]
    res = ToolResults((("t1", "{}", False),))
    assert AnthropicLLM.to_messages([res])[0]["content"] == [
        {"type": "tool_result", "tool_use_id": "t1", "content": "{}", "is_error": False}
    ]


def test_tool_result_with_an_image():
    img = ImageBlock.from_png(png(28, 28))
    res = ToolResults((("t1", "chart of x", False),), images=(("t1", (img,)),))
    block = AnthropicLLM.to_messages([res])[0]["content"][0]
    assert block["content"][0]["type"] == "image"
    assert block["content"][1] == {"type": "text", "text": "chart of x"}


def test_budget_adds_visual_tokens():
    img = ImageBlock.from_png(png(800, 450))
    base = estimate_input_tokens("s", [UserText("q")], [])
    with_img = estimate_input_tokens("s", [UserText("q", (img,))], [])
    assert with_img - base == 493
    res = ToolResults((("t", "c", False),), images=(("t", (img,)),))
    assert (
        estimate_input_tokens("s", [res], [])
        - estimate_input_tokens("s", [ToolResults((("t", "c", False),))], [])
        == 493
    )


def test_openai_compatible_and_local_refuse_images():
    img = ImageBlock.from_png(png(28, 28))
    with pytest.raises(ModalityUnsupported):
        OpenAICompatibleLLM.to_messages("s", [UserText("q", (img,))])
    llm = LlamaCppLLM(lambda *a, **k: "")
    with pytest.raises(ModalityUnsupported):
        llm.complete("s", [UserText("q", (img,))], max_tokens=10)


def test_tracing_counts_images_never_bytes():
    img = ImageBlock.from_png(png(800, 450))
    tracer = Tracer()
    llm = TracingLLM(FakeLLM(["ok"]), tracer, FixedClock(datetime(2026, 11, 28, tzinfo=UTC)))
    llm.complete("s", [UserText("q", (img,))], max_tokens=10)
    span = tracer.spans[0].as_dict()
    assert span["images"] == 1 and span["image_tokens_est"] == 493
    assert "data" not in str(span)


def test_fake_llm_records_images_for_assertions():
    img = ImageBlock.from_png(png(28, 28))
    fake = FakeLLM(["ok"])
    fake.complete("s", [UserText("q", (img,))], max_tokens=10)
    sent = fake.calls[0][1][0]
    assert isinstance(sent, UserText) and sent.images == (img,)
