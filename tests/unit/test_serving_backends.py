"""T478: backend command lines and the generic server, with fake processes (no engine runs)."""

import pytest

from arena.llm.serving_backends import BACKENDS, ServingServer, ServingStartError, flags


class FakeProc:
    def __init__(self, exits_with: int | None = None) -> None:
        self.returncode = exits_with
        self.terminated = False

    def poll(self) -> int | None:
        return self.returncode

    def terminate(self) -> None:
        self.terminated = True
        self.returncode = -15

    def wait(self, timeout: float) -> None:
        return None

    def kill(self) -> None:
        self.returncode = -9


class Clock:
    def __init__(self) -> None:
        self.t = 0.0

    def now(self) -> float:
        return self.t

    def sleep(self, s: float) -> None:
        self.t += s


def server(backend: str, healthy_after: float = 4.0, exit_code: int | None = None, **kw):
    clock, procs = Clock(), []

    def popen(argv, env):
        procs.append(FakeProc(exit_code))
        return procs[-1]

    s = ServingServer(
        backend,
        "M",
        popen=popen,
        healthy=lambda url: clock.t >= healthy_after,
        monotonic=clock.now,
        sleep=clock.sleep,
        **kw,
    )
    return s, procs


def test_command_lines_come_from_the_documented_flags() -> None:
    assert BACKENDS["vllm"].command("m", 8000)[1:3] == ["serve", "m"]
    sg = BACKENDS["sglang"].command("m", 30000)
    assert sg[:3] == ["python", "-m", "sglang.launch_server"]
    assert sg[sg.index("--model-path") + 1] == "m" and "--port" in sg and "--device" not in sg
    assert "--device" in BACKENDS["sglang"].command("m", 30000, device="cpu")
    ll = BACKENDS["llamacpp"].command("m.gguf", 8080, parallel=4)
    assert ll[1:3] == ["-m", "m.gguf"] and ll[ll.index("-np") + 1] == "4"
    assert ll[ll.index("-c") + 1] == str(4096 * 4)
    tr = BACKENDS["trtllm"].command("m", 8000)
    assert tr[1] == "m" and "--host" in tr and BACKENDS["trtllm"].needs_gpu
    lr = BACKENDS["litertlm"].command("q.litertlm", 9379, backend="gpu")
    assert lr[1:3] == ["serve", "q.litertlm"] and "--backend=gpu" in lr
    assert flags(lr) == ["--backend", "--port"]


def test_health_and_base_urls_follow_the_backend() -> None:
    s, _ = server("llamacpp")
    assert (
        s.base_url == "http://127.0.0.1:8080/v1" and BACKENDS["llamacpp"].health_path == "/health"
    )
    assert server("litertlm")[0].port == 9379 and server("sglang")[0].port == 30000


def test_start_records_cold_start_and_always_stops() -> None:
    s, procs = server("vllm", healthy_after=6.0)
    with s:
        assert s.startup_seconds == 6.0
    assert procs[0].terminated


def test_a_server_that_exits_or_never_answers_raises_and_is_stopped() -> None:
    s, _ = server("sglang", healthy_after=1e9, exit_code=3)
    with pytest.raises(ServingStartError, match="exited with code 3"):
        s.__enter__()
    s2, procs2 = server("trtllm", healthy_after=1e9, startup_timeout=10.0)
    with pytest.raises(ServingStartError, match="no health answer"):
        s2.__enter__()
    assert procs2[0].terminated


def test_unknown_backend_and_double_stop() -> None:
    with pytest.raises(ValueError, match="unknown backend"):
        ServingServer("tgi", "m")
    s, _ = server("vllm")
    s.stop()
    s.stop()
