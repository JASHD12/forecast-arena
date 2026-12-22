"""Opt-in export of the LLM call spans to LangSmith over OTLP/HTTP (protobuf).

Off unless the owner sets `LANGSMITH_API_KEY` (HUMAN_TODO H72). Facts from the LangSmith
documentation read 2026-12-04 (docs/SOURCES.md): OTLP over HTTP needs no LangChain SDK; the OTLP
base URL is the API URL (`LANGSMITH_ENDPOINT`) plus `/otel` and exporters append `/v1/traces`;
the EU region is `https://eu.api.smith.langchain.com` (chosen when the account is created); the
key goes in `x-api-key` and the project in `Langsmith-Project`; `gen_ai.*` attributes are
mapped. Whether OTLP/JSON is accepted is not stated, so the body is protobuf, written here by
hand for the few messages used (no extra dependency); the field numbers are those of
opentelemetry-proto and a test decodes the bytes with the official package when it is installed.

What leaves the machine: span metadata only (model, token counts, prompt version, forecaster and
question ids, stop reason, error type), never prompt text, question text or personal data; the
attribute whitelist below enforces it. The spans are the same ones the public site already shows.
"""

from __future__ import annotations

import json
import struct
import urllib.request
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlparse

from arena.llm.otlp import traces_data

EU_ENDPOINT = "https://eu.api.smith.langchain.com"  # the API URL; `/otel/v1/traces` is added
DEFAULT_PROJECT = "forecast-arena"
CHUNK = 200
ALLOWED = frozenset(
    {
        "gen_ai.operation.name",
        "gen_ai.provider.name",
        "gen_ai.system",
        "gen_ai.request.model",
        "gen_ai.usage.input_tokens",
        "gen_ai.usage.output_tokens",
        "gen_ai.usage.cache_read.input_tokens",
        "gen_ai.usage.cache_write.input_tokens",
        "gen_ai.response.finish_reasons",
        "gen_ai.prompt.version",
        "error.type",
        "arena.forecaster_id",
        "arena.question_id",
        "arena.call_seq",
        "arena.repair",
        "arena.tools_requested",
        "langsmith.span.kind",
    }
)

Post = Callable[[str, dict[str, str], bytes], tuple[int, str]]


class ExportError(RuntimeError):
    """The service refused the export; the message carries its answer (I5)."""


@dataclass(frozen=True)
class ExportResult:
    """What an export did."""

    sent: int
    requests: int
    skipped_reason: str = ""


# ---- protobuf wire format (only what the used messages need) -----------------------------------


def _varint(n: int) -> bytes:
    out = bytearray()
    while True:
        b = n & 0x7F
        n >>= 7
        out.append(b | (0x80 if n else 0))
        if not n:
            return bytes(out)


def _len(field: int, payload: bytes) -> bytes:
    return _varint(field << 3 | 2) + _varint(len(payload)) + payload


def _str(field: int, s: str) -> bytes:
    return _len(field, s.encode("utf-8"))


def _any_value(v: dict[str, Any]) -> bytes:
    if "stringValue" in v:
        return _str(1, str(v["stringValue"]))
    if "boolValue" in v:
        return _varint(2 << 3) + _varint(1 if v["boolValue"] else 0)
    if "intValue" in v:
        return _varint(3 << 3) + _varint(int(v["intValue"]) & 0xFFFFFFFFFFFFFFFF)
    if "doubleValue" in v:
        return _varint(4 << 3 | 1) + struct.pack("<d", float(v["doubleValue"]))
    if "arrayValue" in v:
        return _len(5, b"".join(_len(1, _any_value(x)) for x in v["arrayValue"]["values"]))
    raise ValueError(f"unsupported attribute value: {sorted(v)}")


def _key_value(kv: dict[str, Any]) -> bytes:
    return _str(1, str(kv["key"])) + _len(2, _any_value(kv["value"]))


def _span(s: dict[str, Any]) -> bytes:
    out = _len(1, bytes.fromhex(s["traceId"])) + _len(2, bytes.fromhex(s["spanId"]))
    out += _str(5, str(s["name"])) + _varint(6 << 3) + _varint(int(s["kind"]))
    out += _varint(7 << 3 | 1) + struct.pack("<Q", int(s["startTimeUnixNano"]))
    out += _varint(8 << 3 | 1) + struct.pack("<Q", int(s["endTimeUnixNano"]))
    out += b"".join(_len(9, _key_value(a)) for a in s.get("attributes", []))
    status = s.get("status")
    if status:
        body = _str(2, str(status.get("message", ""))) if status.get("message") else b""
        out += _len(15, body + _varint(3 << 3) + _varint(int(status["code"])))
    return out


def encode_traces(doc: dict[str, Any]) -> bytes:
    """An OTLP `TracesData` (JSON form of `traces_data`) as an `ExportTraceServiceRequest`."""
    out = b""
    for rs in doc["resourceSpans"]:
        res = b"".join(_len(1, _key_value(a)) for a in rs["resource"].get("attributes", []))
        scopes = b""
        for ss in rs["scopeSpans"]:
            scope = _len(1, _str(1, str(ss["scope"]["name"])))
            scopes += _len(2, scope + b"".join(_len(2, _span(s)) for s in ss["spans"]))
        out += _len(1, _len(1, res) + scopes)
    return out


# ---- the export ---------------------------------------------------------------------------------


def adapt(doc: dict[str, Any]) -> dict[str, Any]:
    """Copy of `doc` for LangSmith: add `gen_ai.system` and the run type, whitelisted names only."""
    out: dict[str, Any] = json.loads(json.dumps(doc))
    for rs in out["resourceSpans"]:
        for ss in rs["scopeSpans"]:
            for s in ss["spans"]:
                attrs = {a["key"]: a["value"] for a in s.get("attributes", [])}
                if "gen_ai.provider.name" in attrs:
                    attrs["gen_ai.system"] = attrs["gen_ai.provider.name"]
                attrs["langsmith.span.kind"] = {"stringValue": "llm"}
                s["attributes"] = [{"key": k, "value": v} for k, v in attrs.items() if k in ALLOWED]
                if "status" in s:
                    s["status"] = {"code": s["status"]["code"]}  # no free text leaves
    return out


def traces_url(base: str) -> str:
    """`<API URL>/otel/v1/traces`; only https, so the key never travels in clear text."""
    if urlparse(base).scheme != "https":
        raise ValueError(f"the LangSmith endpoint must be https: {base}")
    return base.rstrip("/") + "/otel/v1/traces"


def _urllib_post(url: str, headers: dict[str, str], body: bytes) -> tuple[int, str]:
    req = urllib.request.Request(url, data=body, headers=headers, method="POST")  # noqa: S310
    try:
        # https is checked by traces_url
        with urllib.request.urlopen(req, timeout=30) as resp:  # noqa: S310
            return int(resp.status), resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        return int(exc.code), exc.read().decode("utf-8", "replace")


def export(
    spans: Sequence[dict[str, Any]],
    *,
    api_key: str | None,
    endpoint: str = EU_ENDPOINT,
    project: str = DEFAULT_PROJECT,
    dry_run: bool = False,
    post: Post = _urllib_post,
) -> ExportResult:
    """Send stored spans (in chunks); a missing key or an empty list does nothing, said plainly."""
    if not spans:
        return ExportResult(0, 0, "no spans")
    url = traces_url(endpoint)
    chunks = [list(spans[i : i + CHUNK]) for i in range(0, len(spans), CHUNK)]
    if dry_run:
        return ExportResult(len(spans), len(chunks), "dry run: nothing sent")
    if not api_key:
        return ExportResult(0, 0, "LANGSMITH_API_KEY is not set")
    headers = {
        "Content-Type": "application/x-protobuf",
        "x-api-key": api_key,
        "Langsmith-Project": project,
    }
    for chunk in chunks:
        status, text = post(url, headers, encode_traces(adapt(traces_data(chunk))))
        if not 200 <= status < 300:
            raise ExportError(f"LangSmith answered {status}: {text[:300]}")
    return ExportResult(len(spans), len(chunks))
