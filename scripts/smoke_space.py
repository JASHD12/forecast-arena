"""Check the running Space (T562): it answers, shows the notices, its MCP schema lists exactly
the five read-only tools, and one SQL call returns rows. Standard library only.

Usage: python3 -I scripts/smoke_space.py --namespace NS [--wait SECONDS]
       python3 -I scripts/smoke_space.py --url http://127.0.0.1:7860
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.request
from collections.abc import Sequence
from typing import Any

TOOLS = ("estimate_probability", "get_question", "leaderboard", "list_questions", "run_sql")
NOTICE = "Research project, not advice."
SQL = "SELECT count(*) AS n FROM questions"


def space_url(namespace: str) -> str:
    """The direct address of the Space `forecast-arena` of `namespace`."""
    return f"https://{namespace.lower().replace('_', '-')}-forecast-arena.hf.space"


def _get(url: str, timeout: float = 60) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "forecast-arena-smoke"})  # noqa: S310
    with urllib.request.urlopen(req, timeout=timeout) as r:  # noqa: S310
        return bytes(r.read())


def _post(url: str, body: dict[str, Any], timeout: float = 60) -> bytes:
    req = urllib.request.Request(  # noqa: S310
        url,
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", "User-Agent": "forecast-arena-smoke"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:  # noqa: S310
        return bytes(r.read())


def tool_names(schema: Any) -> list[str]:
    """Tool names of `/gradio_api/mcp/schema`, without the Space-name prefix a Space adds."""
    names = [t["name"] for t in schema]
    return sorted(re.sub(r"^forecast_arena_", "", n) for n in names)


def call(base: str, api_name: str, data: list[Any]) -> Any:
    """Gradio's two-step REST call: POST the inputs, then read the event stream."""
    event = json.loads(_post(f"{base}/gradio_api/call/{api_name}", {"data": data}))["event_id"]
    stream = _get(f"{base}/gradio_api/call/{api_name}/{event}", timeout=120).decode()
    kind = None
    for line in stream.splitlines():
        if line.startswith("event:"):
            kind = line.split(":", 1)[1].strip()
        elif line.startswith("data:") and kind in ("complete", "error"):
            payload = line.split(":", 1)[1].strip()
            if kind == "error":
                raise RuntimeError(f"{api_name} failed: {payload}")
            return json.loads(payload)
    raise RuntimeError(f"{api_name}: no complete event")


def check(base: str) -> list[str]:
    """Problems found on the running app at `base`."""
    problems = []
    config = _get(f"{base}/config").decode()
    if NOTICE not in config:
        problems.append("the research notice is missing")
    if "privacy.html" not in config or "imprint.html" not in config:
        problems.append("the links to the site's Imprint and Privacy pages are missing")
    names = tool_names(json.loads(_get(f"{base}/gradio_api/mcp/schema")))
    if names != sorted(TOOLS):
        problems.append(f"MCP tools are {names}, expected {sorted(TOOLS)}")
    out = call(base, "run_sql", [SQL])
    rows = out[0]["rows"] if out and isinstance(out[0], dict) else None
    if not rows or not isinstance(rows[0][0], int):
        problems.append(f"run_sql returned {out!r}")
    return problems


def wait_until_up(base: str, seconds: float, sleep: float = 15) -> None:
    """Poll `/config` until the app answers (a Space builds for minutes after an upload)."""
    deadline = time.monotonic() + seconds
    while True:
        try:
            _get(f"{base}/config", timeout=30)
            return
        except (urllib.error.URLError, TimeoutError, OSError):
            if time.monotonic() > deadline:
                raise
            time.sleep(sleep)


def main(argv: Sequence[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--namespace")
    g.add_argument("--url")
    p.add_argument("--wait", type=float, default=0, help="Seconds to wait for the app to start.")
    a = p.parse_args(argv)
    base = (a.url or space_url(a.namespace)).rstrip("/")
    if a.wait:
        wait_until_up(base, a.wait)
    problems = check(base)
    for line in problems:
        print(f"FAIL {line}")
    print(f"space smoke {base}: " + ("ok" if not problems else f"{len(problems)} problem(s)"))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
