"""The ledger tables as a small Parquet data lake that Athena can query (T492).

Each table of `arena.analytics.sql.TABLES` is written as one Parquet file under
`lake/<table>/<table>.parquet`, so a Glue table can point at the folder. Everything is derived from
the ledger by code (I5). Only public, aggregate-free ledger content goes in: no visitor data exists.
"""

from __future__ import annotations

import tempfile
from pathlib import Path

import duckdb

from arena.analytics.sql import export_parquet
from arena.lab.aws_retrain import ObjectStore

PREFIX = "lake"


def export_lake(
    con: duckdb.DuckDBPyConnection, store: ObjectStore, prefix: str = PREFIX
) -> list[str]:
    """Write every table to `store` under `prefix/<table>/`; returns the object keys."""
    keys: list[str] = []
    with tempfile.TemporaryDirectory() as tmp:
        for fname in export_parquet(con, Path(tmp)):
            table = fname.removesuffix(".parquet")
            key = f"{prefix}/{table}/{fname}"
            store.put(key, (Path(tmp) / fname).read_bytes())
            keys.append(key)
    return sorted(keys)
