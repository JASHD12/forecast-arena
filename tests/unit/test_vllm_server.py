"""T425: the vLLM server wrapper with fake processes (no vLLM, no network)."""

import subprocess

import pytest

from arena.llm.vllm_server import MODEL, VllmServer, VllmStartError, command


class FakeProc:
    def __init__(self, exits_with=None):
        self.exits_with, self.terminated, self.killed = exits_with, False, False
        self.returncode = exits_with

    def poll(self):
        return self.exits_with if self.exits_with is not None else (0 if self.terminated else None)

    def terminate(self):
        self.terminated = True

    def wait(self, timeout=None):
        return 0

    def kill(self):
        self.killed = True


class Clock:
    def __init__(self):
        self.t = 0.0

    def now(self):
        return self.t

    def sleep(self, s):
        self.t += s


def make(proc, healthy, timeout=600.0):
    clk = Clock()
    s = VllmServer(
        popen=lambda argv, env=None: proc,
        healthy=healthy,
        monotonic=clk.now,
        sleep=clk.sleep,
        startup_timeout=timeout,
    )
    return s, clk


def test_the_command_serves_the_pinned_model_in_bf16_on_localhost():
    argv = command()
    assert argv[1:3] == ["serve", MODEL] and argv[0].endswith("vllm") and "bfloat16" in argv
    assert argv[argv.index("--revision") + 1] == "989aa7980e4cf806f80c7fef2b1adb7bc71aa306"
    assert argv[argv.index("--port") + 1] == "8000" and "--max-model-len" in argv


def test_it_waits_for_health_records_the_cold_start_and_stops_the_process():
    answers = iter([False, False, True])
    proc = FakeProc()
    s, _ = make(proc, lambda url: next(answers))
    with s as server:
        assert server.base_url == "http://127.0.0.1:8000/v1"
        assert server.startup_seconds == pytest.approx(4.0)
        assert not proc.terminated
    assert proc.terminated


def test_a_process_that_exits_early_is_an_error_and_is_not_left_running():
    proc = FakeProc(exits_with=3)
    s, _ = make(proc, lambda url: False)
    with pytest.raises(VllmStartError, match="code 3"):
        s.__enter__()


def test_the_startup_deadline_stops_the_process():
    proc = FakeProc()
    s, _ = make(proc, lambda url: False, timeout=10.0)
    with pytest.raises(VllmStartError, match="within 10s"):
        s.__enter__()
    assert proc.terminated


def test_the_server_is_stopped_when_the_body_raises():
    proc = FakeProc()
    s, _ = make(proc, lambda url: True)
    with pytest.raises(ValueError), s:
        raise ValueError("boom")
    assert proc.terminated


def test_a_stuck_process_is_killed():
    class Stuck(FakeProc):
        def wait(self, timeout=None):
            raise subprocess.TimeoutExpired("vllm", timeout)

        def poll(self):
            return None

    proc = Stuck()
    s, _ = make(proc, lambda url: True)
    with s:
        pass
    assert proc.killed
