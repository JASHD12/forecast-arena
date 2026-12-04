"""The "Cloud (AWS)" page: an inventory read from the Terraform files and workflows (T489).

Every count and default on the page is parsed from `infra/aws/` and `.github/workflows/` by code
(I5). Nothing here says what is deployed: the page states what the code defines and what its
switches default to; the deployed state is the owner's `aws-apply` run.
"""

from __future__ import annotations

import html
import json
import re
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[3]

_RES = re.compile(r'^resource\s+"([a-z0-9_]+)"\s+"([^"]+)"', re.M)
_VAR = re.compile(r'variable\s+"([a-z_0-9]+)"\s*\{(.*?)\n\}', re.S)
_DEFAULT = re.compile(r"^\s*default\s*=\s*(.+?)\s*$", re.M)

#: Terraform type prefix -> the service a reader knows it by.
SERVICES: tuple[tuple[str, str], ...] = (
    ("aws_lambda", "Lambda"),
    ("aws_apigatewayv2", "API Gateway"),
    ("aws_dynamodb", "DynamoDB"),
    ("aws_bedrock", "Bedrock"),
    ("aws_s3", "S3"),
    ("aws_cloudfront", "CloudFront"),
    ("aws_ecr", "ECR"),
    ("aws_ecs", "ECS"),
    ("aws_lb", "Load balancer"),
    ("aws_cloudwatch", "CloudWatch"),
    ("aws_scheduler", "EventBridge Scheduler"),
    ("aws_budgets", "Budgets"),
    ("aws_iam", "IAM"),
    ("aws_security_group", "VPC security groups"),
)

#: The switches a reader wants to see, with one typed explanation each (no figures in them).
SWITCHES = {
    "enable_ask_api": "Opt-in answer API (Lambda, HTTP API, counter table, guardrail).",
    "enable_watchdog": "Hourly Lambda that reports the age of the published site (alarm: 30 h).",
    "enable_retrain": "Monthly retrain of the power model on Fargate Spot (registry entry only).",
    "enable_llm_lambda": "Own open model (llama.cpp) in an arm64 Lambda container; benchmark only.",
    "enable_lake": "Parquet data lake, Glue catalog and Athena (10 MiB scan limit).",
    "enable_pipeline": "Shadow day as a Step Functions state machine (retries, failure alarm).",
    "enable_shadow": "Shadow runner that replays the classical model from a baked ledger copy.",
    "enable_container_api": "Container API on ECS behind a load balancer.",
}
LIMITS = {
    "ask_daily_call_limit": "Model calls per UTC day",
    "ask_monthly_usd_limit": "Own spend meter per month (US$)",
}
WORKFLOWS = {
    "aws-plan.yml": "Plans the stack on every pull request (no apply).",
    "aws-apply.yml": "Applies the stack after a manual approval, with keyless GitHub OIDC.",
    "aws-mirror.yml": "Copies the built site to S3 and invalidates CloudFront.",
    "ergo-eval.yml": "Runs a pre-registered Bedrock evaluation under a monthly cap.",
    "shadow-image.yml": "Builds the shadow runner image.",
}


#: One card per AWS item: (title, what it shows, switch, code files, result file glob or None).
CARDS = (
    (
        "Train our own model (Fargate Spot)",
        "A monthly job retrains the power model on a spot-priced arm64 task and writes a versioned "
        "registry entry with metrics and a card. It promotes nothing.",
        "enable_retrain",
        ("src/arena/lab/aws_retrain.py", "infra/aws/retrain.tf", "lab/prereg/aws-retrain-r1.md"),
        None,
    ),
    (
        "Serve our own model (Lambda)",
        "The pinned open model (llama.cpp) in an arm64 Lambda container, benchmarked on the golden "
        "questions: cold start, latency and cost per 1,000 answers.",
        "enable_llm_lambda",
        (
            "apps/llm_lambda/handler.py",
            "infra/aws/llm_lambda.tf",
            "lab/prereg/serverless-llm-r1.md",
        ),
        "lab-serverless-llm-r1.json",
    ),
    (
        "Data lake (S3, Glue, Athena)",
        "The ledger tables as Parquet with saved Athena queries that give the same rows as the "
        "local DuckDB queries, under a 10 MiB scan limit.",
        "enable_lake",
        ("src/arena/analytics/lake.py", "infra/aws/lake.tf", "tests/unit/test_lake.py"),
        None,
    ),
    (
        "Orchestration (Step Functions)",
        "The shadow day as a state machine with retries, a catch on each step and a failure alarm "
        "(diagram below, drawn from the committed definition).",
        "enable_pipeline",
        (
            "infra/aws/state_machine.asl.json",
            "infra/aws/pipeline.tf",
            "tests/unit/test_state_machine.py",
        ),
        None,
    ),
    (
        "Monitoring (Lambda, CloudWatch)",
        "An hourly Lambda reports the age of the published site as a metric; "
        "an alarm fires after 30 hours.",
        "enable_watchdog",
        ("apps/watchdog/handler.py", "infra/aws/watchdog.tf", "tests/unit/test_watchdog.py"),
        None,
    ),
    (
        "Real cost (Cost Explorer)",
        "A manual workflow writes the month's cost per service to a result file; "
        "this page reads it.",
        "",
        (
            "src/arena/lab/aws_cost.py",
            ".github/workflows/aws-cost.yml",
            "tests/unit/test_aws_cost.py",
        ),
        "aws-cost-*.json",
    ),
)


def state_machine_svg(asl: dict[str, Any]) -> str:
    """An inline SVG of an Amazon States Language definition: boxes by depth, arrows by edge."""
    states: dict[str, Any] = asl["States"]
    depth = {asl["StartAt"]: 0}
    order = [asl["StartAt"]]
    edges: list[tuple[str, str, str]] = []
    for name in order:
        st = states[name]
        nxt = [(st["Next"], "")] if "Next" in st else []
        nxt += [(c["Next"], "choice") for c in st.get("Choices", [])]
        if "Default" in st:
            nxt.append((st["Default"], "default"))
        nxt += [(c["Next"], "catch") for c in st.get("Catch", [])]
        for target, label in nxt:
            edges.append((name, target, label))
            if target not in depth:
                depth[target] = depth[name] + 1
                order.append(target)
    cols: dict[int, list[str]] = {}
    for name in order:
        cols.setdefault(depth[name], []).append(name)
    w, h, gx, gy = 150, 34, 50, 22
    pos = {
        n: (d * (w + gx) + 8, i * (h + gy) + 8)
        for d, names in cols.items()
        for i, n in enumerate(names)
    }
    width = (max(cols) + 1) * (w + gx)
    height = max(len(v) for v in cols.values()) * (h + gy) + 8
    out = [
        f'<svg class="flow" viewBox="0 0 {width} {height}" width="{width}" height="{height}" '
        f'style="max-width:none" role="img" '
        f'aria-label="State machine: {" to ".join(html.escape(n) for n in order)}">'
    ]
    for a, b, label in edges:
        (x1, y1), (x2, y2) = pos[a], pos[b]
        dash = ' stroke-dasharray="4 3"' if label in ("catch", "default") else ""
        out.append(
            f'<line x1="{x1 + w}" y1="{y1 + h / 2}" x2="{x2}" y2="{y2 + h / 2}" '
            f'stroke="currentColor"{dash}/>'
        )
    for n in order:
        x, y = pos[n]
        kind = html.escape(states[n]["Type"])
        out.append(
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="5" fill="none" '
            f'stroke="currentColor"/><text x="{x + w / 2}" y="{y + h / 2 + 4}" '
            f'text-anchor="middle" font-size="12" fill="currentColor">'
            f"{html.escape(n)} · {kind}</text>"
        )
    out.append("</svg>")
    return "".join(out)


def _cards(root: Path, defaults: dict[str, str]) -> list[dict[str, Any]]:
    out = []
    for title, what, switch, files, glob in CARDS:
        found = sorted((root / "evals" / "results").glob(glob)) if glob else []
        out.append(
            {
                "title": title,
                "what": what,
                "switch": switch,
                "default": defaults.get(switch, ""),
                "state": "result committed"
                if found
                else "built, off by default"
                if switch
                else "built, run by hand",
                "files": [f for f in files if (root / f).is_file()],
                "result": f"evals/results/{found[-1].name}" if found else None,
            }
        )
    return out


def _service(rtype: str) -> str:
    for prefix, name in SERVICES:
        if rtype.startswith(prefix):
            return name
    return "Other"


def _inventory(folder: Path) -> list[tuple[str, str, str]]:
    out: list[tuple[str, str, str]] = []
    for tf in sorted(folder.glob("*.tf")):
        out += [(tf.name, t, n) for t, n in _RES.findall(tf.read_text(encoding="utf-8"))]
    return out


def _defaults(folder: Path) -> dict[str, str]:
    text = (folder / "variables.tf").read_text(encoding="utf-8")
    out: dict[str, str] = {}
    for name, body in _VAR.findall(text):
        m = _DEFAULT.search(body)
        if m:
            out[name] = m.group(1).strip().strip('"')
    return out


def _latest_cost(root: Path) -> dict[str, Any] | None:
    """The newest `evals/results/aws-cost-*.json`, or None."""
    files = sorted((root / "evals" / "results").glob("aws-cost-*.json"))
    if not files:
        return None
    data = json.loads(files[-1].read_text(encoding="utf-8"))
    return data if data.get("kind") == "aws-cost" else None


def _diagram(infra: Path) -> str:
    path = infra / "state_machine.asl.json"
    if not path.is_file():
        return ""
    return state_machine_svg(json.loads(path.read_text(encoding="utf-8")))


def load_page(root: Path = ROOT) -> dict[str, Any] | None:
    """The page data, or None when the repository has no `infra/aws` folder."""
    infra = root / "infra" / "aws"
    if not (infra / "variables.tf").is_file():
        return None
    main = _inventory(infra)
    boot = _inventory(infra / "bootstrap") if (infra / "bootstrap").is_dir() else []
    by_service: dict[str, int] = {}
    for _f, t, _n in main:
        by_service[_service(t)] = by_service.get(_service(t), 0) + 1
    defaults = _defaults(infra)
    wf_dir = root / ".github" / "workflows"
    return {
        "n_main": len(main),
        "n_boot": len(boot),
        "n_files": len({f for f, _t, _n in main}),
        "services": sorted(by_service.items(), key=lambda kv: (-kv[1], kv[0])),
        "region": defaults.get("region", ""),
        "switches": [(k, v, defaults.get(k, "")) for k, v in SWITCHES.items() if k in defaults],
        "limits": [(v, defaults[k]) for k, v in LIMITS.items() if k in defaults],
        "workflows": [(k, v) for k, v in WORKFLOWS.items() if (wf_dir / k).is_file()],
        "model": defaults.get("ask_model_id", ""),
        "cost": _latest_cost(root),
        "cards": _cards(root, defaults),
        "diagram": _diagram(infra),
    }
