"""T556: the Hugging Face dataset copy is built from the ledger by the site's own code."""

from __future__ import annotations

import json
import re
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

import duckdb
import pytest
from click.testing import CliRunner

from arena.clock import FixedClock
from arena.hub import HubError, policy
from arena.hub.cards import brier_sql, dataset_card, numbers_section
from arena.hub.dataset import build_dataset, check_extension, is_ancestor, unchanged
from arena.ledger import Ledger

ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / "evals" / "results"


@pytest.fixture(scope="module")
def e2e(tmp_path_factory: pytest.TempPathFactory) -> Ledger:
    sys.path.insert(0, str(ROOT / "tests" / "e2e"))
    from test_e2e import run_schedule

    return run_schedule(tmp_path_factory.mktemp("hub") / "ledger")


@pytest.fixture(scope="module")
def built(e2e: Ledger, tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, dict]:
    out = tmp_path_factory.mktemp("hubout") / "ds"
    return out, build_dataset(e2e, out, results_dir=RESULTS, namespace="Jash700")


def test_second_run_gives_the_same_copy(e2e: Ledger, built, tmp_path: Path) -> None:
    out, m = built
    again = build_dataset(e2e, tmp_path / "ds", results_dir=RESULTS, namespace="Jash700")
    assert again["content_sha256"] == m["content_sha256"]
    assert unchanged(m, again)
    assert (tmp_path / "ds" / "README.md").read_text() == (out / "README.md").read_text()
    assert not (tmp_path / "ds.building").exists()


def test_tables_and_standings_equal_the_site_build(e2e: Ledger, built, tmp_path: Path) -> None:
    from arena.site.build import build_site

    out, m = built
    site = build_site(e2e, tmp_path / "site", FixedClock(datetime(2026, 10, 27, tzinfo=UTC)))
    for table in ("questions", "forecasts", "resolutions", "skips"):
        q = "SELECT COLUMNS(*)::VARCHAR FROM '{}' ORDER BY ALL"
        ours = duckdb.sql(q.format(out / "data" / f"{table}.parquet")).fetchall()
        theirs = duckdb.sql(q.format(site.out_dir / "data" / f"{table}.parquet")).fetchall()
        assert ours == theirs, table
        assert m["rows"][table] == len(ours)
    a = json.loads((site.out_dir / "api" / "v1" / "leaderboard.json").read_text())
    b = json.loads((out / "standings" / "leaderboard.json").read_text())
    a.pop("generated_at")
    b.pop("generated_at")
    assert a == b


def test_manifest_hashes_every_file_and_names_the_seal(built) -> None:
    from arena.hub.dataset import sha256_file

    out, m = built
    assert m["files"]
    for rel, digest in m["files"].items():
        assert sha256_file(out / rel) == digest
    assert m["chain_sha256"] and m["last_sealed_day"] == "2026-10-25"
    assert m["licence"] == "cc-by-4.0" and m["policy_version"] == policy.POLICY_VERSION


def test_card_sql_example_gives_the_board_numbers(built) -> None:
    out, _ = built
    summary = json.loads((out / "standings" / "summary.json").read_text())
    got = {r[0]: r[1:] for r in duckdb.sql(brier_sql(f"{out}/data/", None)).fetchall()}
    assert summary["rows"]
    for row in summary["rows"]:
        assert got[row["forecaster_id"]] == (row["n"], round(row["brier"], 4))


def test_every_number_on_the_card_is_in_the_built_files(built) -> None:
    out, m = built
    summary = json.loads((out / "standings" / "summary.json").read_text())
    allowed = {"95"}
    allowed |= {str(v) for v in m["rows"].values()}
    allowed |= {str(summary["questions"]), str(summary["days"]), m["last_sealed_day"]}
    for r in summary["rows"]:
        allowed.add(str(r["n"]))
        for k in ("brier", "brier_low", "brier_high", "brier_minus_base_rate", "diff_low"):
            if r.get(k) is not None:
                allowed.add(f"{r[k]:.4f}")
        if r.get("diff_high") is not None:
            allowed.add(f"{r['diff_high']:.4f}")
    section = numbers_section((out / "README.md").read_text())
    found = re.findall(r"-?\d{4}-\d{2}-\d{2}|-?\d+(?:\.\d+)?", section)
    assert found
    assert [x for x in found if x not in allowed] == []


def test_card_check_command(built, tmp_path: Path) -> None:
    from arena.cli import main

    out, _ = built
    res = CliRunner().invoke(main, ["hub", "check-card", str(out)])
    assert res.exit_code == 0, res.output
    bad = tmp_path / "copy"
    subprocess.run(["cp", "-r", str(out), str(bad)], check=True)
    (bad / "README.md").write_text((bad / "README.md").read_text() + "edited\n")
    assert CliRunner().invoke(main, ["hub", "check-card", str(bad)]).exit_code == 1


def test_card_has_metadata_notices_and_credits(built) -> None:
    out, _ = built
    card = (out / "README.md").read_text()
    assert card.startswith("---\nlicense: cc-by-4.0\n")
    for t in ("forecasts", "questions", "resolutions", "skips"):
        assert f"path: data/{t}.parquet" in card
    assert "Research project, not advice" in card
    assert "AI disclosure" in card
    assert "SMARD" in card and "CC BY 4.0" in card
    assert "hf://datasets/Jash700/forecast-arena/data/forecasts.parquet" in card


def test_values_of_a_denied_domain_are_left_empty(
    e2e: Ledger, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    domains = {
        r[0]
        for r in duckdb.sql(f"SELECT DISTINCT domain FROM '{_q(e2e, tmp_path)}'").fetchall()  # noqa: S608
    }
    monkeypatch.setattr(policy, "REDISTRIBUTION", dict.fromkeys(domains, (False, "test: denied")))
    m = build_dataset(e2e, tmp_path / "ds", results_dir=RESULTS)
    res = tmp_path / "ds" / "data" / "resolutions.parquet"
    assert duckdb.sql(
        f"SELECT count(*) FROM '{res}' WHERE observed_value IS NOT NULL"  # noqa: S608
    ).fetchone() == (0,)
    assert sum(m["redacted_observed_values"].values()) > 0
    outcomes = duckdb.sql(f"SELECT count(outcome) FROM '{res}'").fetchone()  # noqa: S608
    assert outcomes == (m["rows"]["resolutions"],)


def _q(led: Ledger, tmp: Path) -> Path:
    from arena.analytics.sql import connect, export_parquet
    from arena.scoring.core import load

    export_parquet(connect(load(led)), tmp / "plain")
    return tmp / "plain" / "questions.parquet"


def test_unknown_domains_are_denied() -> None:
    assert not policy.keeps_values("some_new_topic")
    assert policy.keeps_values("power") and not policy.keeps_values("crypto")
    assert not policy.keeps_values("attention")


def test_a_ledger_that_fails_verify_is_refused(e2e: Ledger, tmp_path: Path) -> None:
    import shutil

    copy = tmp_path / "led"
    shutil.copytree(e2e.root, copy)
    seal = sorted((copy / "chain" / "day").glob("*.json"))[-1]
    seal.write_text(seal.read_text().replace('"day_seal"', '"day_seal" '))
    target = next(p for p in sorted(copy.rglob("*.jsonl")) if "forecasts" in p.parts)
    target.write_text(target.read_text() + "\n")
    with pytest.raises(HubError):
        build_dataset(Ledger(copy), tmp_path / "ds", results_dir=RESULTS)
    assert not (tmp_path / "ds").exists()


def _git(repo: Path, *args: str) -> str:
    cmd = ["git", "-C", str(repo), "-c", "user.email=t@example.invalid", "-c", "user.name=t"]
    return subprocess.run([*cmd, *args], capture_output=True, text=True, check=True).stdout.strip()


def test_check_extension_refuses_a_rewound_ledger(tmp_path: Path) -> None:
    repo = tmp_path / "r"
    repo.mkdir()
    _git(repo, "init", "-q")
    _git(repo, "commit", "-q", "--allow-empty", "-m", "one")
    c1 = _git(repo, "rev-parse", "HEAD")
    _git(repo, "commit", "-q", "--allow-empty", "-m", "two")
    c2 = _git(repo, "rev-parse", "HEAD")
    assert is_ancestor(repo, c1, c2) and not is_ancestor(repo, c2, c1)
    base = {"schema": 1, "policy_version": 1, "rows": {"questions": 5, "forecasts": 9}}
    old = {**base, "ledger_commit": c1, "last_sealed_day": "2026-12-01"}
    new = {**base, "ledger_commit": c2, "last_sealed_day": "2026-12-02"}
    assert check_extension(None, new, repo) == []
    assert check_extension(old, new, repo) == []
    assert check_extension(new, old, repo)  # rewound: refused
    fewer = {**new, "rows": {"questions": 5, "forecasts": 8}}
    assert any("forecasts" in e for e in check_extension(old, fewer, repo))
    lower = {**new, "policy_version": 0}
    assert any("policy" in e for e in check_extension(old, lower, repo))


def test_check_extension_command_writes_the_step_output(built, tmp_path: Path) -> None:
    from arena.cli import main

    out, _ = built
    gh = tmp_path / "gh_output"
    res = CliRunner().invoke(
        main,
        [
            "hub",
            "check-extension",
            "--published",
            str(tmp_path / "absent.json"),
            "--new",
            str(out / "MANIFEST.json"),
            "--github-output",
            str(gh),
        ],
    )
    assert res.exit_code == 0, res.output
    assert "first copy" in res.output and gh.read_text() == "changed=true\n"
    res = CliRunner().invoke(
        main,
        [
            "hub",
            "check-extension",
            "--published",
            str(out / "MANIFEST.json"),
            "--new",
            str(out / "MANIFEST.json"),
            "--github-output",
            str(gh),
        ],
    )
    assert res.exit_code == 0 and "unchanged" in res.output
    assert gh.read_text().endswith("changed=false\n")


def test_card_regenerates_from_its_inputs(built) -> None:
    out, m = built
    summary = json.loads((out / "standings" / "summary.json").read_text())
    assert dataset_card(m, summary) == (out / "README.md").read_text()
