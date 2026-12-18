"""T092: `human_panel` is wired behind the `panel` flag and never invents a forecast (I6)."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pytest
from factories import B, question

from arena.config import Settings
from arena.ledger import Ledger
from arena.llm.client import FakeLLM
from arena.models import Forecast, Skip
from arena.ops import wiring
from arena.ops.wiring import build_forecasters

CSV = (Path(__file__).parents[1] / "fixtures" / "panel" / "submissions.csv").read_text()
ASOF = datetime(2026, 11, 12, 9, 29, tzinfo=UTC)
URL = "https://example.org/panel.csv"


def _panel(tmp_path: Path, env: dict[str, str]):
    out, _ = build_forecasters(Ledger(tmp_path), [], Settings.from_env(env), B, llm=FakeLLM(["x"]))
    return {f.forecaster_id: f for f in out}.get("human_panel"), [f.forecaster_id for f in out]


class _Http:
    """Stands in for HttpClient: returns a body or raises."""

    body: bytes | Exception = b""

    def __init__(self, *_: object) -> None: ...

    def get(self, url: str):
        assert url == URL
        if isinstance(self.body, Exception):
            raise self.body
        return type("R", (), {"body": self.body})()


def test_off_by_default(tmp_path: Path) -> None:
    panel, ids = _panel(tmp_path, {})
    assert panel is None and "human_panel" not in ids


def test_on_without_a_url_is_a_recorded_skip(tmp_path: Path) -> None:
    panel, _ = _panel(tmp_path, {"ARENA_PANEL": "1"})
    out = panel.forecast(question(), {}, ASOF)
    assert isinstance(out, Skip) and out.reason_code == "model_missing"
    assert out.detail == "no panel CSV configured"


def test_on_with_a_sheet_gives_the_median(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _Http.body = CSV.encode()
    monkeypatch.setattr(wiring, "HttpClient", _Http)
    panel, _ = _panel(tmp_path, {"ARENA_PANEL": "1", "ARENA_PANEL_CSV_URL": URL})
    out = panel.forecast(question(), {}, ASOF)
    assert isinstance(out, Forecast) and out.probability == 0.55


def test_an_unreadable_sheet_is_a_skip_not_a_guess(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for body in (OSError("down"), b"a,b\n1,2\n"):  # fetch error, wrong header
        _Http.body = body
        monkeypatch.setattr(wiring, "HttpClient", _Http)
        panel, _ = _panel(tmp_path, {"ARENA_PANEL": "1", "ARENA_PANEL_CSV_URL": URL})
        out = panel.forecast(question(), {}, ASOF)
        assert isinstance(out, Skip) and out.reason_code == "model_missing"
        assert out.detail.startswith("panel CSV not readable:")
