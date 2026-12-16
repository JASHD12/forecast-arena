"""T488: every workflow file is structurally valid in the ways GitHub rejects.

A bare `env:` (null instead of a mapping) in `aws-plan.yml` made GitHub reject the file and record
a failed run on every push. These checks run offline over all workflow files.
"""

from pathlib import Path

import pytest
import yaml

WF = Path(__file__).resolve().parents[2] / ".github" / "workflows"
FILES = sorted(WF.glob("*.yml"))
MAPPING_KEYS = ("env", "with", "permissions", "concurrency", "outputs", "defaults")


def _problems(doc: object) -> list[str]:  # noqa: C901
    out: list[str] = []
    if not isinstance(doc, dict):
        return ["workflow is not a mapping"]
    on = doc.get("on", doc.get(True))
    if on is None:
        out.append("no `on` trigger")
    jobs = doc.get("jobs")
    if not isinstance(jobs, dict) or not jobs:
        return [*out, "no jobs"]
    for key in MAPPING_KEYS:
        if key in doc and not isinstance(doc[key], dict | str):
            out.append(f"workflow `{key}` is {type(doc[key]).__name__}")
    for jid, job in jobs.items():
        if not isinstance(job, dict):
            out.append(f"job {jid} is not a mapping")
            continue
        if "uses" not in job and "runs-on" not in job:
            out.append(f"job {jid} has neither runs-on nor uses")
        if "uses" not in job and not isinstance(job.get("steps"), list):
            out.append(f"job {jid} has no steps")
        for key in MAPPING_KEYS:
            if key in job and not isinstance(job[key], dict | str):
                out.append(f"job {jid} `{key}` is {type(job[key]).__name__}")
        for i, step in enumerate(job.get("steps") or []):
            if not isinstance(step, dict):
                out.append(f"job {jid} step {i} is not a mapping")
                continue
            if "run" not in step and "uses" not in step:
                out.append(f"job {jid} step {i} has neither run nor uses")
            for key in ("env", "with"):
                if key in step and not isinstance(step[key], dict):
                    out.append(f"job {jid} step {i} `{key}` is {type(step[key]).__name__}")
    return out


@pytest.mark.parametrize("path", FILES, ids=lambda p: p.name)
def test_workflow_is_structurally_valid(path: Path) -> None:
    assert _problems(yaml.safe_load(path.read_text(encoding="utf-8"))) == [], path.name


def test_the_check_catches_a_bare_env() -> None:
    doc = yaml.safe_load(
        "on: push\njobs:\n  a:\n    runs-on: x\n    steps:\n      - run: echo\n        env:\n"
    )
    assert _problems(doc) == ["job a step 0 `env` is NoneType"]


def test_there_are_workflow_files() -> None:
    assert len(FILES) >= 20


def test_t480_scheduled_gates_are_install_free_and_evidence_has_its_own_group() -> None:
    for job in ("morning", "evening", "players"):
        gate = yaml.safe_load((WF / f"{job}.yml").read_text())["jobs"]["gate"]
        text = yaml.safe_dump(gate)
        assert f"scripts/gate_due.py {job}" in text, job
        assert "make setup" not in text and "setup-python" not in text, job
    ev = yaml.safe_load((WF / "workflow-evidence.yml").read_text())
    assert ev["concurrency"]["group"] == "workflow-evidence"
    assert "skipped" in ev["jobs"]["observe"]["if"]


def test_t480_data_cache_is_keyed_per_day_not_per_run() -> None:
    for job in ("morning", "evening", "resolve", "weekly"):
        text = (WF / f"{job}.yml").read_text()
        assert "data-cache-${{ github.run_id }}" not in text, job
        assert "key: data-cache-${{ steps.day.outputs.d }}" in text, job


def test_t481_pip_is_cached_where_dependencies_are_installed() -> None:
    for name in ("weekly.yml", "resolve.yml", "aws-mirror.yml", "ci.yml"):
        assert "cache: pip" in (WF / name).read_text(), name
    audit = (WF / "ci.yml").read_text().split("  forecast-audit:")[1].split("  ml-inference:")[0]
    assert "cache: pip" not in audit  # the newcomer contract runs on a bare Python
