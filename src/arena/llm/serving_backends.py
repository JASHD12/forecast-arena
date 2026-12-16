"""Backend-neutral serving harness for the serving lab (T478, T487).

Generalises `vllm_server.VllmServer`: a `ServingBackend` knows how to build the command line of one
inference server and which URL answers when it is ready; `ServingServer` starts it, waits, records
the cold start and always stops it. The arena then talks to any of them through the existing
`OpenAICompatibleLLM` client. The servers live only inside a benchmark job (S9). Tests use fake
processes and clocks: no engine is imported or started in `make check`.

Flags come from each engine's official documentation read on 2026-12-04 (docs/SOURCES.md, section
"Serving engines"). Where the docs did not state a health path (SGLang, LiteRT-LM) the OpenAI
`/v1/models` listing is used; vLLM's `/health` is the path the measured r1 run used.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import time as _time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from types import TracebackType
from typing import Any

from arena.llm.vllm_server import MAX_MODEL_LEN, REVISION, health_ok
from arena.llm.vllm_server import command as vllm_command

DEFAULT_PORTS = {"vllm": 8000, "sglang": 30000, "llamacpp": 8080, "trtllm": 8000, "litertlm": 9379}


class ServingStartError(RuntimeError):
    """The server did not become healthy (it exited, or the deadline passed)."""


@dataclass(frozen=True)
class ServingBackend:
    """One inference server: how to start it and where it says it is ready."""

    name: str
    argv: Callable[..., list[str]]
    health_path: str
    base_path: str = "/v1"
    needs_gpu: bool = False

    def command(self, model: str, port: int, **opts: Any) -> list[str]:
        """The command line for `model` on `port`."""
        return self.argv(model, port, **opts)


def _which(name: str) -> str:
    return shutil.which(name) or name


def _vllm(model: str, port: int, max_model_len: int = MAX_MODEL_LEN, **_: Any) -> list[str]:
    return vllm_command(model, port, max_model_len)


def _sglang(
    model: str, port: int, max_model_len: int = MAX_MODEL_LEN, device: str = "", **_: Any
) -> list[str]:
    argv = [
        "python",
        "-m",
        "sglang.launch_server",
        "--model-path",
        model,
        "--host",
        "127.0.0.1",
        "--port",
        str(port),
        "--context-length",
        str(max_model_len),
        "--dtype",
        "bfloat16",
    ]
    return [*argv, "--device", device] if device else argv


def _llamacpp(
    model: str, port: int, max_model_len: int = MAX_MODEL_LEN, parallel: int = 4, **_: Any
) -> list[str]:
    # `model` is a GGUF path; continuous batching and the prompt cache are on by default
    return [
        _which("llama-server"),
        "-m",
        model,
        "--host",
        "127.0.0.1",
        "--port",
        str(port),
        "-c",
        str(max_model_len * parallel),
        "-np",
        str(parallel),
    ]


def _trtllm(model: str, port: int, **_: Any) -> list[str]:
    return [_which("trtllm-serve"), model, "--host", "127.0.0.1", "--port", str(port)]


def _litertlm(model: str, port: int, backend: str = "cpu", **_: Any) -> list[str]:
    # `model` is the .litertlm file; the model page documents `litert-lm serve` on port 9379
    return [_which("litert-lm"), "serve", model, f"--backend={backend}", "--port", str(port)]


BACKENDS: dict[str, ServingBackend] = {
    "vllm": ServingBackend("vllm", _vllm, "/health"),
    "sglang": ServingBackend("sglang", _sglang, "/v1/models", needs_gpu=False),
    "llamacpp": ServingBackend("llamacpp", _llamacpp, "/health"),
    "trtllm": ServingBackend("trtllm", _trtllm, "/health", needs_gpu=True),
    "litertlm": ServingBackend("litertlm", _litertlm, "/v1/models"),
}


class ServingServer:
    """`with ServingServer("llamacpp", model_path) as s:` gives `s.base_url` for the client."""

    def __init__(  # noqa: PLR0913
        self,
        backend: str,
        model: str,
        *,
        port: int | None = None,
        env: Mapping[str, str] | None = None,
        startup_timeout: float = 600.0,
        options: Mapping[str, Any] | None = None,
        popen: Callable[..., Any] = subprocess.Popen,
        healthy: Callable[[str], bool] = health_ok,
        monotonic: Callable[[], float] = _time.monotonic,
        sleep: Callable[[float], None] = _time.sleep,
    ) -> None:
        if backend not in BACKENDS:
            raise ValueError(f"unknown backend {backend!r}; expected one of {sorted(BACKENDS)}")
        self.backend = BACKENDS[backend]
        self.model = model
        self.port = port or DEFAULT_PORTS[backend]
        self.argv = self.backend.command(model, self.port, **dict(options or {}))
        self.env = {**os.environ, **(env or {})}
        self.startup_timeout = startup_timeout
        self.popen, self.healthy = popen, healthy
        self.monotonic, self.sleep = monotonic, sleep
        self.proc: Any = None
        self.startup_seconds: float | None = None

    @property
    def base_url(self) -> str:
        """The OpenAI-compatible base URL of the running server."""
        return f"http://127.0.0.1:{self.port}{self.backend.base_path}"

    def __enter__(self) -> ServingServer:
        started = self.monotonic()
        self.proc = self.popen(self.argv, env=self.env)
        health = f"http://127.0.0.1:{self.port}{self.backend.health_path}"
        try:
            while not self.healthy(health):
                if self.proc.poll() is not None:
                    raise ServingStartError(
                        f"{self.backend.name} exited with code {self.proc.returncode}"
                    )
                if self.monotonic() - started > self.startup_timeout:
                    raise ServingStartError(f"no health answer within {self.startup_timeout:.0f}s")
                self.sleep(2.0)
        except BaseException:
            self.stop()
            raise
        self.startup_seconds = self.monotonic() - started
        return self

    def stop(self) -> None:
        """Terminate the process (SIGTERM, then kill after 30 s); safe to call twice."""
        proc, self.proc = self.proc, None
        if proc is None or proc.poll() is not None:
            return
        proc.terminate()
        try:
            proc.wait(timeout=30)
        except subprocess.TimeoutExpired:
            proc.kill()

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        self.stop()


def flags(argv: Sequence[str]) -> list[str]:
    """The `--flags` of a command line."""
    return [a.split("=", 1)[0] for a in argv if a.startswith("--")]


__all__ = ["BACKENDS", "REVISION", "ServingBackend", "ServingServer", "ServingStartError", "flags"]
