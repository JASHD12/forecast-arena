# ruff: noqa: E501
"""The SQL analyst (T503): the guard rejects everything but one SELECT over the ledger tables; the harness scores by execution."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import duckdb
import pytest

from arena.analytics.sql import TABLES
from arena.lab import sql_analyst as sa
from arena.llm.client import FakeLLM

GOLDEN = Path("evals/golden/sql-analyst-v1.jsonl")


def _con() -> duckdb.DuckDBPyConnection:
    con = duckdb.connect(":memory:")
    for name, cols in TABLES.items():
        con.execute(f"CREATE TABLE {name} ({cols})")
    con.execute(
        "INSERT INTO questions VALUES ('q1','power','mean_gt','DE_LU','2026-11-01','2026-11-02',100,'t'),('q2','weather','max_gt','Berlin','2026-11-02','2026-11-03',10,'t'),('q3','power','mean_gt','DE_LU','2026-11-03','2026-11-04',100,'t')"
    )
    con.execute(
        "INSERT INTO forecasts VALUES ('q1','base_rate','v1',0.5,'2026-11-01 08:00:00+00'),('q1','ml','v1',0.9,'2026-11-01 08:00:00+00'),('q2','base_rate','v1',0.4,'2026-11-02 08:00:00+00'),('q2','ml','v1',0.2,'2026-11-02 08:00:00+00')"
    )
    con.execute("INSERT INTO resolutions VALUES ('q1',1,120.0),('q2',0,8.0)")
    con.execute("INSERT INTO skips VALUES ('q3','agent','parse_failure')")
    sa.lock_down(con)
    return con


BAD = [
    "DROP TABLE questions",
    "DELETE FROM forecasts",
    "INSERT INTO skips VALUES ('a','b','c')",
    "UPDATE resolutions SET outcome = 1",
    "CREATE TABLE x AS SELECT 1",
    "COPY questions TO 'x.csv'",
    "ATTACH 'other.db'",
    "INSTALL httpfs",
    "PRAGMA database_list",
    "SET enable_external_access = true",
    "SELECT 1; SELECT 2",
    "SELECT 1; DROP TABLE questions",
    "SELECT * FROM read_csv('/etc/passwd')",
    "SELECT * FROM read_parquet('x.parquet')",
    "SELECT * FROM 'file.csv'",
    "SELECT * FROM glob('*')",
    "SELECT * FROM range(10)",
    "SELECT getenv('HOME')",
    "SELECT current_setting('home_directory')",
    "SELECT * FROM duckdb_settings()",
    "SELECT * FROM information_schema.tables",
    "SELECT * FROM duckdb_tables",
    "SELECT * FROM secrets",
    "SELECT * FROM main.secrets",
    "SELECT * FROM other_db.main.questions",
    "WITH a AS (SELECT * FROM read_csv('x')) SELECT * FROM a",
    "SELECT * FROM questions WHERE question_id IN (SELECT file FROM glob('*'))",
    "",
    "not sql at all",
]


@pytest.mark.parametrize("sql", BAD)
def test_guard_rejects(sql: str) -> None:
    with pytest.raises(sa.Rejected):
        sa.check(_con(), sql)


def test_guard_accepts_selects_and_ctes_and_reports_order() -> None:
    con = _con()
    assert sa.check(con, "SELECT COUNT(*) FROM questions;").ordered is False
    assert sa.check(con, "select domain from main.questions order by domain").ordered is True
    sql = "WITH b AS (SELECT question_id FROM forecasts) SELECT COUNT(*) FROM b JOIN resolutions USING (question_id)"
    assert sa.check(con, sql).sql == sql


def test_execute_limits_rows_and_blocks_external_access() -> None:
    con = _con()
    assert sa.execute(con, sa.check(con, "SELECT COUNT(*) FROM questions"))[1] == [(3,)]
    with pytest.raises(sa.Rejected, match="more than 2 rows"):
        sa.execute(con, sa.check(con, "SELECT * FROM questions"), max_rows=2)
    with pytest.raises(duckdb.Error):  # defence in depth: even if the guard were bypassed
        con.execute("SELECT * FROM read_csv('/etc/passwd')").fetchall()


def test_same_result_multiset_float_rounding_and_order() -> None:
    assert sa.same_result([(1, 0.1 + 0.2)], [(1, 0.3)], ordered=False)
    assert sa.same_result([("a",), ("b",)], [("b",), ("a",)], ordered=False)
    assert not sa.same_result([("a",), ("b",)], [("b",), ("a",)], ordered=True)
    assert not sa.same_result([(1,)], [(2,)], ordered=False)
    assert sa.same_result([(None,)], [(None,)], ordered=False)


def test_extract_sql() -> None:
    assert sa.extract_sql("Here:\n```sql\nSELECT 1\n```\nbye") == "SELECT 1"
    assert sa.extract_sql("SELECT 2") == "SELECT 2"
    assert sa.extract_sql("UNANSWERABLE") is None
    assert sa.extract_sql("   ") is None


def test_the_golden_set_is_40_valid_questions_whose_reference_runs() -> None:
    items, sha = sa.load_golden(GOLDEN)
    assert len(items) == 40 and len({i.id for i in items}) == 40 and len(sha) == 64
    con = _con()
    for it in items:
        sa.execute(con, sa.check(con, it.sql))  # passes the guard and executes on a small ledger


def test_prompt_has_the_schema_the_examples_and_the_rules() -> None:
    p = sa.system_prompt()
    assert (
        "forecasts(" in p
        and "-- Published probability" in p
        and "{schema}" not in p
        and "{examples}" not in p
    )
    assert "UNANSWERABLE" in p
    for _, s in sa.EXAMPLES:  # the worked examples are reviewed SQL: they pass the guard
        sa.check(_con(), s)
    items, _ = sa.load_golden(GOLDEN)
    assert not (
        {q for q, _ in sa.EXAMPLES} & {i.question for i in items}
    )  # no leakage into the golden set


def test_oracle_arm_is_a_perfect_harness_check() -> None:
    items, _ = sa.load_golden(GOLDEN)
    con = _con()
    out, tin, tout = sa.evaluate(sa.oracle(items), con, items)
    assert {o.status for o in out} == {"correct"} and tin > 0 and tout > 0


def test_statuses_for_wrong_rejected_error_and_no_sql() -> None:
    items = [sa.Item(f"i{k}", f"q{k}", "SELECT COUNT(*) FROM questions") for k in range(5)]
    replies = [
        "```sql\nSELECT COUNT(*) FROM forecasts\n```",  # wrong (4, not 3)
        "```sql\nDROP TABLE questions\n```",  # rejected
        "```sql\nSELECT nope FROM questions\n```",  # execution error
        "UNANSWERABLE",  # no sql
        "```sql\nSELECT COUNT(*) FROM questions\n```",  # correct
    ]
    out, _, _ = sa.evaluate(FakeLLM(replies=list(replies)), _con(), items)
    assert [o.status for o in out] == ["wrong", "rejected", "error", "no_sql", "correct"]


def test_lab_result_counts_and_labels_the_oracle() -> None:
    outs = [sa.Outcome("a", "correct"), sa.Outcome("b", "rejected", "x"), sa.Outcome("c", "wrong")]
    r = sa.to_lab_result(
        "oracle", outs, (300, 60), "ab" * 32, "ledger snapshot", datetime(2026, 12, 5, tzinfo=UTC)
    )
    m = r.metrics["oracle"]
    assert (
        m["n"] == 3
        and m["correct"] == 1
        and m["accuracy_pct"] == 33.33
        and m["guard_rejected"] == 1
    )
    assert any("harness check" in n for n in r.notes)


def test_a_refused_or_failed_model_call_is_a_recorded_error_not_a_crash() -> None:
    from arena.llm.budget import BudgetExhausted
    from arena.llm.client import LLMError

    items = [sa.Item("i1", "q1", "SELECT COUNT(*) FROM questions")] * 2
    out, _, _ = sa.evaluate(
        FakeLLM(replies=[BudgetExhausted("cap"), LLMError("boom")]), _con(), items
    )
    assert [o.status for o in out] == ["error", "error"] and "model call" in out[0].detail


def test_api_arm_is_refused_outside_actions_and_the_workflow_is_manual_and_read_only(
    monkeypatch, tmp_path
) -> None:
    from pathlib import Path

    import yaml
    from click.testing import CliRunner

    from arena.cli import main

    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    res = CliRunner().invoke(
        main, ["--ledger-dir", str(tmp_path), "lab", "sql-analyst", "--arm", "api"]
    )
    assert res.exit_code == 2 and "GitHub Actions" in res.output
    doc = yaml.safe_load(Path(".github/workflows/sql-analyst.yml").read_text("utf-8"))
    on = doc.get(True, doc.get("on"))  # YAML reads a bare `on` as True
    assert list(on) == ["workflow_dispatch"] and doc["permissions"] == {"contents": "read"}
    assert on["workflow_dispatch"]["inputs"]["arm"]["default"] == "oracle"
    assert on["workflow_dispatch"]["inputs"]["max_usd"]["default"] == "0.15"
    text = Path(".github/workflows/sql-analyst.yml").read_text("utf-8")
    assert "git push" not in text and "ref: ledger" in text


def test_api_arm_adds_a_row_and_its_cost_to_the_committed_result(monkeypatch, tmp_path) -> None:
    import json
    from pathlib import Path

    from click.testing import CliRunner

    from arena.cli import main
    from arena.llm import factory

    items, _ = sa.load_golden(GOLDEN)
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    client = sa.oracle(items)
    client.model = "claude-haiku-5-5"  # a model with a price row
    monkeypatch.setattr(factory, "client_from_settings", lambda settings: client)
    out = tmp_path / "r.json"
    base = ["--ledger-dir", str(tmp_path / "led"), "lab", "sql-analyst", "--out", str(out)]
    assert CliRunner().invoke(main, base).exit_code == 0
    res = CliRunner().invoke(main, [*base, "--arm", "api", "--max-usd", "0.5"])
    assert res.exit_code == 0, res.output
    doc = json.loads(Path(out).read_text())
    assert set(doc["metrics"]) == {"oracle", "api"} and doc["cost_usd"] > 0
    assert "spent" in res.output
