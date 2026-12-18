"""T466b: the batch flow with fake clients (no AWS, no network)."""

from __future__ import annotations

import io
import json

import pytest

from arena.llm.bedrock_batch import converse_body
from arena.llm.bedrock_batch_run import BatchError, read_output, run, submit, wait


class FakeS3:
    def __init__(self, output: dict[str, str] | None = None, page: int = 100) -> None:
        self.objects: dict[str, bytes] = {}
        self.output = output or {}
        self.page = page

    def put_object(self, **kw: object) -> None:
        self.objects[str(kw["Key"])] = bytes(kw["Body"])  # type: ignore[arg-type]

    def list_objects_v2(self, **kw: object) -> dict[str, object]:
        keys = sorted(k for k in self.output if k.startswith(str(kw["Prefix"])))
        start = int(str(kw.get("ContinuationToken", "0")))
        chunk = keys[start : start + self.page]
        more = start + self.page < len(keys)
        res: dict[str, object] = {"Contents": [{"Key": k} for k in chunk], "IsTruncated": more}
        if more:
            res["NextContinuationToken"] = str(start + self.page)
        return res

    def get_object(self, **kw: object) -> dict[str, object]:
        return {"Body": io.BytesIO(self.output[str(kw["Key"])].encode())}


class FakeBedrock:
    def __init__(self, statuses: list[str], message: str = "") -> None:
        self.statuses = list(statuses)
        self.message = message
        self.created: dict[str, object] = {}

    def create_model_invocation_job(self, **kw: object) -> dict[str, str]:
        self.created = dict(kw)
        return {"jobArn": "arn:aws:bedrock:eu-north-1:1:model-invocation-job/abc123def456"}

    def get_model_invocation_job(self, **kw: object) -> dict[str, str]:
        assert "jobIdentifier" in kw
        status = self.statuses.pop(0) if len(self.statuses) > 1 else self.statuses[0]
        return {"status": status, "message": self.message}


def _line(rid: str, text: str | None) -> str:
    if text is None:
        return json.dumps({"recordId": rid, "error": {"errorMessage": "throttled"}})
    mo = {
        "output": {"message": {"content": [{"text": text}]}},
        "usage": {"inputTokens": 5, "outputTokens": 2},
    }
    return json.dumps({"recordId": rid, "modelOutput": mo})


RECORDS = [(f"r{i}", converse_body("s", f"q{i}", max_tokens=50)) for i in range(3)]


def test_full_flow_reads_answers_and_lists_missing_records():
    prefix = "lab/job1/output/"
    s3 = FakeS3(
        {
            prefix + "records.jsonl.out": "\n".join([_line("r0", "yes"), _line("r1", None)]) + "\n",
            prefix + "manifest.json.out": "{}",
        }
    )
    bedrock = FakeBedrock(["Submitted", "InProgress", "Completed"])
    sleeps: list[float] = []
    res = run(
        bedrock, s3, bucket="b", prefix="/lab/", job_name="job1", model_id="m", role_arn="role",
        records=RECORDS, sleep=sleeps.append,
    )  # fmt: skip
    assert res.status == "Completed" and len(sleeps) == 2
    assert res.answers["r0"].text == "yes" and res.answers["r0"].output_tokens == 2
    assert res.missing == ["r1", "r2"]  # an error line and an absent record are both skips (I6)
    assert bedrock.created["modelInvocationType"] == "Converse"
    assert "lab/job1/input/records.jsonl" in s3.objects
    first = json.loads(s3.objects["lab/job1/input/records.jsonl"].splitlines()[0])
    assert first["recordId"] == "r0"


def test_a_refused_or_failed_job_raises_with_the_service_message():
    with pytest.raises(BatchError, match="Failed: too few records"):
        wait(FakeBedrock(["Validating", "Failed"], "too few records"), "arn", sleep=lambda _s: None)


def test_wait_times_out_instead_of_polling_forever():
    now = [0.0]

    def clock() -> float:
        return now[0]

    def sleep(s: float) -> None:
        now[0] += s

    with pytest.raises(BatchError, match="still InProgress after 90 s"):
        wait(FakeBedrock(["InProgress"]), "arn", timeout_s=90, poll_s=30, sleep=sleep, clock=clock)


def test_partially_completed_is_usable():
    assert (
        wait(FakeBedrock(["PartiallyCompleted"]), "arn", sleep=lambda _s: None)
        == "PartiallyCompleted"
    )


def test_output_listing_follows_pages_and_skips_the_manifest():
    out = {f"p/{i}.jsonl.out": _line(f"r{i}", "x") for i in range(5)}
    out["p/manifest.json.out"] = "{}"
    lines = read_output(FakeS3(out, page=2), bucket="b", prefix="p/")
    assert len(lines) == 5


def test_submit_rejects_duplicate_record_ids():
    with pytest.raises(ValueError):
        submit(
            FakeBedrock(["Completed"]), FakeS3(), bucket="b", prefix="p", job_name="j",
            model_id="m", role_arn="r", records=[RECORDS[0], RECORDS[0]],
        )  # fmt: skip


def test_smoke_records_and_summary_are_public_and_compact():
    from arena.llm.bedrock_batch import BatchAnswer
    from arena.llm.bedrock_batch_run import BatchResult, smoke_records, summarise

    recs = smoke_records(5, max_tokens=60)
    assert [r for r, _ in recs] == ["s000", "s001", "s002", "s003", "s004"]
    res = BatchResult("arn", "Completed", {"s000": BatchAnswer("s000", "0.9 yes", 7, 3)}, ["s001"])
    out = summarise(res)
    assert out["answered"] == 1 and out["missing"] == ["s001"] and out["output_tokens"] == 3


def test_cli_refuses_outside_actions_and_runs_with_fake_clients(monkeypatch, tmp_path):
    import sys
    import types

    from click.testing import CliRunner

    from arena.cli import main

    args = ["lab", "ergo-batch", "--bucket", "b", "--role-arn", "r", "--model-id", "m"]
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    assert CliRunner().invoke(main, args).exit_code == 2

    out_key = "smoke/j1/output/records.jsonl.out"
    s3 = FakeS3({out_key: "\n".join(_line(f"s{i:03d}", "0.9") for i in range(3)) + "\n"})
    bedrock = FakeBedrock(["Completed"])
    fake = types.SimpleNamespace(client=lambda name, **_kw: bedrock if name == "bedrock" else s3)
    monkeypatch.setitem(sys.modules, "boto3", fake)
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    target = tmp_path / "r.json"
    res = CliRunner().invoke(main, [*args, "--job-name", "j1", "--out", str(target)])
    assert res.exit_code == 0, res.output
    assert json.loads(target.read_text())["answered"] == 3

    bad = FakeBedrock(["Failed"], "too few records")
    fake.client = lambda name, **_kw: bad if name == "bedrock" else s3
    res = CliRunner().invoke(main, [*args, "--job-name", "j2", "--out", str(target)])
    assert res.exit_code == 1 and "too few records" in res.output
