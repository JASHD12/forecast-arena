# ruff: noqa: E501
"""Read-only SQL analyst over the public ledger (T503, pre-registration `lab/prereg/sql-analyst-r1.md`).

A model writes DuckDB SQL; code keeps it read-only. The guard uses DuckDB's own parser (`json_serialize_sql` only
serialises SELECT statements), so the safety does not depend on string matching alone: exactly one statement, only
the four ledger tables (or CTEs of the query), no table function, no function on the deny list. A rejected query is
recorded, never repaired (I6). Evaluation only (I4); no visitor input, CLI and manual workflow only.
"""

from __future__ import annotations

import hashlib
import json
import re
import threading
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

import duckdb

from arena.analytics.sql import COLUMN_DOCS, TABLES
from arena.lab.results import LabResult
from arena.llm import prompts
from arena.llm.budget import BudgetExhausted
from arena.llm.client import FakeLLM, LLMClient, LLMError, UserText

EXPERIMENT = "sql-analyst-r1"
ALLOWED_TABLES = frozenset(TABLES)
MAX_ROWS = 200
SECONDS = 10.0
#: Functions that read files, the network or the environment, or change settings.
DENY_FUNCTION = re.compile(
    r"^(read_|write_|glob|getenv|current_setting|set_|duckdb_|pragma|query|load|install|http|parquet_|sniff|copy|export|import|system|shell|which_secret|list_files|read|getvariable|checkpoint|force_)",
    re.IGNORECASE,
)
_FENCE = re.compile(r"```(?:sql)?\s*(.*?)```", re.DOTALL | re.IGNORECASE)
EXAMPLES: tuple[tuple[str, str], ...] = (
    (
        "What is the highest threshold among all questions?",
        "SELECT MAX(threshold) AS max_threshold FROM questions",
    ),
    (
        "What is the median probability of each forecaster?",
        "SELECT forecaster_id, MEDIAN(probability) AS median_p FROM forecasts GROUP BY forecaster_id ORDER BY forecaster_id",
    ),
    (
        "How many skips happened for each forecaster and reason?",
        "SELECT forecaster_id, reason_code, COUNT(*) AS n FROM skips GROUP BY forecaster_id, reason_code ORDER BY forecaster_id, reason_code",
    ),
    (
        "Which forecaster has the highest mean Brier score on resolved questions?",
        "SELECT f.forecaster_id FROM forecasts f JOIN resolutions r USING (question_id) GROUP BY f.forecaster_id ORDER BY AVG(POWER(f.probability - r.outcome, 2)) DESC, f.forecaster_id LIMIT 1",
    ),
    (
        "How many questions were asked on 2026-11-01?",
        "SELECT COUNT(*) FROM questions WHERE batch_date = DATE '2026-11-01'",
    ),
)


class Rejected(ValueError):
    """The query is not allowed to run (the message says why)."""


@dataclass(frozen=True)
class Checked:
    """A query that passed the guard."""

    sql: str
    ordered: bool  # the outermost query has an ORDER BY: row order matters


def _walk(
    node: Any, tables: list[str], funcs: list[str], table_funcs: list[str], ctes: set[str]
) -> None:
    if isinstance(node, dict):
        kind = node.get("type")
        if kind == "BASE_TABLE":
            for key in ("catalog_name", "schema_name"):
                v = node.get(key) or ""
                if v and not (key == "schema_name" and v == "main"):
                    raise Rejected(f"{key[:-5]} '{v}' is not allowed")
            tables.append(str(node.get("table_name", "")))
        elif kind == "TABLE_FUNCTION":
            table_funcs.append(str((node.get("function") or {}).get("function_name", "?")))
        if node.get("class") == "FUNCTION":
            funcs.append(str(node.get("function_name", "")))
        cmap = (node.get("cte_map") or {}).get("map")
        if isinstance(cmap, list):
            ctes.update(str(e.get("key", "")) for e in cmap if isinstance(e, dict))
        for v in node.values():
            _walk(v, tables, funcs, table_funcs, ctes)
    elif isinstance(node, list):
        for v in node:
            _walk(v, tables, funcs, table_funcs, ctes)


def check(con: duckdb.DuckDBPyConnection, sql: str) -> Checked:
    """Raise `Rejected` unless `sql` is one SELECT over the ledger tables with no table function or denied function."""
    text = sql.strip().rstrip(";").strip()
    if not text:
        raise Rejected("empty query")
    try:
        raw = con.execute("SELECT json_serialize_sql(?)", [text]).fetchone()
        tree = json.loads(raw[0]) if raw else {}
    except duckdb.Error as e:
        raise Rejected(f"does not parse: {str(e).splitlines()[0][:100]}") from e
    if tree.get("error"):
        raise Rejected(str(tree.get("error_message", "not a SELECT statement")))
    statements = tree.get("statements", [])
    if len(statements) != 1:
        raise Rejected(f"{len(statements)} statements; exactly one SELECT is allowed")
    tables: list[str] = []
    funcs: list[str] = []
    table_funcs: list[str] = []
    ctes: set[str] = set()
    _walk(statements[0], tables, funcs, table_funcs, ctes)
    if table_funcs:
        raise Rejected(f"table function '{table_funcs[0]}' is not allowed")
    for t in tables:
        if t not in ALLOWED_TABLES and t not in ctes:
            raise Rejected(
                f"table '{t}' is not allowed (allowed: {', '.join(sorted(ALLOWED_TABLES))})"
            )
    for f in funcs:
        if DENY_FUNCTION.match(f):
            raise Rejected(f"function '{f}' is not allowed")
    mods = (statements[0].get("node") or {}).get("modifiers") or []
    ordered = any(isinstance(m, dict) and m.get("type") == "ORDER_MODIFIER" for m in mods)
    return Checked(text, ordered)


def execute(
    con: duckdb.DuckDBPyConnection,
    checked: Checked,
    *,
    max_rows: int = MAX_ROWS,
    seconds: float = SECONDS,
) -> tuple[list[str], list[tuple[Any, ...]]]:
    """Run a checked query with a row limit and a time limit (the query is interrupted at the limit)."""
    timer = threading.Timer(seconds, con.interrupt)
    timer.start()
    try:
        cur = con.execute(checked.sql)
        cols = [d[0] for d in cur.description]
        rows = cur.fetchmany(max_rows + 1)
    finally:
        timer.cancel()
    if len(rows) > max_rows:
        raise Rejected(f"more than {max_rows} rows; ask for an aggregate or a LIMIT")
    return cols, [tuple(r) for r in rows]


def lock_down(con: duckdb.DuckDBPyConnection) -> None:
    """Switch off file and network access on the connection (after the tables exist)."""
    con.execute("SET enable_external_access = false")
    con.execute("SET lock_configuration = true")


def _norm(v: Any) -> tuple[str, Any]:
    if isinstance(v, float):
        return ("f", round(v, 6))
    if v is None:
        return ("n", "")
    if isinstance(v, bool | int):
        return ("f", float(v))
    return ("s", str(v))


def same_result(a: Sequence[Sequence[Any]], b: Sequence[Sequence[Any]], ordered: bool) -> bool:
    """Result sets are equal as multisets (floats to 6 places), in order when the reference has an ORDER BY."""
    na = [tuple(_norm(v) for v in r) for r in a]
    nb = [tuple(_norm(v) for v in r) for r in b]
    if ordered:
        return na == nb
    return sorted(na, key=repr) == sorted(nb, key=repr)


@dataclass(frozen=True)
class Item:
    """One golden question."""

    id: str
    question: str
    sql: str


def load_golden(path: Path) -> tuple[list[Item], str]:
    """Golden questions and the file's sha256."""
    raw = path.read_bytes()
    items = []
    for line in raw.decode("utf-8").splitlines():
        if line.strip():
            d = json.loads(line)
            items.append(Item(d["id"], d["question"], d["sql"]))
    return items, hashlib.sha256(raw).hexdigest()


def schema_text() -> str:
    """The schema shown to the model, built from the same dictionary as the data page."""
    lines = []
    for table, cols in TABLES.items():
        lines.append(f"{table}(")
        for part in cols.split(","):
            name, typ = part.strip().split(" ", 1)
            lines.append(f"  {name} {typ}  -- {COLUMN_DOCS[table][name]}")
        lines.append(")")
    return "\n".join(lines)


def system_prompt() -> str:
    """`sql_analyst_v1` with the schema and the reviewed examples filled in."""
    ex = "\n\n".join(f"Question: {q}\n```sql\n{s}\n```" for q, s in EXAMPLES)
    return (
        prompts.load("sql_analyst", "v1")
        .replace("{schema}", schema_text())
        .replace("{examples}", ex)
    )


def extract_sql(reply: str) -> str | None:
    """The query in the reply (a fenced block, else the whole text); None for UNANSWERABLE or an empty reply."""
    m = _FENCE.search(reply)
    text = (m.group(1) if m else reply).strip()
    if not text or text.upper().startswith("UNANSWERABLE"):
        return None
    return text


@dataclass(frozen=True)
class Outcome:
    """What happened to one question: correct, wrong, rejected, error or no_sql."""

    id: str
    status: str
    detail: str = ""
    rows: int = 0


def evaluate(
    client: LLMClient,
    con: duckdb.DuckDBPyConnection,
    items: Sequence[Item],
    *,
    max_tokens: int = 600,
) -> tuple[list[Outcome], int, int]:
    """Ask each question once; returns outcomes and the token counts (input, output). Reference SQL must pass the guard."""
    system = system_prompt()
    out: list[Outcome] = []
    tin = tout = 0
    for it in items:
        ref = check(con, it.sql)  # a bad reference is a bug in the golden set: raise
        _, ref_rows = execute(con, ref)
        try:
            resp = client.complete(system, [UserText(it.question)], max_tokens=max_tokens, tools=())
        except (
            BudgetExhausted,
            LLMError,
        ) as e:  # a refused or failed call: recorded, counts as wrong
            out.append(Outcome(it.id, "error", f"model call: {str(e)[:100]}"))
            continue
        tin += resp.usage.input_tokens
        tout += resp.usage.output_tokens
        sql = extract_sql(resp.text)
        if sql is None:
            out.append(Outcome(it.id, "no_sql", "no query in the reply"))
            continue
        try:
            chk = check(con, sql)
            _, rows = execute(con, chk)
        except Rejected as e:
            out.append(Outcome(it.id, "rejected", str(e)))
            continue
        except duckdb.Error as e:
            out.append(Outcome(it.id, "error", str(e).splitlines()[0][:120]))
            continue
        ok = same_result(rows, ref_rows, ref.ordered)
        out.append(Outcome(it.id, "correct" if ok else "wrong", "", len(rows)))
    return out, tin, tout


def oracle(items: Sequence[Item]) -> FakeLLM:
    """A scripted client that answers with the reference SQL: a harness check, not a model."""
    by_q = {it.question: it.sql for it in items}

    def reply(system: str, turns: Sequence[Any], tools: Sequence[Any]) -> str:
        return f"```sql\n{by_q[turns[-1].text]}\n```"

    return FakeLLM(replies=reply)


def to_lab_result(
    arm: str,
    outcomes: Sequence[Outcome],
    tokens: tuple[int, int],
    golden_sha: str,
    ledger_note: str,
    created_at: datetime,
    prereg_text: str = "",
) -> LabResult:
    """Execution accuracy per arm, from the outcomes."""
    c = Counter(o.status for o in outcomes)
    n = len(outcomes)
    metrics: dict[str, dict[str, float | int | str | None]] = {
        arm: {
            "n": n,
            "correct": c["correct"],
            "accuracy_pct": round(100 * c["correct"] / n, 2) if n else None,
            "guard_rejected": c["rejected"],
            "exec_errors": c["error"],
            "no_sql": c["no_sql"],
            "mean_tokens": round(sum(tokens) / n, 1) if n else None,
        }
    }
    notes = [
        f"Golden set sha256 {golden_sha[:12]}, {n} questions; {ledger_note}.",
        "Execution accuracy: the generated query returns the reference result set (multiset, floats to 6 places; order only when the reference has ORDER BY).",
    ]
    if arm == "oracle":
        notes.append(
            "Arm A is a harness check: a scripted client that returns the reference SQL. It is not a model result."
        )
    else:
        notes.append(f"Model arm `{arm}`; the cost is recorded in docs/project/LAB_BUDGET.md.")
    return LabResult(
        experiment=EXPERIMENT,
        title="Read-only SQL analyst over the public ledger",
        created_at=created_at.isoformat(),
        why="A data analyst that writes SQL is useful only if code keeps it read-only and its answers are checked by execution. (openai-cookbook-data-analyst)",
        prereg_sha256=hashlib.sha256(prereg_text.encode("utf-8")).hexdigest()
        if prereg_text
        else None,
        metrics=metrics,
        notes=notes,
        limits=[
            "Results depend on the ledger snapshot; equal rows do not prove the question was understood.",
            "Only the harness check has run; model arms wait for the owner's OK (sql-analyst-r1 prereg).",
        ],
        card="docs/lab/sql-analyst-r1.md",
    )
