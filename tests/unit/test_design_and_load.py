"""T549, T550: the load-test card and the design document quote only measured numbers (I5)."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RES = ROOT / "evals" / "results"
sys.path.insert(0, str(ROOT / "scripts"))


def _numbers(text: str) -> set[str]:
    text = re.sub(r"`[^`]*`|\([^)]*\.(?:md|json|py)\)", "", text)
    return set(re.findall(r"(?<![\w.:-])\d+(?:\.\d+)?(?![\w-])", text))


def test_load_card_is_rendered_from_its_result_and_hypotheses_follow_the_rules() -> None:
    import serve_load as sl

    res = json.loads((RES / "serve-load-r1.json").read_text())
    assert (ROOT / "docs" / "lab" / "serve-load-r1.md").read_text() == sl.card(res)
    assert sl.verdicts(res["cells"]) == res["hypotheses"]
    assert res["warmup_s"] == sl.WARMUP_S and res["measure_s"] == sl.MEASURE_S  # the full run
    assert {(c["mode"], c["clients"]) for c in res["cells"]} == {
        (m, k) for m in ("single", "batch") for k in sl.CLIENTS
    }


def test_design_document_numbers_come_from_the_measurements() -> None:
    text = (ROOT / "docs" / "DESIGN.md").read_text()
    sources = (
        (RES / "ledger-timing-r1.json").read_text()
        + (RES / "serve-load-r1.json").read_text()
        + (ROOT / "docs" / "project" / "TASKS.md").read_text()
    )
    allowed = {"100", "09", "30", "256", "20", "2026", "12", "05", "04", "32", "1", "2", "3", "4"}
    allowed |= {str(n) for n in range(1, 10)}
    stray = sorted(n for n in _numbers(text) if n not in sources and n not in allowed)
    assert not stray, f"numbers typed into DESIGN.md: {stray}"
