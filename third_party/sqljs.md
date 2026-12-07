# sql.js (self-hosted, T528)

- Package: `sql.js@1.17.0` (npm, published 2026-11-19, MIT licence: `third_party/licenses/sqljs.txt`), the files `dist/sql-wasm.js` and
  `dist/sql-wasm.wasm`, copied unchanged to `src/arena/site/static/`. Read from the registry on 2026-12-07.
- sha256: `sql-wasm.js` d6a9cc234ef1104c49d5c3756bc5c85e312213e9d072fdcdb4523089a51d0fcd,
  `sql-wasm.wasm` 6918fd54c1192011b85af0365a819411285bb5579b9ae6a7308778a1750a2765 (checked by `tests/unit/test_sql_explorer.py`).
- Why this and not DuckDB-WASM: the DuckDB build is over 30 MB, far above what the Pages site should ship; SQLite is enough for
  reading a few small public tables. Loaded only after a click, from this site, never from a third party.
