"""The morning workflow's dry-run switches cannot turn an experimental forecaster on live (T398)."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).parents[2]
FLOW = (ROOT / ".github/workflows/morning.yml").read_text("utf-8")
# Live by the owner's decision of 2026-11-28 (agent_skills earlier that day); each can be set to 0.
LIVE_BY_DEFAULT = {
    f"ARENA_{x}": "1"
    for x in (
        "AGENT_SKILLS",
        "AGENT_HYBRID",
        "AGENT_QUANT",
        "AGENT_ANALYST",
        "AGENT_GRAPH_SKILLS",
        "AGENT_HYBRID_SKILLS",
        "AGENT_COMMITTEE",
        "AGENT_VISION",
        "LLM_VISION",
    )
}
AGENT_LINES = re.findall(
    r"^      (ARENA_(?:AGENT_(?!GRAPH:|RAG:)[A-Z_]+|LLM_VISION)): (.*)$", FLOW, re.M
)


def test_every_experimental_agent_flag_is_switched_by_a_dry_run_only() -> None:
    assert len(AGENT_LINES) == 9  # seven agents, agent_vision and llm_vision (T412, T413)
    for var, expr in AGENT_LINES:
        fid = var.removeprefix("ARENA_").lower()
        # both dry-run switches sit inside the dry_run guard; the live value is the variable
        assert f"(inputs.dry_run && (inputs.experimental || inputs.only == '{fid}'))" in expr, var
        expr = expr.split("}}")[0] + "}}"  # drop the trailing comment
        default = LIVE_BY_DEFAULT.get(var, "0")  # live by owner decision 2026-11-28
        assert expr.endswith(f"&& '1' || vars.{var} || '{default}' }}}}"), var


def test_the_only_input_lists_exactly_the_experimental_agents() -> None:
    block = FLOW.split("      only:\n", 1)[1].split("        default:", 1)[0]
    options = re.findall(r"^          - (\S*)$", block, re.M)
    assert options[0] == '""'
    assert options[1:] == [v.removeprefix("ARENA_").lower() for v, _ in AGENT_LINES]
