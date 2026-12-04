"""The serve-bench workflow (T479a) is manual, secret-free and runs the pre-registered arm."""

from pathlib import Path

import yaml

WF = Path(__file__).resolve().parents[2] / ".github" / "workflows" / "serve-bench.yml"


def _wf() -> dict:
    return yaml.safe_load(WF.read_text(encoding="utf-8"))


def test_manual_only_and_read_only() -> None:
    wf = _wf()
    triggers = wf.get("on") or wf.get(True)
    assert set(triggers) == {"workflow_dispatch"}
    assert wf["permissions"] == {"contents": "read"}


def test_no_secrets_and_runs_the_registered_arm() -> None:
    text = WF.read_text(encoding="utf-8")
    assert "secrets." not in text
    assert "--backend llamacpp" in text
    assert "--concurrency 1,4,16" in text
    assert "evals/results/lab-serving-r2-llamacpp.json" in text
