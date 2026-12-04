"""The opt-in LangSmith export: protobuf bytes, what leaves the machine, refusals (no network)."""

from __future__ import annotations

import io
import urllib.error

import pytest

from arena.llm import langsmith_export as ls
from arena.llm.otlp import traces_data

SPANS = [
    {
        "forecaster_id": "agent",
        "question_id": "q1",
        "day": "2026-12-04",
        "start": "2026-12-04T05:00:00.123456+00:00",
        "duration_ms": 812.5,
        "provider": "anthropic",
        "model": "claude-x",
        "input_tokens": 100,
        "output_tokens": 20,
        "cache_read_tokens": 5,
        "stop_reason": "end_turn",
        "prompt_version": "p1",
        "seq": 1,
        "tools_requested": ["a", "b"],
        "repair": True,
    },
    {
        "forecaster_id": "agent",
        "question_id": "q1",
        "day": "2026-12-04",
        "start": "2026-12-04T05:00:02+00:00",
        "duration_ms": 10,
        "provider": "anthropic",
        "model": "claude-x",
        "error": "LLMError: free text with a Secret Name in it",
        "seq": 2,
    },
]


def _body() -> bytes:
    return ls.encode_traces(ls.adapt(traces_data(SPANS)))


def test_bytes_decode_with_the_official_proto_package_when_installed():
    pytest.importorskip("opentelemetry.proto")
    from opentelemetry.proto.collector.trace.v1.trace_service_pb2 import ExportTraceServiceRequest

    req = ExportTraceServiceRequest()
    req.ParseFromString(_body())
    spans = req.resource_spans[0].scope_spans[0].spans
    assert [s.name for s in spans] == ["chat claude-x", "chat claude-x"]
    assert spans[0].kind == 3 and spans[1].status.code == 2 and spans[1].status.message == ""
    first = {a.key: a.value for a in spans[0].attributes}
    assert first["gen_ai.usage.input_tokens"].int_value == 105
    assert first["arena.repair"].bool_value is True
    assert first["gen_ai.system"].string_value == "anthropic"
    assert first["langsmith.span.kind"].string_value == "llm"
    assert [v.string_value for v in first["arena.tools_requested"].array_value.values] == ["a", "b"]


def test_varints_and_doubles_encode_as_the_wire_format_says():
    assert ls._varint(0) == b"\x00" and ls._varint(300) == b"\xac\x02"
    assert ls._any_value({"doubleValue": 1.5}) == b"\x21" + bytes.fromhex("000000000000f83f")
    assert ls._any_value({"intValue": "-1"})[:1] == b"\x18"
    with pytest.raises(ValueError):
        ls._any_value({"bytesValue": "x"})


def test_only_whitelisted_metadata_leaves_and_free_text_is_dropped():
    body = _body()
    assert b"Secret Name" not in body and b"free text" not in body
    doc = ls.adapt(traces_data(SPANS))
    for rs in doc["resourceSpans"]:
        for ss in rs["scopeSpans"]:
            for s in ss["spans"]:
                assert {a["key"] for a in s["attributes"]} <= ls.ALLOWED


def test_no_key_dry_run_and_empty_do_nothing_and_say_so():
    never = pytest.fail
    assert ls.export([], api_key="k", post=never).skipped_reason == "no spans"  # type: ignore[arg-type]
    assert "not set" in ls.export(SPANS, api_key=None, post=never).skipped_reason  # type: ignore[arg-type]
    dry = ls.export(SPANS, api_key="k", dry_run=True, post=never)  # type: ignore[arg-type]
    assert dry.sent == 2 and "dry run" in dry.skipped_reason


def test_export_posts_protobuf_in_chunks_with_the_documented_headers(monkeypatch):
    monkeypatch.setattr(ls, "CHUNK", 1)
    calls: list[tuple[str, dict[str, str], bytes]] = []

    def post(url: str, headers: dict[str, str], body: bytes) -> tuple[int, str]:
        calls.append((url, headers, body))
        return 200, "{}"

    res = ls.export(SPANS, api_key="secret-key", project="proj", post=post)
    assert (res.sent, res.requests) == (2, 2)
    url, headers, _ = calls[0]
    assert url == "https://eu.api.smith.langchain.com/otel/v1/traces"
    assert headers["x-api-key"] == "secret-key" and headers["Langsmith-Project"] == "proj"
    assert headers["Content-Type"] == "application/x-protobuf"


def test_a_refusal_raises_with_the_service_answer():
    with pytest.raises(ls.ExportError, match="400: bad project"):
        ls.export(SPANS, api_key="k", post=lambda *_a: (400, "bad project"))


def test_plain_http_endpoints_are_refused():
    with pytest.raises(ValueError, match="https"):
        ls.traces_url("http://example.com/otel")
    assert ls.traces_url("https://x.example/") == "https://x.example/otel/v1/traces"


def test_default_post_returns_status_and_text_also_for_http_errors(monkeypatch):
    class Resp:
        status = 200

        def __enter__(self):
            return self

        def __exit__(self, *_a):
            return False

        def read(self):
            return b"ok"

    monkeypatch.setattr(ls.urllib.request, "urlopen", lambda *_a, **_k: Resp())
    assert ls._urllib_post("https://x", {}, b"") == (200, "ok")

    def boom(*_a, **_k):
        raise urllib.error.HTTPError("https://x", 401, "no", {}, io.BytesIO(b"unauthorized"))

    monkeypatch.setattr(ls.urllib.request, "urlopen", boom)
    assert ls._urllib_post("https://x", {}, b"") == (401, "unauthorized")


def test_cli_dry_run_counts_the_days_spans_and_never_sends(monkeypatch, tmp_path):
    from click.testing import CliRunner

    from arena.cli import main

    monkeypatch.delenv("LANGSMITH_API_KEY", raising=False)
    monkeypatch.setattr("arena.site.llm_obs.load_spans", lambda _ledger: SPANS)
    res = CliRunner().invoke(
        main, ["--ledger-dir", str(tmp_path), "lab", "langsmith-export", "--span-day", "2026-12-04"]
    )
    assert res.exit_code == 0, res.output
    assert "spans=0" in res.output and "not set" in res.output  # no key: nothing is sent
    res = CliRunner().invoke(
        main,
        [
            "--ledger-dir",
            str(tmp_path),
            "lab",
            "langsmith-export",
            "--span-day",
            "2026-12-04",
            "--dry-run",
        ],
    )
    assert "spans=2" in res.output and "dry run" in res.output
    monkeypatch.setenv("LANGSMITH_ENDPOINT", "http://insecure.example")
    monkeypatch.setenv("LANGSMITH_API_KEY", "k")
    res = CliRunner().invoke(
        main, ["--ledger-dir", str(tmp_path), "lab", "langsmith-export", "--span-day", "2026-12-04"]
    )
    assert res.exit_code == 1 and "https" in res.output
