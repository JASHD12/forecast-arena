"""Serverless llama.cpp (T495): one chat completion per invocation, on the pinned open model.

The image bakes the GGUF file in (`Dockerfile.llm_lambda`), so there is no download at run time.
The model is loaded once per execution environment; `load_s` is reported only on the invocation
that loaded it, which is how the benchmark sees a cold start. Input is the benchmark's own prompt
(public golden questions); nothing here takes visitor input and there is no public URL.
"""

from __future__ import annotations

import os
import time
from collections.abc import Callable
from typing import Any

MODEL_DIR = os.environ.get("MODEL_DIR", "/opt/gguf")
MAX_TOKENS_CAP = 512  # a request cannot ask for more than the answer contract needs
_state: dict[str, Any] = {}


def _load() -> tuple[Callable[..., dict[str, Any]], float | None]:
    """The backend, plus the seconds spent loading it on this call (None when already loaded)."""
    if "backend" in _state:
        return _state["backend"], None
    from pathlib import Path

    from arena.llm import local

    t0 = time.perf_counter()
    path = next(Path(MODEL_DIR).rglob(local.FILENAME))
    _state["backend"] = local.llama_backend(path)
    return _state["backend"], round(time.perf_counter() - t0, 3)


def lambda_handler(event: dict[str, Any], context: Any = None) -> dict[str, Any]:
    """`{system, user, max_tokens}` -> text, finish reason, token counts, load and run seconds."""
    backend, load_s = _load()
    messages = [
        {"role": "system", "content": str(event.get("system", ""))},
        {"role": "user", "content": str(event.get("user", ""))},
    ]
    max_tokens = min(int(event.get("max_tokens", 256)), MAX_TOKENS_CAP)
    t0 = time.perf_counter()
    out = backend(messages, max_tokens, lambda: False)
    gen_s = round(time.perf_counter() - t0, 3)
    choice = out["choices"][0]
    usage = out.get("usage") or {}
    return {
        "text": str(choice["message"]["content"] or ""),
        "finish_reason": str(choice.get("finish_reason") or ""),
        "prompt_tokens": int(usage.get("prompt_tokens", 0)),
        "completion_tokens": int(usage.get("completion_tokens", 0)),
        "load_s": load_s,
        "gen_s": gen_s,
    }
