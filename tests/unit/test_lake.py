"""The Athena SQL gives the same rows as the site's DuckDB queries on the same ledger (T492)."""

import re
from pathlib import Path

import duckdb
from test_analytics import _rec

from arena.analytics.lake import export_lake
from arena.analytics.sql import QUERIES, TABLES, connect
from arena.lab.aws_retrain import LocalStore

ROOT = Path(__file__).resolve().parents[2]
ATHENA = ROOT / "analytics" / "athena"
TF = ROOT / "infra" / "aws" / "lake.tf"


def test_every_query_has_an_athena_file_with_the_same_rows(tmp_path: Path) -> None:
    con = connect(_rec(True))
    assert {p.stem for p in ATHENA.glob("*.sql")} == {q.slug for q in QUERIES}
    for q in QUERIES:
        sql = (ATHENA / f"{q.slug}.sql").read_text(encoding="utf-8")
        assert "GROUP BY ALL" not in sql and "ORDER BY ALL" not in sql  # not portable to Athena
        assert con.execute(sql).fetchall() == con.execute(q.sql).fetchall(), q.slug


def test_lake_layout_and_round_trip(tmp_path: Path) -> None:
    con = connect(_rec(True))
    keys = export_lake(con, LocalStore(tmp_path))
    assert keys == [f"lake/{t}/{t}.parquet" for t in sorted(TABLES)]
    back = duckdb.sql(f"SELECT count(*) FROM '{tmp_path / 'lake/forecasts/forecasts.parquet'}'")  # noqa: S608
    assert back.fetchone() == (2,)


def test_glue_columns_match_the_exported_tables() -> None:
    tf = TF.read_text(encoding="utf-8")
    types = {"VARCHAR": "string", "DATE": "date", "DOUBLE": "double", "INTEGER": "int"}
    types["TIMESTAMPTZ"] = "timestamp"
    for table, cols in TABLES.items():
        want = {c.split()[0]: types[c.split()[1]] for c in cols.split(", ")}
        block = tf[tf.index(f"    {table} = {{") :].split("\n    }")[0]
        got = dict(re.findall(r'^\s{6}([a-z_]+)\s+= "([a-z]+)"', block, re.M))
        assert got == want, table
