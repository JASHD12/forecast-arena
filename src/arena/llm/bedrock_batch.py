"""Amazon Bedrock batch inference input and output (T466; lab/prereg/ergo-r1.md).

Format read from the AWS user guide "Format and upload your batch inference data" on 2026-12-04
(docs/SOURCES.md): one JSON object per line, `{"recordId": ..., "modelInput": {...}}`; with the job
type `Converse` the `modelInput` is the body of a Converse request (so the same shapes as the
live adapter, `bedrock_converse.py`), the output lines carry `recordId`, `modelInput` and
`modelOutput` (a Converse response) or an `error`. Pure functions: nothing here calls AWS, so the
tests need no account (S8). Whether Ergo accepts Converse-type batch jobs is checked by the first
real job, not assumed. A record without an answer is reported as missing, never filled (I6).
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class BatchAnswer:
    """The outcome of one record: text and token counts, or the error text."""

    record_id: str
    text: str | None
    input_tokens: int
    output_tokens: int
    error: str | None = None


def converse_body(
    system: str, user_text: str, *, max_tokens: int, temperature: float = 0.0
) -> dict[str, Any]:
    """A Converse request body (without `modelId`: the job carries it)."""
    return {
        "system": [{"text": system}],
        "messages": [{"role": "user", "content": [{"text": user_text}]}],
        "inferenceConfig": {"maxTokens": max_tokens, "temperature": temperature},
    }


def to_jsonl(records: Sequence[tuple[str, dict[str, Any]]]) -> str:
    """The input file: `(record id, Converse body)` pairs as JSON lines, in the given order."""
    ids = [rid for rid, _ in records]
    if len(set(ids)) != len(ids):
        raise ValueError("record ids must be unique")
    if any(not rid or len(rid) > 11 for rid in ids):
        raise ValueError("record ids must be 1 to 11 characters (Bedrock recordId limit)")
    return "".join(
        json.dumps({"recordId": rid, "modelInput": body}, ensure_ascii=False, sort_keys=True) + "\n"
        for rid, body in records
    )


def parse_output(lines: Iterable[str]) -> dict[str, BatchAnswer]:
    """Output lines to answers by record id; malformed or error lines become error answers."""
    out: dict[str, BatchAnswer] = {}
    for raw in lines:
        raw = raw.strip()
        if not raw:
            continue
        doc = json.loads(raw)
        rid = str(doc.get("recordId", ""))
        if "error" in doc or "modelOutput" not in doc:
            out[rid] = BatchAnswer(rid, None, 0, 0, str(doc.get("error", "no modelOutput"))[:200])
            continue
        try:
            mo = doc["modelOutput"]
            text = "".join(b["text"] for b in mo["output"]["message"]["content"] if "text" in b)
            u = mo["usage"]
            out[rid] = BatchAnswer(rid, text, int(u["inputTokens"]), int(u["outputTokens"]))
        except (KeyError, TypeError, ValueError) as exc:
            out[rid] = BatchAnswer(rid, None, 0, 0, f"malformed modelOutput: {exc}")
    return out


def missing(expected: Iterable[str], answers: Mapping[str, BatchAnswer]) -> list[str]:
    """Record ids with no usable answer (absent or error): skips with a reason, not guesses."""
    return sorted(r for r in expected if r not in answers or answers[r].text is None)


def job_request(
    *,
    job_name: str,
    model_id: str,
    role_arn: str,
    input_s3_uri: str,
    output_s3_uri: str,
) -> dict[str, Any]:
    """Arguments of `bedrock.create_model_invocation_job` for a Converse-type batch job."""
    for uri in (input_s3_uri, output_s3_uri):
        if not uri.startswith("s3://"):
            raise ValueError(f"not an S3 URI: {uri}")
    return {
        "jobName": job_name,
        "modelId": model_id,
        "roleArn": role_arn,
        "modelInvocationType": "Converse",
        "inputDataConfig": {"s3InputDataConfig": {"s3Uri": input_s3_uri}},
        "outputDataConfig": {"s3OutputDataConfig": {"s3Uri": output_s3_uri}},
    }
