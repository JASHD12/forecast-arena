"""The outside half of `hf-space-r1` (T563; `lab/prereg/hf-space-r1.md`).

`sql` times the Space's `run_sql` tool from outside, signed out (needs `gradio_client`, which the
Space pins; run it with that venv). `finalize` builds `evals/results/hf-space-r1.json` offline from
the raw file the Space produced, the SQL timings and the recorded scores of `lab-qlora-r1`, checked
against their SHA-256 pin in `hub/manifest.json`.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
import shutil
import sys
import tempfile
import time
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from arena.hub.bench import (  # noqa: E402
    SQL_CALLS,
    SQL_QUERY,
    bench_rows,
    finalize,
    to_lab_result,
)
from arena.hub.replay import load_rows, load_scores  # noqa: E402
from arena.lab.results import card_markdown  # noqa: E402

RESULTS = ROOT / "evals" / "results"
SPACE_URL = "https://jash700-forecast-arena.hf.space/"
SCORES_PATH = "eval/scores_qlora_1_5b.jsonl"


def time_sql(
    call: Callable[[str], Any],
    calls: int = SQL_CALLS,
    clock: Callable[[], float] = time.perf_counter,
) -> list[float]:
    """Wall time of `calls` sequential `run_sql` calls; a failed call stops the run (no guess)."""
    out = []
    for _ in range(calls):
        t0 = clock()
        call(SQL_QUERY)
        out.append(round(clock() - t0, 4))
    return out


def frozen_ids(root: Path = ROOT) -> list[str]:
    """The pre-registered rows, from the committed test splits."""
    tmp = Path(tempfile.mkdtemp())
    (tmp / "data").mkdir()
    for split in ("test_oct", "test_nov"):
        shutil.copy(root / "lab" / "data" / "forecast-sft" / f"{split}.jsonl.gz", tmp / "data")
    return [r.id for r in bench_rows(load_rows(tmp))]


def pinned_scores(root: Path = ROOT, path: Path | None = None) -> list[dict[str, Any]]:
    """The recorded scores, downloaded from the adapter repository unless given, checked against
    the manifest pin."""
    manifest = json.loads((root / "hub" / "manifest.json").read_text(encoding="utf-8"))
    adapter = next(e for e in manifest["repos"] if e["card"] == "adapter")
    pin = next(f["sha256"] for f in adapter["files"] if f["path"] == SCORES_PATH)
    if path is None:
        from huggingface_hub import hf_hub_download

        ns = os.environ.get("ARENA_HF_NAMESPACE") or "Jash700"
        path = Path(hf_hub_download(f"{ns}/{adapter['name']}", SCORES_PATH))
    data = path.read_bytes()
    if path.suffix == ".gz":
        data = gzip.decompress(data)
    if hashlib.sha256(data).hexdigest() != pin:
        raise SystemExit(f"{path}: SHA-256 differs from the manifest pin")
    return load_scores(path)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("sql", help="time run_sql from outside, signed out")
    s.add_argument("--url", default=SPACE_URL)
    s.add_argument("--where", required=True, help="where this ran, e.g. 'GitHub runner'")
    s.add_argument("--out", type=Path, default=RESULTS / "hf-space-r1.sql.json")
    f = sub.add_parser("finalize", help="build the result offline")
    f.add_argument("--raw", type=Path, default=RESULTS / "hf-space-r1.raw.json")
    f.add_argument("--sql", type=Path, default=RESULTS / "hf-space-r1.sql.json")
    f.add_argument("--scores", type=Path, default=None, help="local copy of the recorded scores")
    f.add_argument("--out", type=Path, default=RESULTS / "hf-space-r1.json")
    a = p.parse_args()
    if a.cmd == "sql":
        from gradio_client import Client

        client = Client(a.url, verbose=False)
        started = datetime.now(UTC).isoformat(timespec="seconds")
        secs = time_sql(lambda q: client.predict(q, api_name="/run_sql"))
        record = {
            "url": a.url,
            "query": SQL_QUERY,
            "calls": len(secs),
            "where": a.where,
            "signed_in": False,
            "started_at": started,
            "seconds": secs,
        }
        a.out.write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8")
        print(json.dumps({k: record[k] for k in ("calls", "seconds")}))
        return
    raw = json.loads(a.raw.read_text(encoding="utf-8"))
    sql = json.loads(a.sql.read_text(encoding="utf-8"))
    result = finalize(raw, sql, pinned_scores(path=a.scores), frozen_ids())
    a.out.write_text(json.dumps(result, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    prereg = hashlib.sha256((ROOT / result["prereg"]).read_bytes()).hexdigest()
    lab = to_lab_result(result, prereg)
    (RESULTS / f"lab-{lab.experiment}.json").write_text(
        lab.model_dump_json(indent=1) + "\n", encoding="utf-8"
    )
    (ROOT / str(lab.card)).write_text(card_markdown(lab), encoding="utf-8")
    print(result["parity_verdict"])


if __name__ == "__main__":
    main()
