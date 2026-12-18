"""T466: Bedrock batch input and output, pure functions (no AWS, S8)."""

import json

import pytest

from arena.llm import bedrock_batch as bb


def _out(rid, text="YES", i=10, o=3):
    return json.dumps(
        {
            "recordId": rid,
            "modelInput": {},
            "modelOutput": {
                "output": {"message": {"content": [{"text": text}]}},
                "usage": {"inputTokens": i, "outputTokens": o},
            },
        }
    )


def test_jsonl_is_deterministic_one_record_per_line_with_a_converse_body():
    body = bb.converse_body("sys", "q", max_tokens=50)
    text = bb.to_jsonl([("r1", body), ("r2", body)])
    lines = text.splitlines()
    assert len(lines) == 2 and text.endswith("\n")
    first = json.loads(lines[0])
    assert first["recordId"] == "r1" and first["modelInput"]["inferenceConfig"]["maxTokens"] == 50
    assert first["modelInput"]["messages"][0]["content"] == [{"text": "q"}]
    assert text == bb.to_jsonl([("r1", body), ("r2", body)])


def test_bad_record_ids_are_refused():
    body = bb.converse_body("s", "q", max_tokens=5)
    with pytest.raises(ValueError):
        bb.to_jsonl([("a", body), ("a", body)])
    with pytest.raises(ValueError):
        bb.to_jsonl([("x" * 12, body)])


def test_output_parsing_keeps_errors_as_errors_and_reports_missing_records():
    err = json.dumps({"recordId": "r2", "error": {"errorCode": 400, "errorMessage": "bad"}})
    bad = json.dumps({"recordId": "r3", "modelOutput": {"oops": 1}})
    got = bb.parse_output([_out("r1", "NO", 7, 2), err, bad, ""])
    assert got["r1"].text == "NO" and (got["r1"].input_tokens, got["r1"].output_tokens) == (7, 2)
    assert got["r2"].text is None and "400" in (got["r2"].error or "")
    assert got["r3"].text is None and "malformed" in (got["r3"].error or "")
    assert bb.missing(["r1", "r2", "r3", "r4"], got) == ["r2", "r3", "r4"]


def test_job_request_is_a_converse_job_between_s3_uris():
    req = bb.job_request(
        job_name="ergo-r1", model_id="global.amazon.ergo-1.0", role_arn="arn:aws:iam::1:role/x",
        input_s3_uri="s3://b/in.jsonl", output_s3_uri="s3://b/out/",
    )  # fmt: skip
    assert req["modelInvocationType"] == "Converse"
    assert req["inputDataConfig"]["s3InputDataConfig"]["s3Uri"] == "s3://b/in.jsonl"
    with pytest.raises(ValueError):
        bb.job_request(
            job_name="j", model_id="m", role_arn="r", input_s3_uri="b/in", output_s3_uri="s3://b/"
        )
