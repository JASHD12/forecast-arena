"""Serverless llama.cpp (T495): handler, client, REPORT parsing, cost arithmetic, with fakes."""

import base64
import importlib.util
import io
import json
from pathlib import Path

import pytest

from arena.lab import lambda_bench as lb
from arena.llm.client import LLMError, UserText
from arena.llm.lambda_llm import LambdaLLM, parse_report

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("llm_handler", ROOT / "apps/llm_lambda/handler.py")
h = importlib.util.module_from_spec(spec)
spec.loader.exec_module(h)

REPORT = (
    "START RequestId: x\n"
    "REPORT RequestId: x\tDuration: 2500.50 ms\tBilled Duration: 2501 ms\tMemory Size: 4096 MB\t"
    "Max Memory Used: 1900 MB\tInit Duration: 8200.10 ms\n"
)


class FakeLambda:
    def __init__(self, body: dict, error: str | None = None) -> None:
        self.body, self.error, self.calls = body, error, []

    def invoke(self, **kw):
        self.calls.append(kw)
        out = {
            "Payload": io.BytesIO(json.dumps(self.body).encode()),
            "LogResult": base64.b64encode(REPORT.encode()).decode(),
        }
        if self.error:
            out["FunctionError"] = self.error
        return out


def test_parse_report_reads_the_numbers() -> None:
    r = parse_report(REPORT)
    assert r == {
        "billed_ms": 2501.0,
        "duration_ms": 2500.5,
        "init_ms": 8200.1,
        "memory_mb": 4096.0,
        "max_used_mb": 1900.0,
    }


def test_client_returns_the_answer_and_keeps_the_report() -> None:
    body = {
        "text": '{"p": 0.7}',
        "finish_reason": "stop",
        "prompt_tokens": 40,
        "completion_tokens": 9,
    }
    fake = FakeLambda(body | {"load_s": 7.5})
    llm = LambdaLLM("fn", "m", client=fake)
    r = llm.complete("sys", [UserText("q")], max_tokens=64)
    assert r.text == '{"p": 0.7}' and r.usage.output_tokens == 9
    sent = json.loads(fake.calls[0]["Payload"])
    assert sent == {"system": "sys", "user": "q", "max_tokens": 64}
    assert fake.calls[0]["LogType"] == "Tail"
    assert llm.reports[0]["billed_ms"] == 2501.0 and llm.reports[0]["load_s"] == 7.5


def test_function_error_is_an_llm_error_not_a_guess() -> None:
    llm = LambdaLLM("fn", "m", client=FakeLambda({"errorMessage": "boom"}, error="Unhandled"))
    with pytest.raises(LLMError):
        llm.complete("s", [UserText("q")], max_tokens=8)


def test_cost_arithmetic_uses_billed_gb_seconds() -> None:
    reports = [{"billed_ms": 2000.0, "memory_mb": 1024.0}] * 2
    c = lb.cost(reports, gb_s_price=0.5)
    assert c["billed_gb_s"] == 4.0
    assert c["usd_upper_bound"] == pytest.approx(4.0 * 0.5 + 2 * lb.PRICE_PER_REQUEST, abs=1e-6)
    assert c["usd_per_1000_answers"] == pytest.approx(c["usd_upper_bound"] / 2 * 1000, abs=1e-3)
    assert lb.cost([])["usd_per_1000_answers"] is None


def test_cold_starts_counts_init_and_load() -> None:
    cs = lb.cold_starts([{"init_ms": 8000.0, "load_s": 7.0}, {}, {"billed_ms": 1.0}])
    assert cs == {"cold_invocations": 1, "init_s": 8.0, "model_load_s": 7.0}


def test_build_labels_the_result_as_a_measurement() -> None:
    r = lb.build(
        function="f",
        model="m",
        memory_mb=4096,
        cells={1: {"answered": 24, "n": 24}},
        reports=[],
        golden="g.jsonl",
        golden_sha256="abc",
        n=24,
    )
    assert r["status"] == "ran" and r["parse_rate"] == 1.0 and "not a live forecast" in r["label"]


def test_handler_loads_once_and_reports_load_only_on_the_first_call(monkeypatch) -> None:
    calls = []

    def backend(messages, max_tokens, stop):
        calls.append((messages, max_tokens))
        return {
            "choices": [{"message": {"content": "{}"}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 3, "completion_tokens": 1},
        }

    loads = []

    def fake_load():
        first = not loads
        loads.append(1)
        return backend, (1.25 if first else None)

    monkeypatch.setattr(h, "_load", fake_load)
    a = h.lambda_handler({"system": "s", "user": "u", "max_tokens": 9999})
    b = h.lambda_handler({"user": "u"})
    assert a["load_s"] == 1.25 and b["load_s"] is None
    assert calls[0][1] == h.MAX_TOKENS_CAP  # a request cannot raise the cap
    assert a["completion_tokens"] == 1


def test_workflow_is_manual_keyless_and_in_the_aws_environment() -> None:
    import yaml

    text = (ROOT / ".github/workflows/llm-lambda-bench.yml").read_text("utf-8")
    doc = yaml.safe_load(text)
    assert list(doc.get("on", doc.get(True))) == ["workflow_dispatch"]
    assert "AWS_ACCESS_KEY_ID" not in text and "secrets." not in text
    assert doc["permissions"] == {"id-token": "write", "contents": "read"}
    for job in doc["jobs"].values():
        assert job["environment"] == "aws" and "vars.AWS_ROLE_DEPLOY" in job["if"]


def test_terraform_is_off_by_default_and_has_no_public_url() -> None:
    tf = (ROOT / "infra/aws/llm_lambda.tf").read_text("utf-8")
    var = (ROOT / "infra/aws/variables.tf").read_text("utf-8")
    assert "aws_lambda_function_url" not in tf and "aws_apigatewayv2" not in tf
    assert 'architectures                  = ["arm64"]' in tf
    assert "reserved_concurrent_executions = var.lambda_reserved_concurrency" in tf
    assert "default     = -1" in var.split('variable "lambda_reserved_concurrency"')[1]
    block = var.split('variable "enable_llm_lambda"')[1].split("}")[0]
    assert "default     = false" in block


def test_dockerfile_installs_what_the_model_download_imports() -> None:
    """The first image build failed on `No module named huggingface_hub` (2026-12-05)."""
    text = (ROOT / "Dockerfile.llm_lambda").read_text("utf-8")
    pin = "huggingface-hub==1.33.0"
    assert f"pip install {pin}" in text
    assert pin in (ROOT / "requirements/rag.txt").read_text("utf-8")  # one version everywhere
    assert text.index(pin) < text.index("model_path(Path('/opt/gguf'))")


def test_default_client_waits_for_a_cold_start_and_never_retries(monkeypatch) -> None:
    """A retry would run and bill the function twice; the read timeout must exceed its 300 s."""
    import sys
    import types

    seen = {}
    fake_boto3 = types.SimpleNamespace(
        client=lambda name, config=None: seen.update(config=config) or object()
    )
    fake_config = types.SimpleNamespace(Config=lambda **kw: kw)
    monkeypatch.setitem(sys.modules, "boto3", fake_boto3)
    monkeypatch.setitem(sys.modules, "botocore", types.SimpleNamespace())
    monkeypatch.setitem(sys.modules, "botocore.config", fake_config)
    LambdaLLM("fn", "m")
    cfg = seen["config"]
    assert cfg["read_timeout"] > 300 and cfg["retries"] == {"max_attempts": 0}


def test_not_runnable_records_the_reason_and_no_numbers() -> None:
    r = lb.not_runnable("f", "m", "lambda function error: boom")
    assert r["status"] == "not_runnable" and r["reason"].endswith("boom")
    assert "cells" not in r and "cost" not in r  # nothing is estimated (I5)


def test_dockerfile_builds_llama_cpp_for_a_generic_cpu() -> None:
    """The first image crashed on Lambda with `illegal instruction` (built with native CPU flags)."""
    text = (ROOT / "Dockerfile.llm_lambda").read_text("utf-8")
    assert 'CMAKE_ARGS="-DGGML_NATIVE=OFF"' in text
    assert text.index("GGML_NATIVE=OFF") < text.index("pip install -r requirements/lock.txt")
