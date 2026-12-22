"""T488: every workflow file is structurally valid in the ways GitHub rejects.

A bare `env:` (null instead of a mapping) in `aws-plan.yml` made GitHub reject the file and record
a failed run on every push. These checks run offline over all workflow files.
"""

import re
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


def test_t632_the_audit_runs_once_a_day_and_looks_two_days_back() -> None:
    text = (WF / "workflow-evidence.yml").read_text()
    on = yaml.safe_load(text)[True]  # YAML reads the key `on` as true
    assert set(on) == {"schedule", "workflow_dispatch"}
    assert [s["cron"].split()[1:] for s in on["schedule"]] == [["4", "*", "*", "*"]]
    assert "inputs.days || '2'" in text


def test_t480_data_cache_is_keyed_per_day_not_per_run() -> None:
    for job in ("morning", "evening", "resolve", "weekly"):
        text = (WF / f"{job}.yml").read_text()
        assert "data-cache-${{ github.run_id }}" not in text, job
        assert "key: data-cache-${{ steps.day.outputs.d }}" in text, job


def test_t481_pip_is_cached_where_dependencies_are_installed() -> None:
    for name in ("weekly.yml", "resolve.yml"):  # stable-run: their own pinned setup step
        assert "cache: pip" in (WF / name).read_text(), name
    for name in ("aws-mirror.yml", "ci.yml"):  # the shared action caches pip by default
        assert "uses: ./.github/actions/setup-arena" in (WF / name).read_text(), name
    assert "default: pip" in ACTION.read_text()
    audit = (WF / "ci.yml").read_text().split("  forecast-audit:")[1].split("  ml-inference:")[0]
    assert 'cache: ""' in audit  # the newcomer contract runs on a bare Python


ACTION = WF.parent / "actions" / "setup-arena" / "action.yml"
# Workflows that can check out `stable`; hf-publish does so when it follows a scheduled run.
STABLE_RUN = {
    "evening",
    "hf-publish",
    "morning",
    "players",
    "resolve",
    "weekly",
    "workflow-evidence",
}
PINNED = re.compile(r"^[\w.-]+/[\w./-]+@[0-9a-f]{40}$")


def _uses(path: Path) -> list[tuple[str, str]]:
    """(job id, `uses` value) of every step, in order."""
    doc = yaml.safe_load(path.read_text(encoding="utf-8"))
    return [
        (jid, step["uses"])
        for jid, job in doc["jobs"].items()
        for step in job.get("steps") or []
        if isinstance(step, dict) and "uses" in step
    ]


@pytest.mark.parametrize("path", [*FILES, ACTION], ids=lambda p: p.name)
def test_t575_third_party_actions_are_pinned_to_a_commit_with_the_tag_named(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    for line in text.splitlines():
        m = re.match(r"\s*-?\s*uses:\s*(\S+)(.*)", line)
        if not m or m.group(1).startswith("./"):
            continue
        assert PINNED.match(m.group(1)), line
        assert re.search(r"#\s*v\d", m.group(2)), f"no tag comment: {line}"


@pytest.mark.parametrize("path", FILES, ids=lambda p: p.name)
def test_t575_python_setup_is_shared_and_checked_out_first(path: Path) -> None:
    steps = _uses(path)
    if path.stem in STABLE_RUN:
        # a local action would be read from `stable`, which lags `main` until promotion
        assert all(not u.startswith("./") for _, u in steps), path.name
        return
    assert all(not u.startswith("actions/setup-python@") for _, u in steps), path.name
    doc = yaml.safe_load(path.read_text(encoding="utf-8"))
    for jid, job in doc["jobs"].items():
        seen_checkout = False
        for step in job.get("steps") or []:
            uses = step.get("uses", "") if isinstance(step, dict) else ""
            if uses.startswith("actions/checkout@") and "path" not in (step.get("with") or {}):
                seen_checkout = True
            if uses == "./.github/actions/setup-arena":
                assert seen_checkout, f"{path.name}:{jid} uses the local action before checkout"
