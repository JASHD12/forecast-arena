"""Time the data path on a real ledger checkout (T550; input to `docs/DESIGN.md`).

    python scripts/ledger_timing.py LEDGER_DIR

Measures, three times each (the median is kept): loading and scoring the ledger, verifying the hash
chain, the pre-registered read-out, and a full site build. Writes
`evals/results/ledger-timing-r1.json` with the ledger's size, so the design document can quote
measured numbers and label any extrapolation as one (I5). Read-only on the ledger.
"""

from __future__ import annotations

import json
import os
import statistics
import sys
import tempfile
import time
from collections.abc import Callable
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

OUT = ROOT / "evals" / "results" / "ledger-timing-r1.json"


def _median_s(fn: Callable[[], Any], repeats: int = 3) -> float:
    times = []
    for _ in range(repeats):
        t = time.perf_counter()
        fn()
        times.append(time.perf_counter() - t)
    return round(statistics.median(times), 2)


def main(argv: list[str]) -> int:
    from serve_load import hardware

    from arena.analytics.readout import readout
    from arena.clock import FixedClock
    from arena.ledger import Ledger
    from arena.ledger.verify import verify
    from arena.scoring.core import load
    from arena.site.build import build_site

    if not argv or not (Path(argv[0]) / "chain").exists():
        print(__doc__)
        return 2
    ledger = Ledger(Path(argv[0]))
    rec = load(ledger)
    files = ledger.list_files()
    size = sum((Path(argv[0]) / f).stat().st_size for f in files)
    days = len({q.batch_date for q in rec.questions.values()})
    start = date(2026, 11, 23)
    clock = FixedClock(datetime.now(UTC))

    def site() -> None:
        with tempfile.TemporaryDirectory() as tmp:
            build_site(
                ledger,
                Path(tmp) / "site",
                clock,
                ROOT / "site_content",
                evals_dir=ROOT / "evals",
                models_dir=ROOT / "docs" / "models",
            )

    res = {
        "experiment": "ledger-timing-r1",
        "label": "measurement",
        "run_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "hardware": hardware(),
        "omp_threads": os.environ.get("OMP_NUM_THREADS"),
        "ledger": {
            "files": len(files),
            "bytes": size,
            "batch_days": days,
            "questions": len(rec.questions),
            "forecasts": len(rec.forecasts),
            "skips": len(rec.skips),
        },
        "seconds": {
            "load_and_score": _median_s(lambda: load(ledger)),
            "verify_chain": _median_s(lambda: verify(ledger)),
            "readout_r1": _median_s(lambda: readout(rec.scored, start, "r1")),
            "site_build": _median_s(site, repeats=1),
        },
    }
    OUT.write_text(json.dumps(res, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(res["seconds"]), json.dumps(res["ledger"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
