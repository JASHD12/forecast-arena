"""The Hugging Face copy of the record, read back (T560; SPEC 17.z item 4).

`HubBenchmark` answers the same four read-only questions as `arena.mcp_server.Benchmark`, but
from a built dataset folder instead of a ledger checkout, so the Space needs no git and no
ledger code. Nothing is scored here: question rows and leaderboards were written at build time
by the MCP server's own functions, and SQL runs over the published Parquet tables with the same
guard (`check_sql`, `MAX_ROWS`, external access off and locked).

`estimate_probability` gives the labelled typed-threshold estimate of the site's chat from this
morning's published `ml` distribution, refusing a topic whose pre-registered calibration check
was not met, with that reason.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Literal

import duckdb

from arena.analytics.sql import TABLES
from arena.hub import policy
from arena.lab.estimates import prob_above, prob_below
from arena.mcp_server import MAX_ROWS, check_sql, leaderboard_payload

EPOCH = datetime(1970, 1, 1, tzinfo=UTC)


class EstimateRefused(ValueError):
    """An estimate the published record does not support; the message says why."""


def _load(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


class HubBenchmark:
    """Read-only queries over a dataset folder built by `arena hub build-dataset`."""

    def __init__(self, folder: Path) -> None:
        self.folder = folder
        self.manifest: dict[str, Any] = _load(folder / "MANIFEST.json")
        self.questions: list[dict[str, Any]] = _load(folder / "derived" / "questions.json")
        self.by_id = {q["question_id"]: q for q in self.questions}
        self.boards: dict[str, list[dict[str, Any]]] = _load(
            folder / "derived" / "leaderboards.json"
        )
        self.estimates: dict[str, Any] = _load(folder / "derived" / "estimates.json")
        self.con = duckdb.connect(":memory:")
        for name, cols in TABLES.items():
            self.con.execute(f"CREATE TABLE {name} ({cols})")
            path = (folder / "data" / f"{name}.parquet").as_posix()
            self.con.execute(f"INSERT INTO {name} SELECT * FROM read_parquet(?)", [path])  # noqa: S608
        self.con.execute("SET enable_external_access = false")
        self.con.execute("SET lock_configuration = true")

    def stamp(self) -> dict[str, Any]:
        """Which copy this is: ledger commit, chain hash of the last sealed day, build time."""
        m = self.manifest
        return {
            "ledger_commit": m.get("ledger_commit"),
            "chain_sha256": m.get("chain_sha256"),
            "last_sealed_day": m.get("last_sealed_day"),
            "generated_at": m.get("generated_at"),
            "official_start": m.get("official_start"),
        }

    def standings(self) -> dict[str, Any]:
        """The headline board with the reading of each difference (`standings/summary.json`)."""
        data: dict[str, Any] = _load(self.folder / "standings" / "summary.json")
        return data

    def list_questions(
        self,
        domain: str | None = None,
        status: Literal["open", "resolved", "all"] = "all",
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        """Newest questions first (the fields of `Benchmark.list_questions`)."""
        keys = (
            "question_id",
            "title",
            "domain",
            "batch_date",
            "target_date",
            "lock_time",
            "status",
            "outcome",
            "revision_reason",
        )
        rows = [
            {k: q[k] for k in keys}
            for q in self.questions
            if (domain is None or q["domain"] == domain)
            and (status == "all" or q["status"] == status)
        ]
        return rows[: max(1, min(limit, MAX_ROWS))]

    def get_question(self, question_id: str) -> dict[str, Any]:
        """One question with its rule, every forecast and skip, and the resolution."""
        if question_id not in self.by_id:
            raise ValueError(f"unknown question {question_id!r}")
        from arena.naming import forecaster_name

        res = self.con.execute(
            "SELECT observed_value FROM resolutions WHERE question_id = ?", [question_id]
        ).fetchone()
        forecasts = self.con.execute(
            "SELECT forecaster_id, probability, forecaster_version, epoch_us(created_at) "
            "FROM forecasts WHERE question_id = ? ORDER BY forecaster_id",
            [question_id],
        ).fetchall()
        skips = self.con.execute(
            "SELECT forecaster_id, reason_code FROM skips WHERE question_id = ?", [question_id]
        ).fetchall()
        return {
            **self.by_id[question_id],
            "observed_value": None if res is None else res[0],
            "forecasts": [
                {
                    "forecaster": fid,
                    "name": forecaster_name(fid),
                    "probability": p,
                    "version": version,
                    "created_at": (EPOCH + timedelta(microseconds=us)).isoformat(),
                }
                for fid, p, version, us in forecasts
            ],
            "skips": [{"forecaster": fid, "reason": reason} for fid, reason in skips],
        }

    def leaderboard(self, domain: str | None = None) -> dict[str, Any]:
        """Brier, log score and skill against base_rate on every scored question."""
        return leaderboard_payload(domain, self.boards.get(domain or "all", []))

    def run_sql(self, query: str) -> dict[str, Any]:
        """Run one read-only query; at most MAX_ROWS rows."""
        cur = self.con.execute(check_sql(query))
        cols = [d[0] for d in cur.description or []]
        rows = cur.fetchmany(MAX_ROWS + 1)
        return {
            "columns": cols,
            "rows": [
                [v if isinstance(v, int | float | str | None) else str(v) for v in r]
                for r in rows[:MAX_ROWS]
            ],
            "truncated": len(rows) > MAX_ROWS,
        }

    def estimate_options(self) -> list[dict[str, str]]:
        """The quantities an estimate can be asked for (domain, entity, variable, day, unit)."""
        return [
            {k: str(e.get(k) or "") for k in ("domain", "entity", "variable", "target", "unit")}
            for e in self.estimates.get("estimates", [])
        ]

    def estimate_probability(
        self,
        domain: str,
        entity: str,
        variable: str,
        threshold: float,
        direction: Literal["above", "below"] = "above",
    ) -> dict[str, Any]:
        """P(quantity above or below `threshold`) on the published day, from this morning's `ml`
        distribution. Not a forecast of record; refused where the record does not support it."""
        gate = (self.estimates.get("gate") or {}).get(domain)
        if not policy.keeps_values(domain):
            raise EstimateRefused(
                f"values of the topic {domain!r} are not redistributed in this copy "
                f"({policy.reason(domain)}), so no estimate is given"
            )
        if gate == "not met":
            raise EstimateRefused(
                f"the pre-registered calibration check of the estimates (H-EST1, "
                f"lab-estimates-r1) was not met for {domain!r}, so no estimate is given; the "
                "locked forecasts for this topic are in the record"
            )
        match = [
            e
            for e in self.estimates.get("estimates", [])
            if e["domain"] == domain and e["entity"] == entity and e["variable"] == variable
        ]
        if not match:
            raise EstimateRefused(
                f"this morning's model published no distribution for {entity} ({variable})"
            )
        if direction not in ("above", "below"):
            raise EstimateRefused("direction must be 'above' or 'below'")
        est = match[0]
        dist = est["dist"]
        p = prob_above(dist, threshold) if direction == "above" else prob_below(dist, threshold)
        return {
            "probability": round(float(p), 4),
            "domain": domain,
            "entity": entity,
            "variable": variable,
            "threshold": threshold,
            "direction": direction,
            "unit": est.get("unit"),
            "day": est["target"],
            "model": f"ml, distribution of the {est['batch']} batch ({dist['kind']})",
            "calibration": "check passed for this topic"
            if gate == "met"
            else "not yet measured for this topic",
            "label": self.estimates.get("label"),
        }
