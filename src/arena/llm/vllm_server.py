"""A vLLM server for the serving benchmark (T425): started, awaited and always stopped.

vLLM serves a model behind an OpenAI-compatible HTTP API; the arena talks to it with the
existing `OpenAICompatibleLLM` client. The server lives only inside the benchmark job (S9: no
long-running daemon): `VllmServer` is a context manager that starts `vllm serve`, waits until
`/health` answers, records how long that took (the cold start), and terminates the process on
exit, also after an error. Tests use fake processes and clocks; no vLLM runs in `make check`.
"""

from __future__ import annotations

import os
import subprocess
import sys
import time as _time
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from types import TracebackType
from typing import Any

MODEL = "Qwen/Qwen2.5-1.5B-Instruct"  # the base model of `llm_local` (Apache-2.0, not gated)
REVISION = "989aa7980e4cf806f80c7fef2b1adb7bc71aa306"  # pinned Hub revision (docs/SOURCES.md)
PORT = 8000
MAX_MODEL_LEN = 4096


class VllmStartError(RuntimeError):
    """The server did not become healthy (it exited, or the deadline passed)."""


def executable() -> str:
    """The `vllm` script of this Python environment (a venv is usually not on PATH), else `vllm`."""
    sibling = Path(sys.executable).with_name("vllm")
    return str(sibling) if sibling.exists() else "vllm"


def command(model: str = MODEL, port: int = PORT, max_model_len: int = MAX_MODEL_LEN) -> list[str]:
    """The `vllm serve` command line: bf16 (the CPU backend's recommended dtype)."""
    return [
        executable(),
        "serve",
        model,
        "--revision",
        REVISION,
        "--dtype",
        "bfloat16",
        "--port",
        str(port),
        "--max-model-len",
        str(max_model_len),
    ]


def health_ok(url: str) -> bool:
    """True if `GET url` answers 200."""
    try:
        with urllib.request.urlopen(url, timeout=3) as r:  # noqa: S310
            return bool(r.status == 200)
    except (urllib.error.URLError, OSError):
        return False


class VllmServer:
    """`with VllmServer(...) as server:` gives `server.base_url` for the OpenAI client."""

    def __init__(  # noqa: PLR0913
        self,
        model: str = MODEL,
        *,
        port: int = PORT,
        max_model_len: int = MAX_MODEL_LEN,
        env: Mapping[str, str] | None = None,
        startup_timeout: float = 600.0,
        popen: Callable[..., Any] = subprocess.Popen,
        healthy: Callable[[str], bool] = health_ok,
        monotonic: Callable[[], float] = _time.monotonic,
        sleep: Callable[[float], None] = _time.sleep,
    ) -> None:
        self.model = model
        self.port = port
        self.argv = command(model, port, max_model_len)
        self.env = {**os.environ, **(env or {})}
        self.startup_timeout = startup_timeout
        self.popen, self.healthy = popen, healthy
        self.monotonic, self.sleep = monotonic, sleep
        self.proc: Any = None
        self.startup_seconds: float | None = None

    @property
    def base_url(self) -> str:
        """The `/v1` base URL of the OpenAI-compatible API."""
        return f"http://127.0.0.1:{self.port}/v1"

    def __enter__(self) -> VllmServer:
        started = self.monotonic()
        self.proc = self.popen(self.argv, env=self.env)
        health = f"http://127.0.0.1:{self.port}/health"
        try:
            while not self.healthy(health):
                if self.proc.poll() is not None:
                    raise VllmStartError(f"vllm exited with code {self.proc.returncode}")
                if self.monotonic() - started > self.startup_timeout:
                    raise VllmStartError(f"no health answer within {self.startup_timeout:.0f}s")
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


def argv_flags(argv: Sequence[str]) -> list[str]:
    """The `--flags` of a command line (used by the workflow's help check)."""
    return [a for a in argv if a.startswith("--")]
