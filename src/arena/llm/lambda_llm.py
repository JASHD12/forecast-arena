"""`LLMClient` over the serverless llama.cpp Lambda (T495; lab/prereg/serverless-llm-r1.md).

Each call is one synchronous `lambda:Invoke` with `LogType=Tail`; the tail's REPORT line gives the
billed duration, the memory size and the cold-start `Init Duration`, which the benchmark records
(measured, never estimated, I5). The boto3 client is injected, so tests need no network (S8).
"""

from __future__ import annotations

import base64
import json
import re
from collections.abc import Sequence
from typing import Any

from arena.llm.client import (
    LLMError,
    LLMResponse,
    ModalityUnsupported,
    ToolResults,
    ToolSpec,
    Turn,
    Usage,
    UserText,
)

_REPORT = {
    "billed_ms": re.compile(r"Billed Duration: ([\d.]+) ms"),
    "duration_ms": re.compile(r"(?<!Billed )Duration: ([\d.]+) ms"),
    "init_ms": re.compile(r"Init Duration: ([\d.]+) ms"),
    "memory_mb": re.compile(r"Memory Size: (\d+) MB"),
    "max_used_mb": re.compile(r"Max Memory Used: (\d+) MB"),
}


def parse_report(log_tail: str) -> dict[str, float]:
    """The numbers of a Lambda `REPORT` line that are present in `log_tail`."""
    out: dict[str, float] = {}
    for line in log_tail.splitlines():
        if line.startswith("REPORT"):
            for key, rx in _REPORT.items():
                m = rx.search(line)
                if m:
                    out[key] = float(m.group(1))
    return out


class LambdaLLM:
    """Calls a Lambda function that wraps the pinned llama.cpp model."""

    provider = "aws_lambda_llama_cpp"

    def __init__(self, function_name: str, model: str, *, client: Any = None) -> None:
        self.function_name = function_name
        self.model = model
        if client is None:
            import boto3  # only the AWS jobs install boto3; make check never imports it
            from botocore.config import Config

            # one attempt only: a retry would run (and bill) the function twice; the read timeout
            # is above the function's 300 s so a slow cold start is waited for, not repeated
            cfg = Config(read_timeout=330, connect_timeout=10, retries={"max_attempts": 0})
            client = boto3.client("lambda", config=cfg)
        self.client = client
        self.reports: list[dict[str, float]] = []  # one per call: billed ms, init ms, memory

    def sampling(self) -> dict[str, Any]:
        """Recorded on every forecast."""
        return {"temperature": 0.0, "grammar": "answer-json-schema"}

    def complete(
        self, system: str, turns: Sequence[Turn], *, max_tokens: int, tools: Sequence[ToolSpec] = ()
    ) -> LLMResponse:
        """See `LLMClient.complete`. One user turn, no tools."""
        if tools:
            raise LLMError("the serverless model is offered no tools")
        user = ""
        for t in turns:
            if isinstance(t, UserText) and not t.images:
                user = t.text
            elif isinstance(t, UserText | ToolResults):
                raise ModalityUnsupported("the serverless model takes one text turn")
        payload = {"system": system, "user": user, "max_tokens": max_tokens}
        try:
            resp = self.client.invoke(
                FunctionName=self.function_name,
                Payload=json.dumps(payload).encode(),
                LogType="Tail",
            )
            body = json.loads(resp["Payload"].read())
        except Exception as exc:  # throttling, timeouts, connection errors
            raise LLMError(f"lambda invoke failed: {type(exc).__name__}: {str(exc)[:200]}") from exc
        if resp.get("FunctionError") or "text" not in body:
            raise LLMError(f"lambda function error: {str(body)[:200]}")
        tail = base64.b64decode(resp.get("LogResult", "")).decode("utf-8", "replace")
        self.reports.append(parse_report(tail) | {"load_s": body.get("load_s") or 0.0})
        return LLMResponse(
            text=str(body["text"]),
            tool_calls=(),
            stop_reason=str(body.get("finish_reason", "")),
            model=self.model,
            usage=Usage(
                1, int(body.get("prompt_tokens", 0)), int(body.get("completion_tokens", 0))
            ),
        )
