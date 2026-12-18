"""T557, T559, T562, T565: the Hugging Face workflows keep to their approvals (CLAUDE.md 10, 11)."""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
WF = ROOT / ".github" / "workflows"
PUBLISH = (WF / "hf-publish.yml").read_text(encoding="utf-8")
OPEN = (WF / "hf-open-eval.yml").read_text(encoding="utf-8")

sys.path.insert(0, str(ROOT / "scripts"))
import hub_commit_message  # noqa: E402
import hub_space_folder  # noqa: E402
import smoke_hub  # noqa: E402
import smoke_space  # noqa: E402


def _doc(text: str) -> dict[str, Any]:
    doc: dict[Any, Any] = yaml.safe_load(text)
    doc["on"] = doc.pop(True, doc.get("on"))  # YAML 1.1 reads `on` as True
    return doc


def test_publish_is_keyless_and_has_no_environment() -> None:
    doc = _doc(PUBLISH)
    assert doc["permissions"] == {"contents": "read", "id-token": "write"}
    assert "secrets." not in PUBLISH
    for job in doc["jobs"].values():
        assert "environment" not in job
        assert "ARENA_HF_NAMESPACE != ''" in job["if"]


def test_every_upload_names_its_one_repository() -> None:
    doc = _doc(PUBLISH)
    uploads = [
        s for job in doc["jobs"].values() for s in job["steps"] if "hf upload" in s.get("run", "")
    ]
    assert len(uploads) == 3
    for s in uploads:
        assert "HF_OIDC_RESOURCE" in json.dumps(s)
        assert "DRY_RUN == 'false'" in s["if"]
    deleting = [s for s in uploads if "--delete" in s["run"]]
    assert len(deleting) == 1 and "spaces/" in deleting[0]["env"]["HF_OIDC_RESOURCE"]
    assert '--delete "arena/**"' in deleting[0]["run"]


def test_dataset_job_stops_first_and_runs_stable_code_on_the_automatic_path() -> None:
    steps = _doc(PUBLISH)["jobs"]["dataset"]["steps"]
    assert steps[0]["id"] == "head" and "uses" not in steps[0]
    assert all(
        s.get("if", "").startswith("steps.head.outputs.current == 'false'") for s in steps[1:]
    )
    checkout = steps[1]
    assert (
        checkout["with"]["ref"]
        == "${{ github.event_name == 'workflow_run' && 'stable' || github.ref }}"
    )
    ledger = steps[2]
    assert ledger["with"]["ref"] == "ledger" and ledger["with"]["fetch-depth"] == 0
    names = [s.get("name", "") for s in steps]
    order = [names.index(n) for n in names if n.startswith(("Verify", "Build", "Upload"))]
    assert order == sorted(order)
    assert "404) : >" in PUBLISH and "not publishing over an unknown copy" in PUBLISH


def test_publish_triggers_and_dry_run_default() -> None:
    doc = _doc(PUBLISH)
    assert doc["on"]["workflow_run"]["workflows"] == ["morning", "evening", "resolve"]
    inputs = doc["on"]["workflow_dispatch"]["inputs"]
    assert inputs["dry_run"]["default"] is True
    assert inputs["target"]["options"] == ["dataset", "sft", "models", "space"]
    assert "inputs.dry_run && 'true' || 'false'" in PUBLISH


def test_open_eval_sends_its_token_only_to_the_eval_step() -> None:
    doc = _doc(OPEN)
    assert doc["permissions"] == {"contents": "read"}
    assert list(doc["on"]) == ["workflow_dispatch"]
    assert doc["on"]["workflow_dispatch"]["inputs"]["fake"]["default"] is True
    steps = doc["jobs"]["eval"]["steps"]
    with_secret = [s for s in steps if "secrets." in json.dumps(s)]
    assert len(with_secret) == 1
    assert (
        with_secret[0]["env"]["ARENA_HF_INFERENCE_TOKEN"]
        == "${{ secrets.ARENA_HF_INFERENCE_TOKEN }}"
    )
    assert "arena hub open-eval" in with_secret[0]["run"]
    assert re.findall(r"secrets\.(\w+)", OPEN) == ["ARENA_HF_INFERENCE_TOKEN"]


def test_commit_message_names_the_ledger_and_rows_added() -> None:
    new = {
        "ledger_commit": "a" * 40,
        "last_sealed_day": "2026-12-20",
        "rows": {"forecasts": 120, "questions": 30},
        "policy_version": 1,
        "code_commit": "c",
    }
    old = {"ledger_commit": "b" * 40, "rows": {"forecasts": 100, "questions": 25}}
    msg = hub_commit_message.message(new, old)
    assert msg.splitlines()[0] == "Ledger aaaaaaaaaaaa, sealed to 2026-12-20"
    assert "forecasts: 120 rows (+20)" in msg and "extends ledger bbbbbbbbbbbb" in msg
    assert "first copy" in hub_commit_message.message(new, None)


def test_space_folder_holds_app_package_and_config(tmp_path: Path) -> None:
    out = tmp_path / "space"
    cfg = hub_space_folder.assemble(out, "Jash700", "abc123")
    assert {p.name for p in out.iterdir()} == {
        "app.py",
        "README.md",
        "requirements.txt",
        "arena",
        "space_config.json",
    }
    assert (out / "arena" / "site" / "templates" / "base.html").is_file()
    assert not list(out.rglob("__pycache__"))
    assert cfg["base_revision"] == "989aa7980e4cf806f80c7fef2b1adb7bc71aa306"
    written = json.loads((out / "space_config.json").read_text())
    assert written["namespace"] == "Jash700"
    # the recorded runtime; a calibration only if the fp16 fallback ever records one
    adapter = next(
        e
        for e in json.loads((ROOT / "hub" / "manifest.json").read_text())["repos"]
        if e["card"] == "adapter"
    )
    assert written["runtime"] == "nf4"  # the recorded run's runtime (T562 addendum 6)
    assert written["calibration"] == adapter.get("space_calibration")


def _entry(path: str, data: bytes, lfs: bool) -> Any:
    if lfs:
        return SimpleNamespace(
            path=path,
            lfs=SimpleNamespace(sha256=__import__("hashlib").sha256(data).hexdigest()),
            blob_id="x",
        )
    return SimpleNamespace(path=path, lfs=None, blob_id=smoke_hub.git_blob_id(data))


def test_git_blob_id_matches_git(tmp_path: Path) -> None:
    f = tmp_path / "f.txt"
    f.write_bytes(b"hello\n")
    out = subprocess.run(["git", "hash-object", str(f)], capture_output=True, text=True, check=True)
    assert smoke_hub.git_blob_id(b"hello\n") == out.stdout.strip()


def test_smoke_hub_compares_content(tmp_path: Path) -> None:
    (tmp_path / "a.bin").write_bytes(b"weights")
    (tmp_path / "b.json").write_bytes(b"{}")

    def good(repo: str, paths: list[str], t: str) -> list[Any]:
        return [_entry("a.bin", b"weights", True), _entry("b.json", b"{}", False)]

    assert smoke_hub.compare(tmp_path, ["a.bin", "b.json"], "ns/r", "model", good) == []
    bad = lambda repo, paths, t: [_entry("a.bin", b"other", True)]  # noqa: E731
    problems = smoke_hub.compare(tmp_path, ["a.bin", "b.json"], "ns/r", "model", bad)
    assert len(problems) == 2 and "not on the Hub" in problems[1]


def test_smoke_hub_dataset_needs_the_same_manifest(tmp_path: Path) -> None:
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "t.parquet").write_bytes(b"pq")
    (tmp_path / "README.md").write_bytes(b"card")
    manifest = json.dumps({"files": {"data/t.parquet": "x"}}).encode()
    (tmp_path / "MANIFEST.json").write_bytes(manifest)
    files = {"data/t.parquet": b"pq", "README.md": b"card", "MANIFEST.json": manifest}
    info = lambda repo, paths, t: [_entry(p, files[p], p.endswith(".parquet")) for p in paths]  # noqa: E731
    assert smoke_hub.check_dataset("ns", tmp_path, info, fetch=lambda n: manifest) == []
    assert smoke_hub.check_dataset("ns", tmp_path, info, fetch=lambda n: b"{}") == [
        "MANIFEST.json on the Hub is not the one built"
    ]


def test_space_url_and_tool_prefix() -> None:
    assert smoke_space.space_url("Jash700") == "https://jash700-forecast-arena.hf.space"
    names = smoke_space.tool_names([{"name": f"forecast_arena_{t}"} for t in smoke_space.TOOLS])
    assert names == sorted(smoke_space.TOOLS)


@pytest.mark.parametrize("name", ["hf-publish.yml", "hf-open-eval.yml"])
def test_actions_are_the_versions_used_elsewhere(name: str) -> None:
    text = (WF / name).read_text()
    used = set(re.findall(r"uses: (actions/[\w-]+@v\d+)", text))
    elsewhere = set(
        re.findall(
            r"uses: (actions/[\w-]+@v\d+)",
            (WF / "ci.yml").read_text() + (WF / "ergo-eval.yml").read_text(),
        )
    )
    assert used <= elsewhere
