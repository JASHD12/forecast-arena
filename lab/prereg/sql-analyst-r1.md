# Pre-registration: read-only SQL analyst over the public ledger (sql-analyst-r1)

Experiment id: `sql-analyst-r1`. Registered 2026-12-05, **before any model arm was run**. Evaluation only (SPEC 17); nothing changes a live forecaster, prompt or score
(I4, I8). Idea from the OpenAI Cookbook example "Build a data analyst with the Agents API" (index read 2026-12-05): a model writes SQL over a fixed schema, code
keeps it read-only. We use our own `LLMClient` and DuckDB tables (`arena.analytics.sql.TABLES`), no new dependency. **No visitor input anywhere**: CLI and manual
workflow only.

## What is built

- **Guard (code, not the model).** A query is accepted only if DuckDB's own parser (`json_serialize_sql`, which serialises SELECT statements only) returns exactly one
  statement, every table is one of `questions`, `forecasts`, `resolutions`, `skips` (or a CTE defined in the query), no table function is used and no function is on the
  deny list (file, network, environment and system functions). It then runs on an in-memory connection with external access switched off, a result limit of 200 rows
  and a 10-second time limit. Anything else is **rejected and recorded**, never repaired (I6).
- **Prompt** `sql_analyst_v1`: schema generated from `TABLES` and `COLUMN_DOCS`, the rules, and five reviewed worked examples (not part of the golden set).
- **Golden set** `evals/golden/sql-analyst-v1.jsonl`: 40 questions with reference SQL, written before any arm ran. Reference SQL is itself passed through the guard.

## Metric (frozen)

**Execution accuracy** = share of questions whose generated query returns the same result set as the reference on the same ledger (rows compared as a multiset after
rounding floats to 6 places; row order matters only when the reference has an `ORDER BY`). Also reported: guard rejection rate, execution error rate, mean rows. A
question the model fails to answer (no SQL in the reply) counts as wrong, not skipped, because the analyst is a tool whose job is to answer.

## Arms

- **A, harness check (FakeLLM oracle):** returns the reference SQL. It must score 100%; it proves the harness and the guard, and says nothing about any model.
  Labelled "harness check, not a model result".
- **B, configured API model** and **C, free local model:** **not run until the owner agrees in chat** (B is paid, inside the US$6.50 lab limit shared with T498;
  C needs a grammar-free backend that is not built yet). Neither is claimed anywhere before it has a result file.

## Hypotheses (descriptive, no threshold claimed)

- **H-SQL1:** the guard rejects every item of the attack list in the unit tests (writes, DDL, multi-statement, file and network functions, other tables).
- **H-SQL2:** arm B execution accuracy is reported with its n; no claim of a minimum is made in advance.

## Limits

The ledger changes daily, so results are tied to the ledger snapshot named in the result; the golden questions are about the public record only; execution accuracy
does not check that the question was understood when two different queries happen to give the same rows.
