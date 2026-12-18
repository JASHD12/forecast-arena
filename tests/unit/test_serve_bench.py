"""T478: result building, repeat agreement and the serve-bench command with a fake server."""

import json
from pathlib import Path

import pytest
from click.testing import CliRunner

from arena.cli import main
from arena.lab import serve_bench as sb


def test_meminfo_and_agreement_and_results() -> None:
    assert sb.meminfo_gb("MemTotal:       33554432 kB\nMemFree: 1 kB\n") == 32.0
    assert sb.meminfo_gb("nothing here") is None
    a = {"q1": 0.50, "q2": 0.30, "q3": 0.70}
    b = {"q1": 0.51, "q2": 0.40, "q4": 0.1}
    r = sb.agreement([a, b])
    assert r["compared"] == 2 and r["agree"] == 0.5 and r["max_abs_diff"] == pytest.approx(0.1)
    assert sb.agreement([a])["agree"] is None
    res = sb.build(
        backend="llamacpp",
        model="m.gguf",
        cells={1: {"answered": 20, "wall_s": 3.0}, 4: {"answered": 24}},
        startup_seconds=12.34,
        golden="g.jsonl",
        golden_sha256="0" * 64,
        repeats=[a, b],
        n=24,
        options={"parallel": "4"},
        hw={"ram_gb": 32.0, "gpus": []},
    )
    assert res["status"] == "ran" and res["parse_rate"] == pytest.approx(20 / 24)
    assert res["cold_start_s"] == 12.3 and res["hardware"]["ram_gb"] == 32.0
    nr = sb.not_runnable("litertlm", "q", "RAM 16 GB < 32 GB", {"ram_gb": 16.0})
    assert nr["status"] == "not_runnable" and "cells" not in nr


def test_the_command_runs_against_a_fake_server(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from arena.llm import serving_backends as sbk

    class Fake:
        startup_seconds = 1.5
        base_url = "http://127.0.0.1:1/v1"

        def __init__(self, backend: str, model: str, **kw: object) -> None:
            assert backend == "llamacpp" and kw["options"] == {"parallel": "2"}

        def __enter__(self) -> "Fake":
            return self

        def __exit__(self, *a: object) -> None:
            return None

    posted: list[str] = []

    def fake_post(
        url: str, headers: dict[str, str], body: bytes, timeout: float = 60.0
    ) -> tuple[int, bytes]:
        posted.append(url)
        answer = json.dumps({"probability": 0.4, "rationale": "fake", "key_factors": []})
        reply = {
            "choices": [{"message": {"content": answer}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 5},
        }
        return 200, json.dumps(reply).encode()

    monkeypatch.setattr(sbk, "ServingServer", Fake)
    monkeypatch.setattr("arena.llm.openai_compatible.urllib_post", fake_post)
    out = tmp_path / "r.json"
    res = CliRunner().invoke(
        main,
        [
            "lab",
            "serve-bench",
            "--backend",
            "llamacpp",
            "--model",
            "m.gguf",
            "--limit",
            "3",
            "--concurrency",
            "1,2",
            "--option",
            "parallel=2",
            "--out",
            str(out),
        ],
    )
    assert res.exit_code == 0, res.output
    r = json.loads(out.read_text())
    assert r["backend"] == "llamacpp" and set(r["cells"]) == {"1", "2"} and r["cold_start_s"] == 1.5
    assert r["agreement"]["repeats"] == 2


def test_gpu_info_and_hardware(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(sb.shutil, "which", lambda _n: None)
    assert sb.gpu_info() == []
    monkeypatch.setattr(sb.shutil, "which", lambda _n: "/usr/bin/nvidia-smi")

    class Done:
        stdout = "NVIDIA L4, 24576\nbroken line\n"

    monkeypatch.setattr(sb.subprocess, "run", lambda *a, **k: Done())
    assert sb.gpu_info() == [{"name": "NVIDIA L4", "vram_gb": 24.0}]
    hw = sb.hardware()
    assert hw["gpus"] == [{"name": "NVIDIA L4", "vram_gb": 24.0}] and hw["cpus"]


def test_serve_bench_records_not_runnable_when_nothing_answers_and_refuses_an_empty_model(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    from arena.lab import serve_bench as sbk2

    class Fake:
        base_url = "http://x"
        startup_seconds = 0.1

        def __init__(self, *a, **k) -> None:
            pass

        def __enter__(self):
            return self

        def __exit__(self, *a) -> None:
            return None

    def refuse(url, headers, body, timeout=60.0):
        return 500, b"{}"

    import arena.cli.labcmds.serving  # noqa: F401  (command registered)

    monkeypatch.setattr("arena.llm.serving_backends.ServingServer", Fake)
    monkeypatch.setattr("arena.llm.openai_compatible.urllib_post", refuse)
    out = tmp_path / "r.json"
    args = ["lab", "serve-bench", "--backend", "llamacpp", "--limit", "2", "--out", str(out)]
    res = CliRunner().invoke(main, [*args, "--model", "m.gguf"])
    assert res.exit_code == 0, res.output
    r = json.loads(out.read_text())
    assert r["status"] == "not_runnable" and "answered none" in r["reason"] and sbk2
    bad = CliRunner().invoke(main, [*args, "--model", ""])
    assert bad.exit_code != 0 and "empty" in bad.output
