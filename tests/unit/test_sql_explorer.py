"""T528: the SQL explorer on the data page: vendored engine, SQLite export, read-only guard."""

from __future__ import annotations

import hashlib
import json
import shutil
import sqlite3
import subprocess
from pathlib import Path

import pytest
from test_analytics import _rec

from arena.analytics.sql import TABLES, connect, export_sqlite

ROOT = Path(__file__).resolve().parents[2]
STATIC = ROOT / "src/arena/site/static"
needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="needs Node")
SHA = {
    "sql-wasm.js": "d6a9cc234ef1104c49d5c3756bc5c85e312213e9d072fdcdb4523089a51d0fcd",
    "sql-wasm.wasm": "6918fd54c1192011b85af0365a819411285bb5579b9ae6a7308778a1750a2765",
}


def test_vendored_engine_files_match_the_recorded_hashes_and_have_a_licence() -> None:
    for name, digest in SHA.items():
        assert hashlib.sha256((STATIC / name).read_bytes()).hexdigest() == digest
        assert digest in (ROOT / "third_party/sqljs.md").read_text(encoding="utf-8")
    assert "MIT" in (ROOT / "third_party/licenses/sqljs.txt").read_text(encoding="utf-8")


def test_sqlite_export_has_every_table_and_the_rows(tmp_path: Path) -> None:
    size = export_sqlite(connect(_rec(True)), tmp_path / "d" / "record.sqlite")
    assert size == (tmp_path / "d" / "record.sqlite").stat().st_size < 5_000_000
    db = sqlite3.connect(tmp_path / "d" / "record.sqlite")
    for name in TABLES:
        assert db.execute(f"SELECT count(*) FROM {name}").fetchone() is not None  # noqa: S608
    assert db.execute("SELECT count(*) FROM forecasts").fetchone() == (2,)
    assert db.execute("SELECT typeof(probability) FROM forecasts LIMIT 1").fetchone() == ("real",)


def test_the_explorer_script_never_writes_or_talks_to_the_network() -> None:
    src = (ROOT / "site_ts/explore.ts").read_text(encoding="utf-8")
    assert "localStorage" not in src and "sessionStorage" not in src and "indexedDB" not in src
    assert "sendBeacon" not in src and "XMLHttpRequest" not in src and "WebSocket" not in src
    assert src.count("fetch(") == 1 and "attr('data-db')" in src  # one same-origin file
    assert "src/arena/site/static/explore.js" in src


@needs_node
def test_the_select_only_guard_accepts_reads_and_refuses_everything_else() -> None:
    cases = {
        "SELECT 1": True,
        "select * from forecasts limit 5;": True,
        "WITH a AS (SELECT 1) SELECT * FROM a": True,
        "": False,
        "DROP TABLE forecasts": False,
        "SELECT 1; DROP TABLE forecasts": False,
        "INSERT INTO forecasts VALUES (1)": False,
        "SELECT * FROM forecasts; SELECT 2": False,
        "PRAGMA table_info(forecasts)": False,
        "ATTACH DATABASE 'x' AS y": False,
        "WITH a AS (SELECT 1) DELETE FROM forecasts": False,
        "SELECT load_extension('x')": False,
        "S" * 2001: False,
    }
    code = (
        f"const g=require('{STATIC / 'explore.js'}').guard;"
        f"console.log(JSON.stringify({json.dumps(list(cases))}.map(s=>g(s)===null)))"
    )
    out = subprocess.run(["node", "-e", code], capture_output=True, text=True, check=True)
    assert json.loads(out.stdout) == list(cases.values())


def test_the_data_page_template_has_the_section_and_a_wasm_only_csp() -> None:
    html = (ROOT / "src/arena/site/templates/data.html").read_text(encoding="utf-8")
    assert "'wasm-unsafe-eval'" in html and "connect-src 'self'" in html
    assert "https://" not in html.split("{% block content %}")[0]  # nothing third-party
    assert 'id="sql-load"' in html and 'id="sql-run"' in html


def test_sqlite_export_needs_no_pytz_and_writes_timestamps_as_text(tmp_path: Path) -> None:
    """CI images have no pytz: DuckDB imports it when timestamps are fetched as datetimes.

    Runs in a subprocess whose `pytz` import raises, so it holds wherever pytz is installed."""
    import sys

    shim = tmp_path / "shim"
    shim.mkdir()
    (shim / "pytz.py").write_text("raise ImportError('no pytz here')\n", encoding="utf-8")
    code = (
        "import sys; sys.path.insert(0, 'tests/unit'); sys.path.insert(0, 'tests')\n"
        "from test_analytics import _rec\n"
        "from arena.analytics.sql import connect, export_sqlite\n"
        "from pathlib import Path\n"
        f"export_sqlite(connect(_rec(True)), Path(r'{tmp_path}') / 'r.sqlite')\n"
    )
    env = {**__import__("os").environ, "PYTHONPATH": f"{shim}:{ROOT / 'src'}"}
    out = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, cwd=ROOT, env=env
    )
    assert out.returncode == 0, out.stderr[-600:]
    db = sqlite3.connect(tmp_path / "r.sqlite")
    created = db.execute("SELECT created_at FROM forecasts LIMIT 1").fetchone()[0]
    assert isinstance(created, str) and created.startswith("20") and ":" in created
