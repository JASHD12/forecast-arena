"""The shadow-day state machine (T494): well-formed, fully reachable Amazon States Language."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ASL = ROOT / "infra" / "aws" / "state_machine.asl.json"


def _doc() -> dict:
    return json.loads(ASL.read_text(encoding="utf-8").replace("${shadow_lambda_arn}", "arn:x"))


def _targets(state: dict) -> list[str]:
    out = [state["Next"]] if "Next" in state else []
    out += [c["Next"] for c in state.get("Choices", [])]
    out += [c["Next"] for c in state.get("Catch", [])]
    if "Default" in state:
        out.append(state["Default"])
    return out


def test_every_target_exists_and_every_state_is_reachable() -> None:
    doc = _doc()
    states = doc["States"]
    assert doc["StartAt"] in states
    seen, todo = set(), [doc["StartAt"]]
    while todo:
        name = todo.pop()
        if name in seen:
            continue
        seen.add(name)
        for t in _targets(states[name]):
            assert t in states, f"{name} -> {t}"
            todo.append(t)
    assert seen == set(states)


def test_tasks_retry_and_catch_and_terminal_states_end() -> None:
    for name, st in _doc()["States"].items():
        if st["Type"] == "Task":
            assert st["Retry"] and st["Catch"], name
            assert st["Retry"][0]["MaxAttempts"] <= 3  # bounded: no endless retry loop
        if st["Type"] in ("Succeed", "Fail"):
            assert not _targets(st), name


def test_terraform_is_off_by_default_and_needs_the_shadow() -> None:
    tf = (ROOT / "infra/aws/pipeline.tf").read_text(encoding="utf-8")
    assert "var.enable_pipeline && var.enable_shadow" in tf and "templatefile" in tf
    variables = (ROOT / "infra/aws/variables.tf").read_text(encoding="utf-8")
    block = variables[variables.index('variable "enable_pipeline"') :]
    assert "default     = false" in block.split("}")[0]
