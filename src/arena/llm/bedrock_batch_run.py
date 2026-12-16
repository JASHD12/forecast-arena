"""Run one Bedrock batch inference job: upload, create, poll, read (T466b; ergo-r1 prereg).

The clients are injected (`bedrock` is the control plane client, `s3` the S3 client), so the
tests need no account (S8). Facts from the AWS docs read 2026-12-04 (docs/SOURCES.md): job
statuses are Submitted, Validating, Scheduled, InProgress, Stopping, Stopped, Completed,
PartiallyCompleted, Failed and Expired; `GetModelInvocationJob` takes the job ARN or id and
reports `status` and, on failure, `message`; the output is one JSONL file per input file plus
`manifest.json.out`, in a layout the docs do not state, so the output is found by listing the
output prefix, never by guessing a name. The per-job record minimum is a quota the docs do not
state: a refusal by the service is reported as its message (I5). A record without an answer is
a skip with a reason, never a guess (I6).
"""

from __future__ import annotations

import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any, Protocol

from arena.llm.bedrock_batch import BatchAnswer, job_request, parse_output, to_jsonl

DONE = frozenset({"Completed", "PartiallyCompleted", "Failed", "Stopped", "Expired"})
USABLE = frozenset({"Completed", "PartiallyCompleted"})


class BatchError(RuntimeError):
    """The job did not produce a result (refused, failed, expired, stopped or timed out)."""


class _Bedrock(Protocol):
    def create_model_invocation_job(self, **kwargs: Any) -> dict[str, Any]: ...
    def get_model_invocation_job(self, **kwargs: Any) -> dict[str, Any]: ...


class _S3(Protocol):
    def put_object(self, **kwargs: Any) -> Any: ...
    def list_objects_v2(self, **kwargs: Any) -> dict[str, Any]: ...
    def get_object(self, **kwargs: Any) -> dict[str, Any]: ...


@dataclass(frozen=True)
class BatchResult:
    """What a finished job returned."""

    job_arn: str
    status: str
    answers: dict[str, BatchAnswer]
    missing: list[str]


def submit(
    bedrock: _Bedrock,
    s3: _S3,
    *,
    bucket: str,
    prefix: str,
    job_name: str,
    model_id: str,
    role_arn: str,
    records: Sequence[tuple[str, dict[str, Any]]],
) -> str:
    """Upload the input file and create the job; returns the job ARN."""
    prefix = prefix.strip("/")
    body = to_jsonl(records)
    in_key = f"{prefix}/{job_name}/input/records.jsonl"
    s3.put_object(Bucket=bucket, Key=in_key, Body=body.encode("utf-8"))
    request = job_request(
        job_name=job_name,
        model_id=model_id,
        role_arn=role_arn,
        input_s3_uri=f"s3://{bucket}/{in_key}",
        output_s3_uri=f"s3://{bucket}/{prefix}/{job_name}/output/",
    )
    return str(bedrock.create_model_invocation_job(**request)["jobArn"])


def wait(
    bedrock: _Bedrock,
    job_arn: str,
    *,
    timeout_s: float = 3600.0,
    poll_s: float = 30.0,
    sleep: Callable[[float], None] = time.sleep,
    clock: Callable[[], float] = time.monotonic,
) -> str:
    """Poll until the job ends; a failure or a timeout raises with the service message."""
    start = clock()
    while True:
        job = bedrock.get_model_invocation_job(jobIdentifier=job_arn)
        status = str(job.get("status", ""))
        if status in USABLE:
            return status
        if status in DONE:
            raise BatchError(f"job {status}: {job.get('message', 'no message')}")
        if clock() - start >= timeout_s:
            raise BatchError(f"job still {status or 'unknown'} after {timeout_s:.0f} s")
        sleep(poll_s)


def read_output(s3: _S3, *, bucket: str, prefix: str) -> list[str]:
    """All lines of the result files under the output prefix (the manifest is skipped)."""
    lines: list[str] = []
    token: str | None = None
    while True:
        kwargs: dict[str, Any] = {"Bucket": bucket, "Prefix": prefix}
        if token:
            kwargs["ContinuationToken"] = token
        page = s3.list_objects_v2(**kwargs)
        for obj in page.get("Contents", []):
            key = str(obj["Key"])
            if not key.endswith(".jsonl.out"):
                continue
            data = s3.get_object(Bucket=bucket, Key=key)["Body"].read().decode("utf-8")
            lines.extend(data.splitlines())
        if not page.get("IsTruncated"):
            return lines
        token = str(page["NextContinuationToken"])


def run(  # noqa: PLR0913
    bedrock: _Bedrock,
    s3: _S3,
    *,
    bucket: str,
    prefix: str,
    job_name: str,
    model_id: str,
    role_arn: str,
    records: Sequence[tuple[str, dict[str, Any]]],
    timeout_s: float = 3600.0,
    poll_s: float = 30.0,
    sleep: Callable[[float], None] = time.sleep,
    clock: Callable[[], float] = time.monotonic,
) -> BatchResult:
    """The whole flow for one job."""
    arn = submit(
        bedrock, s3, bucket=bucket, prefix=prefix, job_name=job_name,
        model_id=model_id, role_arn=role_arn, records=records,
    )  # fmt: skip
    status = wait(bedrock, arn, timeout_s=timeout_s, poll_s=poll_s, sleep=sleep, clock=clock)
    out_prefix = f"{prefix.strip('/')}/{job_name}/output/"
    answers = parse_output(read_output(s3, bucket=bucket, prefix=out_prefix))
    expected = [rid for rid, _ in records]
    gone = sorted(r for r in expected if r not in answers or answers[r].text is None)
    return BatchResult(arn, status, answers, gone)


SMOKE_QUESTIONS = (
    "Is 17 a prime number? Answer with a probability between 0 and 1 and one sentence.",
    "Is the Earth larger than the Moon? Answer with a probability between 0 and 1.",
    "Does 2 + 2 equal 5? Answer with a probability between 0 and 1.",
)


def smoke_records(n: int, *, max_tokens: int) -> list[tuple[str, dict[str, Any]]]:
    """`n` fixed public questions (no personal data) to see whether the service accepts a job."""
    from arena.llm.bedrock_batch import converse_body

    system = "You answer yes/no questions with a probability. Be brief."
    questions = [SMOKE_QUESTIONS[i % len(SMOKE_QUESTIONS)] for i in range(n)]
    return [
        (f"s{i:03d}", converse_body(system, q, max_tokens=max_tokens))
        for i, q in enumerate(questions)
    ]


def summarise(result: BatchResult) -> dict[str, Any]:
    """A compact, ledger-free summary: counts, tokens and the first answers (labelled smoke)."""
    got = [a for a in result.answers.values() if a.text is not None]
    return {
        "kind": "ergo_batch_smoke",
        "status": result.status,
        "job_arn": result.job_arn,
        "answered": len(got),
        "missing": result.missing,
        "input_tokens": sum(a.input_tokens for a in got),
        "output_tokens": sum(a.output_tokens for a in got),
        "sample": [{"id": a.record_id, "text": (a.text or "")[:160]} for a in got[:3]],
    }
