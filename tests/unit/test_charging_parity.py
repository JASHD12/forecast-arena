"""The browser scheduler (site_ts/charging.ts) equals the Python reference on fixed inputs."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest

from arena.decision.schedule_reference import (
    cheapest_block,
    cheapest_hours,
    earliest_hours,
    plan_cost,
)

ROOT = Path(__file__).resolve().parents[2]
JS = ROOT / "src" / "arena" / "site" / "static" / "charging.js"
needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="needs Node")


def _cases() -> list[list[float]]:
    rng = np.random.default_rng(7)
    out = [list(np.round(rng.normal(80, 40, 24), 2)) for _ in range(40)]
    out.append([50.0] * 24)  # all ties
    out.append([float(h % 5) for h in range(24)])  # many ties
    return out


@needs_node
def test_js_plans_and_costs_equal_python() -> None:
    cases = _cases()
    code = (
        f"const c=require({json.dumps(str(JS))});const cases={json.dumps(cases)};"
        "console.log(JSON.stringify(cases.map((p)=>({"
        "ev:c.cheapestHours(p,20,11,0,7),early:c.earliestHours(24,20,11,0,7),"
        "hp:c.cheapestBlock(p,3,2,8,17),cost:c.planCost(c.cheapestHours(p,20,11,0,7),p)}))))"
    )
    out = subprocess.run(["node", "-e", code], capture_output=True, text=True, check=True)
    for prices, got in zip(cases, json.loads(out.stdout), strict=True):
        ev = cheapest_hours(prices, 20, 11, 0, 7)
        assert got["ev"] == pytest.approx(ev, abs=1e-9)
        assert got["early"] == pytest.approx(earliest_hours(24, 20, 11, 0, 7), abs=1e-9)
        assert got["hp"] == pytest.approx(cheapest_block(prices, 3, 2, 8, 17), abs=1e-9)
        assert got["cost"] == pytest.approx(plan_cost(ev, prices), abs=1e-9)


def test_the_compiled_script_has_no_storage_and_only_fetches_its_own_data_file() -> None:
    text = JS.read_text(encoding="utf-8")
    for banned in ("localStorage", "sessionStorage", "indexedDB", "document.cookie", "sendBeacon",
                   "XMLHttpRequest", "WebSocket", "http://", "https://"):  # fmt: skip
        assert banned not in text, banned
    assert text.count("fetch(") == 1
