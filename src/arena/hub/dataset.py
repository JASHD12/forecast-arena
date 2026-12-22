"""Build the Hugging Face dataset folder from a verified ledger checkout (T556, SPEC 17.z).

Everything is computed by the code the site uses: the four tables through `analytics.sql`, the
standings through `site.api.build_api` and `scoring.boards`, the estimates through the chat pack.
The folder is built aside and moved into place, so a crash leaves no half-built copy.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any, Literal

from arena.analytics.sql import TABLES, export_parquet
from arena.analytics.sql import connect as sql_connect
from arena.config import DEFAULT_SITE_URL
from arena.forecasters.catalog import BY_ID
from arena.hub import HubError, policy
from arena.ledger import Ledger
from arena.ledger.meta import official_start
from arena.ledger.seal import day_seals
from arena.ledger.verify import verify
from arena.mcp_server import _question_row, leaderboard_rows
from arena.scoring.boards import Board, all_boards, official, settling_rule
from arena.scoring.core import load
from arena.site.api import build_api
from arena.site.chatpack import ESTIMATE_LABEL, _estimate_gate, _estimates
from arena.site.shaping import question_href

SCHEMA = 1
LICENCE = "cc-by-4.0"
NOTICE = (
    "Research project, not advice of any kind. Forecasts are published before the answer exists "
    "and are never edited; the git `ledger` branch is the source of truth, this is a copy."
)
#: Files whose hashes the MANIFEST lists (README.md and MANIFEST.json are made from them).
HASHED_DIRS = ("data", "standings", "derived")
EPOCH = datetime(1970, 1, 1, tzinfo=UTC)


def git_head(root: Path) -> str | None:
    """The commit of a ledger checkout, or None when it is not a git checkout."""
    if not (root / ".git").exists():
        return None
    out = subprocess.run(  # noqa: S603
        ["git", "-C", str(root), "rev-parse", "HEAD"],  # noqa: S607
        capture_output=True,
        text=True,
        check=False,
    )
    return out.stdout.strip() or None if out.returncode == 0 else None


def sha256_file(path: Path) -> str:
    """Hex SHA-256 of a file."""
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _dump(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, sort_keys=True) + "\n", encoding="utf-8")


def _row(r: Any) -> dict[str, Any]:
    vs = r.vs_reference
    return {
        "forecaster_id": r.forecaster_id,
        "n": r.n,
        "brier": r.brier.estimate,
        "brier_low": r.brier.low,
        "brier_high": r.brier.high,
        "log_score": r.log,
        "brier_minus_base_rate": None if vs is None else vs.estimate,
        "diff_low": None if vs is None else vs.low,
        "diff_high": None if vs is None else vs.high,
        "verdict": r.verdict,
    }


def _summary(board: Board | None, scope: str, start: date | None) -> dict[str, Any]:
    """The headline board with the SPEC 10 wording of each difference to the base rate."""
    return {
        "scope": scope,
        "official_start": start.isoformat() if start else None,
        "label": board.label if board else None,
        "questions": board.questions if board else 0,
        "days": board.days if board else 0,
        "rows": [_row(r) for r in board.rows] if board else [],
    }


def _content_sha256(con: Any, table: str) -> str:
    """Hash of a table's rows (order-free, all values as text: independent of Parquet bytes)."""
    rows = con.execute(f"SELECT COLUMNS(*)::VARCHAR FROM {table} ORDER BY ALL").fetchall()  # noqa: S608
    return hashlib.sha256(json.dumps(rows).encode("utf-8")).hexdigest()


def build_dataset(
    ledger: Ledger,
    out_dir: Path,
    *,
    results_dir: Path = Path("evals/results"),
    code_commit: str | None = None,
    namespace: str | None = None,
    site_url: str = DEFAULT_SITE_URL,
) -> dict[str, Any]:
    """Write the dataset folder into `out_dir` and return its MANIFEST.

    Refuses a ledger that fails `verify` (the workflow also runs `verify --git` first)."""
    from arena.hub.cards import dataset_card

    rep = verify(ledger)
    if not rep.ok:
        raise HubError(f"ledger does not verify: {rep.errors[0]} ({len(rep.errors)} errors)")
    rec = load(ledger)
    start_s = official_start(ledger)
    start = date.fromisoformat(start_s) if start_s else None
    off = official(rec.scored, start)
    rehearsal = [s for s in rec.scored if start is None or s.batch_date < start]
    off_days = len({s.batch_date for s in off})
    domains = sorted({q.domain for q in rec.questions.values()})
    boards = (
        all_boards(off, domains, off_days, settling_rule(rec.scored, start))
        if off
        else all_boards(rehearsal, domains)
    )
    head = [b for b in boards if b.kind == "all" and b.domain == "overall"]
    scope: Literal["official", "rehearsal"] = "official" if off else "rehearsal"
    seals = day_seals(ledger)
    last = seals[-1] if seals else None
    generated_at = last.sealed_at if last else EPOCH

    tmp = out_dir.with_name(out_dir.name + ".building")
    if tmp.exists():
        shutil.rmtree(tmp)
    tmp.mkdir(parents=True)

    # ----- tables, with the redistribution policy applied ---------------------------------
    con = sql_connect(rec)
    redacted: dict[str, int] = {}
    for dom in domains:
        if policy.keeps_values(dom):
            continue
        ids = "SELECT question_id FROM questions WHERE domain = ?"
        n = con.execute(
            f"SELECT count(*) FROM resolutions WHERE observed_value IS NOT NULL "  # noqa: S608
            f"AND question_id IN ({ids})",
            [dom],
        ).fetchone()
        con.execute(
            f"UPDATE resolutions SET observed_value = NULL WHERE question_id IN ({ids})",  # noqa: S608
            [dom],
        )
        redacted[dom] = int(n[0]) if n else 0
    export_parquet(con, tmp / "data")
    rows = {t: int(con.execute(f"SELECT count(*) FROM {t}").fetchone()[0]) for t in TABLES}  # type: ignore[index]  # a count always returns a row  # noqa: S608
    content = {t: _content_sha256(con, t) for t in TABLES}

    # ----- standings: the site's own API files --------------------------------------------
    api_tmp = tmp / "_api"
    build_api(
        api_tmp,
        rec,
        head[0] if head else None,
        scope,
        generated_at,
        lambda qid: site_url + question_href(qid),
        boards[0] if boards else None,
    )
    for name in ("leaderboard", "latest"):
        (tmp / "standings").mkdir(exist_ok=True)
        shutil.move(api_tmp / "api" / "v1" / f"{name}.json", tmp / "standings" / f"{name}.json")
    shutil.rmtree(api_tmp)
    summary = _summary(head[0] if head else None, scope, start)
    _dump(tmp / "standings" / "summary.json", summary)

    # ----- labelled estimates of gate-open, redistributable topics -------------------------
    gate = _estimate_gate(results_dir)
    estimates = [
        e
        for e in _estimates(rec)
        if policy.keeps_values(e["domain"]) and gate.get(e["domain"]) != "not met"
    ]
    _dump(
        tmp / "derived" / "estimates.json",
        {"label": ESTIMATE_LABEL, "gate": gate, "estimates": estimates},
    )

    # ----- what the Space's read-only tools answer (T560): the MCP server's own rows ----------
    qs = sorted(rec.questions.values(), key=lambda q: (q.batch_date, q.question_id), reverse=True)
    _dump(
        tmp / "derived" / "questions.json",
        [
            {
                **_question_row(rec, q.question_id),
                "text": q.text,
                "resolution_rule": q.resolution_rule,
                "source": q.resolution_source,
            }
            for q in qs
        ],
    )
    domains = sorted({q.domain for q in qs})
    _dump(
        tmp / "derived" / "leaderboards.json",
        {"all": leaderboard_rows(rec)} | {d: leaderboard_rows(rec, d) for d in domains},
    )

    # ----- forecasters -----------------------------------------------------------------------
    forecasters = []
    for fid in sorted({f.forecaster_id for f in rec.forecasts}):
        e = BY_ID.get(fid)
        forecasters.append(
            {
                "forecaster_id": fid,
                "name": e.name if e else fid,
                "kind": e.kind if e else None,
                "ai": bool(e and e.ai),
                "experimental": bool(e and e.experimental),
                "retired": bool(e and e.retired),
            }
        )
    _dump(tmp / "derived" / "forecasters.json", forecasters)

    files = {
        p.relative_to(tmp).as_posix(): sha256_file(p)
        for d in HASHED_DIRS
        for p in sorted((tmp / d).rglob("*"))
        if p.is_file()
    }
    manifest: dict[str, Any] = {
        "schema": SCHEMA,
        "policy_version": policy.POLICY_VERSION,
        "licence": LICENCE,
        "ledger_commit": git_head(ledger.root),
        "chain_sha256": last.chain_sha256 if last else None,
        "last_sealed_day": last.day.isoformat() if last else None,
        "official_start": start_s,
        "generated_at": generated_at.isoformat(),
        "code_commit": code_commit,
        "namespace": namespace,
        "rows": rows,
        "content_sha256": content,
        "files": files,
        "redacted_observed_values": redacted,
    }
    _dump(tmp / "MANIFEST.json", manifest)
    (tmp / "README.md").write_text(dataset_card(manifest, summary), encoding="utf-8")
    if out_dir.exists():
        shutil.rmtree(out_dir)
    tmp.rename(out_dir)
    return manifest


def is_ancestor(repo: Path, old: str, new: str) -> bool:
    """True when commit `old` is `new` or an ancestor of it in `repo`."""
    if old == new:
        return True
    res = subprocess.run(  # noqa: S603
        ["git", "-C", str(repo), "merge-base", "--is-ancestor", old, new],  # noqa: S607
        capture_output=True,
        check=False,
    )
    return res.returncode == 0


def check_extension(
    published: dict[str, Any] | None, new: dict[str, Any], repo: Path | None
) -> list[str]:
    """Problems that make `new` something other than an extension of `published` (I2)."""
    if published is None:
        return []
    errors: list[str] = []
    if new.get("schema") != published.get("schema"):
        errors.append(f"schema changed: {published.get('schema')} -> {new.get('schema')}")
    if int(new.get("policy_version") or 0) < int(published.get("policy_version") or 0):
        errors.append("redistribution policy version went down")
    old_c, new_c = published.get("ledger_commit"), new.get("ledger_commit")
    if old_c:
        if not new_c:
            errors.append("the new copy has no ledger commit")
        elif repo is None or not is_ancestor(repo, old_c, new_c):
            errors.append(f"ledger commit {old_c[:10]} is not an ancestor of {new_c[:10]}")
    for table in ("questions", "forecasts", "skips"):
        before = int((published.get("rows") or {}).get(table, 0))
        after = int((new.get("rows") or {}).get(table, 0))
        if after < before:
            errors.append(f"{table}: {before} rows published, only {after} now")
    old_day, new_day = published.get("last_sealed_day"), new.get("last_sealed_day")
    if old_day and (not new_day or new_day < old_day):
        errors.append(f"last sealed day went back: {old_day} -> {new_day}")
    return errors


def unchanged(published: dict[str, Any] | None, new: dict[str, Any]) -> bool:
    """True when the copy on the Hub already holds this content (nothing to upload)."""
    if published is None:
        return False
    keys = ("schema", "policy_version", "ledger_commit", "content_sha256", "last_sealed_day")
    return all(published.get(k) == new.get(k) for k in keys) and _same_files(published, new)


def _same_files(published: dict[str, Any], new: dict[str, Any]) -> bool:
    # Parquet bytes may differ between DuckDB versions: compare JSON files by hash and tables by
    # content (already compared above).
    pick = {k: v for k, v in (new.get("files") or {}).items() if not k.endswith(".parquet")}
    old = {k: v for k, v in (published.get("files") or {}).items() if not k.endswith(".parquet")}
    return pick == old
