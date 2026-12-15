"""Load test of the ONNX prediction service (serve-load-r1, `lab/prereg/serve-load-r1.md`).

    python scripts/serve_load.py                 # full pre-registered run, writes the result
    python scripts/serve_load.py --quick         # 1-second cells, prints only (a smoke check)
    python scripts/serve_load.py --suffix runner # same run, writes serve-load-r1-runner.{json,md}

Trains the fixture LightGBM power model, exports it to ONNX, starts the API with uvicorn in its own
process, then drives it from client threads (standard library HTTP, one keep-alive connection per
thread). Writes `evals/results/serve-load-r1.json` and the card `docs/lab/serve-load-r1.md`.
Evaluation only (T549); nothing touches the ledger.
"""

from __future__ import annotations

import http.client
import json
import os
import platform
import socket
import subprocess
import sys
import tempfile
import threading
import time
from datetime import UTC, date, datetime
from datetime import time as dtime
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests" / "unit"))

RESULT = ROOT / "evals" / "results" / "serve-load-r1.json"
CARD = ROOT / "docs" / "lab" / "serve-load-r1.md"
CUT = date(2026, 10, 20)
DAY = date(2026, 10, 21)
CLIENTS = (1, 4, 16)
BATCH = 32
WARMUP_S, MEASURE_S = 2.0, 10.0


def requests_and_model(onnx_dir: Path) -> tuple[list[dict[str, Any]], str]:
    """Export the fixture model and build the request bodies (pre-registered set-up)."""
    from power_fixtures import fixture_domain

    from arena.forecasters.ml_power_global import train_global
    from arena.forecasters.onnx_power import export_model

    dom = fixture_domain()
    model = train_global(dom, CUT, folds=1)
    export_model(model, onnx_dir)
    asof = datetime.combine(DAY, dtime(5, 30), tzinfo=UTC)
    bodies = []
    for q in dom.generate_questions(DAY, asof):
        ctx = dom.context(q, asof)
        thr = float(q.params["reference_mean"]) if q.template == "up_vs_today" else q.threshold
        bodies.append(
            {
                "stat": q.params["stat"],
                "target_date": q.target_date.isoformat(),
                "daily": ctx["daily"],
                "threshold": thr,
                "comparator": q.comparator,
            }
        )
    return bodies, model.version


def in_process(onnx_dir: Path, bodies: list[dict[str, Any]], repeats: int = 20) -> dict[str, float]:
    """Model time without HTTP: milliseconds per prediction, one by one and in batches of BATCH."""
    from arena.forecasters.onnx_power import OnnxPowerModel

    model = OnnxPowerModel(onnx_dir)
    reqs = [{**b, "target_date": date.fromisoformat(b["target_date"])} for b in bodies]
    batch = [reqs[j % len(reqs)] for j in range(BATCH)]
    model.probabilities(batch)  # warm-up
    t = time.perf_counter()
    for _ in range(repeats):
        for r in batch:
            model.probability(
                r["stat"], r["daily"], r["target_date"], r["threshold"], r["comparator"]
            )
    one = (time.perf_counter() - t) / (repeats * BATCH)
    t = time.perf_counter()
    for _ in range(repeats):
        model.probabilities(batch)
    many = (time.perf_counter() - t) / (repeats * BATCH)
    return {"single_ms": round(one * 1000, 3), "batched_ms": round(many * 1000, 3)}


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _post(conn: http.client.HTTPConnection, path: str, payload: bytes) -> int:
    conn.request("POST", path, payload, {"Content-Type": "application/json"})
    resp = conn.getresponse()
    resp.read()
    return resp.status


def start_server(onnx_dir: Path, ledger_dir: Path, port: int) -> tuple[subprocess.Popen, float]:
    """Start uvicorn; return the process and its start time (perf_counter)."""
    code = (
        "import uvicorn; from arena.api.app import create_app; from arena.ledger import Ledger; "
        f"uvicorn.run(create_app(Ledger({str(ledger_dir)!r})), host='127.0.0.1', port={port}, "
        "log_level='warning', workers=1)"
    )
    env = {**os.environ, "ARENA_ONNX_DIR": str(onnx_dir), "PYTHONPATH": str(ROOT / "src")}
    t0 = time.perf_counter()
    proc = subprocess.Popen([sys.executable, "-c", code], env=env, cwd=ROOT)
    return proc, t0


def cold_start(port: int, body: bytes, t0: float, timeout: float = 120.0) -> float:
    """Seconds from process start to the first successful prediction (includes model load)."""
    while time.perf_counter() - t0 < timeout:
        try:
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=30)
            if _post(conn, "/predict/power", body) == 200:
                conn.close()
                return time.perf_counter() - t0
        except OSError:
            time.sleep(0.05)
    raise SystemExit("server did not answer in time")


def run_cell(
    port: int, path: str, payloads: list[bytes], clients: int, warmup: float, measure: float
) -> dict[str, Any]:
    """Drive the server from `clients` threads; latencies only from the measured window."""
    lat: list[list[float]] = [[] for _ in range(clients)]
    errors = [0] * clients
    start = time.perf_counter()
    t_on, t_off = start + warmup, start + warmup + measure

    def worker(k: int) -> None:
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=60)
        i = k
        while True:
            now = time.perf_counter()
            if now >= t_off:
                break
            body = payloads[i % len(payloads)]
            i += clients
            t = time.perf_counter()
            try:
                ok = _post(conn, path, body) == 200
            except (OSError, http.client.HTTPException):
                ok = False
                conn.close()
                conn = http.client.HTTPConnection("127.0.0.1", port, timeout=60)
            done = time.perf_counter()
            if t >= t_on and done <= t_off:
                lat[k].append(done - t)
                errors[k] += 0 if ok else 1
        conn.close()

    threads = [threading.Thread(target=worker, args=(k,)) for k in range(clients)]
    for th in threads:
        th.start()
    for th in threads:
        th.join()
    ms = np.asarray([x for row in lat for x in row]) * 1000
    calls = len(ms)
    return {
        "clients": clients,
        "calls": calls,
        "errors": sum(errors),
        "p50_ms": round(float(np.percentile(ms, 50)), 2) if calls else None,
        "p95_ms": round(float(np.percentile(ms, 95)), 2) if calls else None,
        "p99_ms": round(float(np.percentile(ms, 99)), 2) if calls else None,
        "calls_per_s": round(calls / measure, 1),
    }


def rss_mb(pid: int) -> float | None:
    """Resident memory of a process from /proc (Linux), in MB."""
    try:
        for line in Path(f"/proc/{pid}/status").read_text().splitlines():
            if line.startswith("VmRSS:"):
                return round(int(line.split()[1]) / 1024, 1)
    except OSError:
        return None
    return None


def hardware() -> dict[str, Any]:
    cpu = "unknown"
    try:
        for line in Path("/proc/cpuinfo").read_text().splitlines():
            if line.startswith("model name"):
                cpu = line.split(":", 1)[1].strip()
                break
    except OSError:
        pass
    run = os.environ.get("GITHUB_RUN_ID")
    return {
        "where": f"GitHub Actions run {run}" if run else "container (not a GitHub runner)",
        "cpu": cpu,
        "cores": os.cpu_count(),
        "python": platform.python_version(),
        "os": platform.platform(),
    }


def verdicts(cells: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """The three pre-registered hypotheses, decided from the cells."""
    by = {(c["mode"], c["clients"]): c for c in cells}
    p95 = by[("single", 1)]["p95_ms"]
    ratio = by[("batch", 4)]["predictions_per_s"] / by[("single", 4)]["predictions_per_s"]
    errs = sum(c["errors"] for c in cells)
    return {
        "H-S1": {"rule": "single, 1 client: p95 < 50 ms", "value": p95, "met": p95 < 50},
        "H-S2": {
            "rule": "4 clients: batch predictions/s >= 5 x single",
            "value": round(ratio, 1),
            "met": ratio >= 5,
        },
        "H-S3": {"rule": "zero errors in every cell", "value": errs, "met": errs == 0},
    }


def card(res: dict[str, Any]) -> str:
    """The lab card, every number from the result (I5)."""
    rows = "\n".join(
        f"| {c['mode']} | {c['clients']} | {c['p50_ms']} | {c['p95_ms']} | {c['p99_ms']} | "
        f"{c['calls_per_s']} | {c['predictions_per_s']} | {c['errors']} |"
        for c in res["cells"]
    )
    verdict = "\n".join(
        f"- **{k}** ({v['rule']}): {v['value']}, **{'met' if v['met'] else 'not met'}**."
        for k, v in res["hypotheses"].items()
    )
    hw = res["hardware"]
    m = res["model_ms_per_prediction"]
    by = {(c["mode"], c["clients"]): c for c in res["cells"]}
    reading = ""
    if by[("single", 4)]["predictions_per_s"] < by[("single", 1)]["predictions_per_s"]:
        reading = (
            "## Reading (an explanation, not tested here)\n\n"
            "Throughput falls when clients are added. The server is one Python process with one "
            "worker, so concurrent calls queue for one interpreter while the client threads use "
            "the same cores. More worker processes, or a server outside Python, is the next "
            "thing to measure; it is not claimed here.\n\n"
        )
    return f"""# Serving the ONNX model under load (serve-load-r1)

*Evaluation, not the live record. Pre-registered in `lab/prereg/serve-load-r1.md`; generated by
`scripts/serve_load.py` on {res["run_at"][:10]}. Where: {hw["where"]}, {hw["cpu"]},
{hw["cores"]} cores.*

`POST /predict/power` answers one electricity question with the exported LightGBM quantile model
(ONNX Runtime, one intra-op thread, one uvicorn worker). `POST /predict/power/batch` answers up to
256 at once: each of the quantile models runs once over the stacked rows instead of once per
question. Batch mode below sends {res["batch_size"]} questions per call.

| Mode | Clients | p50 ms | p95 ms | p99 ms | Calls/s | Predictions/s | Errors |
|---|---|---|---|---|---|---|---|
{rows}

Cold start (process start to the first prediction, including loading the model):
**{res["cold_start_s"]} s**. Server memory after the run: **{res["server_rss_mb"]} MB**.

## Pre-registered hypotheses

{verdict}

## Where the time goes

Inside the process, without HTTP, the model takes {m["single_ms"]} ms per prediction one by one and
{m["batched_ms"]} ms per prediction in batches of {res["batch_size"]}. The rest of a call's latency
is the web framework, request validation and HTTP.

{reading}## Limits

The client shares the machine's cores with the server, so the 16-client cells are a lower bound.
One run on one machine; numbers from another machine are not comparable with these.
"""


def main(argv: list[str]) -> int:
    quick = "--quick" in argv
    warmup, measure = (0.5, 1.0) if quick else (WARMUP_S, MEASURE_S)
    with tempfile.TemporaryDirectory() as tmp:
        onnx_dir, ledger_dir = Path(tmp) / "onnx", Path(tmp) / "ledger"
        bodies, version = requests_and_model(onnx_dir)
        singles = [json.dumps(b).encode() for b in bodies]
        batches = [
            json.dumps({"items": [bodies[(i + j) % len(bodies)] for j in range(BATCH)]}).encode()
            for i in range(len(bodies))
        ]
        model_ms = in_process(onnx_dir, bodies)
        port = _free_port()
        proc, t0 = start_server(onnx_dir, ledger_dir, port)
        try:
            cold = cold_start(port, singles[0], t0)
            cells = []
            for mode, path, payloads, per_call in (
                ("single", "/predict/power", singles, 1),
                ("batch", "/predict/power/batch", batches, BATCH),
            ):
                for clients in CLIENTS:
                    c = run_cell(port, path, payloads, clients, warmup, measure)
                    c = {"mode": mode, **c, "predictions_per_s": round(c["calls_per_s"] * per_call)}
                    cells.append(c)
                    print(json.dumps(c))
            rss = rss_mb(proc.pid)
        finally:
            proc.terminate()
            proc.wait(timeout=30)
    res = {
        "experiment": "serve-load-r1",
        "label": "evaluation",
        "run_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "model_version": version,
        "questions": len(bodies),
        "batch_size": BATCH,
        "warmup_s": warmup,
        "measure_s": measure,
        "cold_start_s": round(cold, 2),
        "model_ms_per_prediction": model_ms,
        "server_rss_mb": rss,
        "hardware": hardware(),
        "cells": cells,
        "hypotheses": verdicts(cells),
    }
    if quick:
        print(json.dumps(res["hypotheses"], indent=1))
        return 0
    result, card_path = RESULT, CARD
    if "--suffix" in argv:  # another machine's run never overwrites the committed one
        tag = argv[argv.index("--suffix") + 1]
        result = RESULT.with_name(f"serve-load-r1-{tag}.json")
        card_path = CARD.with_name(f"serve-load-r1-{tag}.md")
    result.write_text(json.dumps(res, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    card_path.write_text(card(res), encoding="utf-8")
    print(f"wrote {result.relative_to(ROOT)} and {card_path.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
