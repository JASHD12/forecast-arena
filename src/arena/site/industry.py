"""The industry-mirror table: what published work does, and what this project did (T525).

Rows live in `site_content/industry_mirror.json`; each row cites its public source (read and
dated in docs/SOURCES.md) and takes its one number from a committed result file by code (I5). A
row whose result file or metric is missing is left out rather than shown without a number. The
table claims no affiliation with the authors or their employers.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[3]


def mirror_rows(root: Path = REPO_ROOT) -> list[dict[str, Any]]:
    """Rows with the number filled in; rows without a readable number are dropped."""
    src = root / "site_content" / "industry_mirror.json"
    if not src.is_file():
        return []
    out: list[dict[str, Any]] = []
    for row in json.loads(src.read_text(encoding="utf-8")):
        spec = row["result"]
        f = root / "evals" / "results" / spec["file"]
        try:
            v = json.loads(f.read_text(encoding="utf-8"))["metrics"][spec["metric"]][spec["field"]]
        except (OSError, KeyError, ValueError):
            continue
        shown = f"{v:,}" if isinstance(v, int) else str(v)
        out.append({**row, "number": spec["text"].format(v=shown), "result_file": spec["file"]})
    return out
